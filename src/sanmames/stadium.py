"""Ubicación y permanencia: vomitorios, acomodadores y fase de partido (E4).

Memoria §3.1 pasos 5-6 y Fase B, §4.5. Tras el torno, el espectador camina hasta su
vomitorio (FIFO, ``vomitory_capacity`` plazas) y lo cruza en Triangular(5, 10, 20) s; si
hay conflicto (I1) retiene la plaza hasta que un acomodador lo resuelve. Al sentarse
registra ``t_seated`` y ``late`` (E4). El paso por el vomitorio y el conflicto se sortean
en E0 por espectador, así que son los mismos en todos los escenarios.
"""

from __future__ import annotations

import math
from collections.abc import Generator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np
import simpy

from . import incidents
from .arrivals import sample_service_times
from .entities import Spectator, min_to_s, s_to_min

if TYPE_CHECKING:
    from .runner import SimContext


@dataclass
class StadiumResources:
    """Vomitorios por ``(zone, block)`` y acomodadores por ``zone``."""

    vomitories: dict[tuple[str, int], simpy.Resource] = field(default_factory=dict)
    stewards: dict[str, simpy.Resource] = field(default_factory=dict)
    vomitory_pass_s: np.ndarray = field(default_factory=lambda: np.empty(0))
    """Tiempo de paso por el vomitorio (s) del espectador ``id``."""
    seat_conflict_u: np.ndarray = field(default_factory=lambda: np.empty(0))
    """Uniforme(0, 1) del espectador ``id``: hay conflicto si ``< prob`` (I1)."""
    seat_conflict_resolution_s: np.ndarray = field(default_factory=lambda: np.empty(0))
    """Duración (s) de la resolución del conflicto del espectador ``id`` (I1)."""


def build_stadium_resources(ctx: SimContext) -> StadiumResources:
    """Crea los vomitorios y los acomodadores de todas las macrozonas.

    Un ``Resource`` FIFO con ``vomitory_capacity`` plazas por bloque y otro con
    ``stewards_per_zone`` acomodadores por macrozona. Sortea además, por espectador, el
    paso por el vomitorio y la ocurrencia y duración del conflicto I1.
    """
    cfg = ctx.config
    res = StadiumResources()
    for zone in cfg.zones:
        res.stewards[zone] = simpy.Resource(ctx.env, capacity=cfg.stewards_per_zone)
        for block in range(1, cfg.blocks_per_zone + 1):
            res.vomitories[(zone, block)] = simpy.Resource(ctx.env, capacity=cfg.vomitory_capacity)
    res.vomitory_pass_s = sample_service_times(
        cfg.vomitory_pass_s, cfg.n_spectators, ctx.rngs["vomitory"]
    )
    res.seat_conflict_u, res.seat_conflict_resolution_s = incidents.sample_seat_conflicts(
        cfg.incidents.seat_conflict, cfg.n_spectators, ctx.rngs["seat_conflict"]
    )
    return res


def seating_process(spectator: Spectator, ctx: SimContext) -> Generator[Any, Any, None]:
    """Proceso SimPy: desplazamiento -> vomitorio -> asiento (E3 -> E4).

    Desde ``t_end_control`` camina ``distance_m / speed_mps`` s, hace cola en el vomitorio
    de su bloque y ocupa una plaza durante su paso; si hay conflicto (I1), lo resuelve
    sin soltarla. Rellena ``t_vomitory``, ``t_seated``, ``conflict`` y ``late``.
    """
    env = ctx.env
    assert ctx.stadium is not None, "build_stadium_resources debe ejecutarse antes (E0)"
    assert not math.isnan(spectator.t_end_control), "seating_process exige t_end_control"

    t_ready_s = min_to_s(spectator.t_end_control)
    if env.now < t_ready_s:
        yield env.timeout(t_ready_s - env.now)

    yield env.timeout(spectator.distance_m / spectator.speed_mps)
    spectator.t_vomitory = s_to_min(env.now)

    vomitory = ctx.stadium.vomitories[(spectator.zone, spectator.block)]
    with vomitory.request() as req:
        yield req
        yield env.timeout(float(ctx.stadium.vomitory_pass_s[spectator.id]))
        if incidents.has_seat_conflict(spectator, ctx):
            yield from incidents.seat_conflict(spectator, ctx)

    spectator.t_seated = s_to_min(env.now)
    spectator.late = is_late(spectator, ctx)


def is_late(spectator: Spectator, ctx: SimContext) -> bool:
    """Entrada tardía: llegó antes de ``t_start_min`` y se sentó después.

    Quien no se ha sentado (``t_seated`` NaN) no cuenta como tardío.
    """
    t_start = ctx.config.t_start_min
    return bool(spectator.t_arrival < t_start and spectator.t_seated > t_start)
