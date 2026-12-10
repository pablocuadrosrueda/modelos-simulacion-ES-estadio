"""Orquestación de una réplica (E0, E9).

``run_replica`` crea en E0 el entorno SimPy, los flujos aleatorios, los recursos y los
espectadores; lanza un proceso por espectador (entrada -> asiento -> permanencia ->
salida) y los auxiliares (averías, cierre de puerta, alarma), y en E9 corre hasta que
todos salen o hasta ``max_sim_hours``. Devuelve el DataFrame de espectadores.
"""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, Any

import pandas as pd
import simpy

from .arrivals import generate_spectators
from .config import Config
from .emergency import alarm_process, evacuation_process
from .entities import INCIDENT_COLUMNS, SPECTATOR_COLUMNS, Incident, Spectator, min_to_s, s_to_min
from .entry import build_entry_resources, entry_process, start_turnstile_failure_processes
from .exit import build_exit_resources, exit_process
from .incidents import gate_closure_process
from .rng import RngStreams
from .stadium import build_stadium_resources, seating_process

if TYPE_CHECKING:
    from .entry import EntryResources
    from .exit import ExitResources
    from .stadium import StadiumResources

PHASES = ("entry", "match", "exit", "evacuation")


@dataclass
class SimContext:
    """Estado compartido de una réplica. Se pasa a todos los procesos SimPy."""

    env: simpy.Environment
    config: Config
    rngs: RngStreams
    spectators: list[Spectator] = field(default_factory=list)
    incidents: list[Incident] = field(default_factory=list)
    entry: EntryResources | None = None
    stadium: StadiumResources | None = None
    exits: ExitResources | None = None
    phase: str = "entry"
    """Fase actual (``PHASES``)."""


def _spectator_journey(spectator: Spectator, ctx: SimContext) -> Generator[Any, Any, None]:
    """Un único proceso conserva al espectador hasta atravesar la salida."""
    try:
        yield from entry_process(spectator, ctx)
        yield from seating_process(spectator, ctx)
        yield from exit_process(spectator, ctx)
    except simpy.Interrupt:
        yield from evacuation_process(spectator, ctx)


def run_replica(config: Config, seed: int) -> pd.DataFrame:
    """Simula entrada, permanencia y salida ordinaria con la semilla ``seed``.

    Termina al salir el último espectador o al alcanzar ``max_sim_hours`` desde la
    apertura (los sucesos pendientes quedan en NaN). Con alarma, quien está dentro evacúa
    y quien sigue fuera abandona o no llega. Devuelve una fila por espectador
    (``entities.SPECTATOR_COLUMNS``, tiempos en minutos) y en ``df.attrs`` las
    incidencias (``"incidents"``), ``"seed"`` y ``"scenario"``.
    """
    env = simpy.Environment(initial_time=min_to_s(config.t_open_min))
    ctx = SimContext(env=env, config=config, rngs=RngStreams(seed))
    ctx.entry = build_entry_resources(ctx)
    start_turnstile_failure_processes(ctx)
    env.process(gate_closure_process(ctx))
    ctx.stadium = build_stadium_resources(ctx)
    ctx.exits = build_exit_resources(ctx)
    ctx.spectators = generate_spectators(config, ctx.rngs)

    # La lista viene ordenada por llegada e id. Cada proceso espera
    # por sí mismo hasta la llegada y usa los tiempos aleatorios de su espectador.
    journeys = [env.process(_spectator_journey(sp, ctx)) for sp in ctx.spectators]
    env.process(alarm_process(ctx, journeys))
    finished = env.all_of(journeys)
    time_limit = env.timeout(min_to_s(config.max_sim_hours * 60))
    env.run(until=finished | time_limit)

    df = pd.DataFrame([asdict(sp) for sp in ctx.spectators], columns=SPECTATOR_COLUMNS)
    df.attrs["incidents"] = pd.DataFrame(
        [asdict(incident) for incident in ctx.incidents], columns=INCIDENT_COLUMNS
    )
    df.attrs["seed"] = seed
    df.attrs["scenario"] = config.name
    df.attrs["stop_time_min"] = s_to_min(env.now)
    df.attrs["alarm_triggered"] = ctx.phase == "evacuation"
    return df
