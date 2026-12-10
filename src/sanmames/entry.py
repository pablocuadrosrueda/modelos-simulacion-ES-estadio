"""Fase A · Entrada: colas de puerta y control en torno (E1, E2, E3, I2, I3).

Memoria §3.1 pasos 3-4, §3.2 y §4.5. Cada puerta es un ``simpy.PriorityResource`` con
``turnstiles_per_gate`` tornos, FIFO o con prioridad no expulsiva (X3). Servicio
Triangular(2, 4, 6) s, más Uniforme(5, 15) s si hay relectura (I2). Una avería (I3)
toma un torno con la máxima prioridad sin cortar un servicio en curso; con la puerta
cerrada (I4) se redirige o se espera. Prioridades SimPy (menor = antes):
``PRIORITY_FAILURE`` < ``PRIORITY_HIGH`` < ``PRIORITY_NORMAL``.
"""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np
import simpy

from .config import ReadFailureParams
from .entities import Incident, Spectator, gate_label, min_to_s, s_to_min
from .incidents import log_incident

if TYPE_CHECKING:
    from .runner import SimContext

PRIORITY_FAILURE = -1
PRIORITY_HIGH = 0
PRIORITY_NORMAL = 1


@dataclass
class EntryResources:
    """Recursos de la fase de entrada, indexados por ``(zone, gate)``."""

    turnstiles: dict[tuple[str, int], simpy.PriorityResource] = field(default_factory=dict)
    gate_open: dict[tuple[str, int], bool] = field(default_factory=dict)
    """Estado ``puerta_abierta[p]``; lo modifica ``incidents.gate_closure_process``."""
    reopen_event: dict[tuple[str, int], simpy.Event] = field(default_factory=dict)
    """Evento que se dispara al reabrir la puerta (para quien espera sin redirección)."""
    failed_turnstiles: dict[tuple[str, int], int] = field(default_factory=dict)
    """``tornos_averiados[p]``."""
    read_failure_u: np.ndarray = field(default_factory=lambda: np.empty(0))
    """Uniforme(0, 1) del espectador ``id``: hay relectura si ``< prob`` (I2)."""
    read_failure_extra_s: np.ndarray = field(default_factory=lambda: np.empty(0))
    """Tiempo extra (s) de la relectura del espectador ``id`` (I2)."""


def build_entry_resources(ctx: SimContext) -> EntryResources:
    """Crea tornos y estado de puertas para todas las macrozonas de ``ctx.config``.

    Por cada puerta ``(zone, gate)`` (1-indexada): un ``PriorityResource`` con
    ``turnstiles_per_gate`` plazas, abierta y con 0 tornos averiados. Sortea además la
    relectura I2 de cada espectador (``sample_read_failures``).
    """
    cfg = ctx.config
    res = EntryResources()
    for zone in cfg.zones:
        for gate in range(1, cfg.gates_per_zone + 1):
            key = (zone, gate)
            res.turnstiles[key] = simpy.PriorityResource(ctx.env, capacity=cfg.turnstiles_per_gate)
            res.gate_open[key] = True
            res.reopen_event[key] = ctx.env.event()
            res.failed_turnstiles[key] = 0
    res.read_failure_u, res.read_failure_extra_s = sample_read_failures(
        cfg.incidents.read_failure, cfg.n_spectators, ctx.rngs["read_failure"]
    )
    return res


def sample_read_failures(
    params: ReadFailureParams, n: int, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    """Sorteo de I2 para ``n`` espectadores, del flujo ``"read_failure"``.

    Devuelve ``(u, extra_s)``: ``u`` ~ Uniforme(0, 1), de modo que hay relectura
    si ``u < prob``, y el tiempo extra en segundos ~ Uniforme(``extra_s``).
    Siempre consume ``2n`` números, esté o no activa la incidencia.
    """
    u = rng.random(n)
    extra_s = rng.uniform(params.extra_s.low, params.extra_s.high, n)
    return u, extra_s


def has_read_failure(spectator: Spectator, ctx: SimContext) -> bool:
    """¿Necesita el espectador una relectura en el torno (I2)?

    No sortea: compara su número ``u`` de E0 con ``read_failure.prob``.
    Con la incidencia desactivada, siempre ``False``.
    """
    params = ctx.config.incidents.read_failure
    if not params.enabled:
        return False
    assert ctx.entry is not None, "build_entry_resources debe ejecutarse antes (E0)"
    return bool(ctx.entry.read_failure_u[spectator.id] < params.prob)


def priority_of(spectator: Spectator, ctx: SimContext) -> int:
    """Prioridad SimPy del espectador en el torno según la disciplina de cola.

    Con ``"fifo"`` todos piden con ``PRIORITY_NORMAL``; con ``"priority"`` (X3) los grupos
    de ``config.priority_groups`` piden con ``PRIORITY_HIGH``. Es no expulsiva: un
    control ya iniciado nunca se interrumpe. Dentro de cada nivel se sigue el orden FIFO.
    """
    cfg = ctx.config
    if cfg.queue_discipline == "fifo":
        return PRIORITY_NORMAL
    if cfg.queue_discipline == "priority":
        return PRIORITY_HIGH if spectator.group in cfg.priority_groups else PRIORITY_NORMAL
    raise ValueError(f"queue_discipline desconocida: {cfg.queue_discipline!r}")


def choose_gate(spectator: Spectator, ctx: SimContext) -> int:
    """Puerta a la que se une el espectador en E1, aplicando la redirección de I4.

    Se decide una vez, al llegar: su puerta si está abierta; si está cerrada y hay
    redirección, la puerta abierta de su macrozona con menos cola, de forma determinista;
    si no, su puerta, y ``entry_process`` espera a que reabra. Redirigirse no añade
    desplazamiento, porque la memoria no modela el exterior.
    """
    assert ctx.entry is not None, "build_entry_resources debe ejecutarse antes (E0)"
    entry = ctx.entry
    zone, gate = spectator.zone, spectator.gate
    if entry.gate_open[(zone, gate)] or not ctx.config.redirect_on_gate_closure:
        return gate
    open_gates = [g for g in range(1, ctx.config.gates_per_zone + 1) if entry.gate_open[(zone, g)]]
    if not open_gates:
        return gate

    def load(g: int) -> tuple[int, int, int]:
        res = entry.turnstiles[(zone, g)]
        return (len(res.queue), res.count, g)

    return min(open_gates, key=load)


def entry_process(spectator: Spectator, ctx: SimContext) -> Generator[Any, Any, None]:
    """Proceso SimPy: llegada -> cola -> torno (E1-E3).

    Elige puerta con ``choose_gate``; si está cerrada, espera a que reabra y se une a la
    cola en orden de llegada. El cierre solo afecta a quien llega mientras dura: quien ya
    está en cola o en control sigue. La relectura (I2) alarga el servicio sin liberar el
    torno. Rellena ``gate_used``, ``t_start_control``, ``t_end_control`` y ``read_failure``.
    """
    env = ctx.env
    assert ctx.entry is not None, "build_entry_resources debe ejecutarse antes (E0)"

    t_arrival_s = min_to_s(spectator.t_arrival)
    on_time = env.now <= t_arrival_s
    if env.now < t_arrival_s:
        yield env.timeout(t_arrival_s - env.now)

    t_request_s = env.now
    gate = choose_gate(spectator, ctx)
    spectator.gate_used = gate
    key = (spectator.zone, gate)
    while not ctx.entry.gate_open[key]:
        yield ctx.entry.reopen_event[key]
    turnstiles = ctx.entry.turnstiles[key]
    with turnstiles.request(priority=priority_of(spectator, ctx), preempt=False) as req:
        yield req
        if on_time and env.now == t_request_s:
            # Sin cola: la espera es exactamente 0 (s_to_min(min_to_s(t)) puede
            # quedar ~1e-14 min por debajo de t_arrival).
            spectator.t_start_control = spectator.t_arrival
        else:
            spectator.t_start_control = s_to_min(env.now)
        yield env.timeout(spectator.service_s)
        if has_read_failure(spectator, ctx):
            spectator.read_failure = True
            incident = log_incident(
                ctx,
                Incident(
                    "I2",
                    spectator.zone,
                    gate_label(spectator.zone, gate),
                    t_start=s_to_min(env.now),
                    spectator_id=spectator.id,
                ),
            )
            yield env.timeout(float(ctx.entry.read_failure_extra_s[spectator.id]))
            incident.t_end = s_to_min(env.now)
        spectator.t_end_control = s_to_min(env.now)


def turnstile_failure_process(zone: str, gate: int, ctx: SimContext) -> Generator[Any, Any, None]:
    """Proceso SimPy de averías (I3) de los tornos de una puerta.

    Lanza un sub-proceso por torno ``k = 1..turnstiles_per_gate`` (ver
    ``_turnstile_failure_loop``) y espera a todos; como los bucles no terminan,
    la réplica acaba por la condición del runner (``finished | time_limit``).
    Si ``incidents.turnstile_failure.enabled`` es falso termina al instante.
    """
    cfg = ctx.config
    if not cfg.incidents.turnstile_failure.enabled:
        return
    loops = [
        ctx.env.process(_turnstile_failure_loop(zone, gate, k, ctx))
        for k in range(1, cfg.turnstiles_per_gate + 1)
    ]
    yield ctx.env.all_of(loops)


def _turnstile_failure_loop(
    zone: str, gate: int, k: int, ctx: SimContext
) -> Generator[Any, Any, None]:
    """Ciclo de fallo y reparación del torno ``k`` de la puerta ``(zone, gate)`` (I3).

    Funciona Exponencial(``mtbf_min``), contando solo el tiempo en funcionamiento; pide
    una plaza con ``PRIORITY_FAILURE`` sin cortar ningún servicio y queda parado
    Uniforme(``repair_min``) min. Su generador depende solo de ``(zone, gate, k)``, así
    que el calendario de averías de cada torno es el mismo en todos los escenarios.
    """
    env = ctx.env
    params = ctx.config.incidents.turnstile_failure
    assert ctx.entry is not None, "build_entry_resources debe ejecutarse antes (E0)"
    key = (zone, gate)
    turnstiles = ctx.entry.turnstiles[key]
    rng = ctx.rngs.substream("turnstile_failure", zone, gate, k)
    label = f"{gate_label(zone, gate)}-T{k}"
    while True:
        yield env.timeout(min_to_s(rng.exponential(params.mtbf_min)))
        repair_s = min_to_s(rng.uniform(params.repair_min.low, params.repair_min.high))
        with turnstiles.request(priority=PRIORITY_FAILURE, preempt=False) as req:
            yield req
            ctx.entry.failed_turnstiles[key] += 1
            incident = log_incident(ctx, Incident("I3", zone, label, t_start=s_to_min(env.now)))
            yield env.timeout(repair_s)
            ctx.entry.failed_turnstiles[key] -= 1
            incident.t_end = s_to_min(env.now)


def start_turnstile_failure_processes(ctx: SimContext) -> list[simpy.Process]:
    """Lanza ``turnstile_failure_process`` en todas las puertas (I3, E0).

    Orden fijo: ``config.zones`` y, dentro de cada una, puertas 1..``gates_per_zone``.
    Debe llamarse después de ``build_entry_resources``. Si
    ``incidents.turnstile_failure.enabled`` es falso no crea ningún proceso y
    devuelve una lista vacía.
    """
    cfg = ctx.config
    if not cfg.incidents.turnstile_failure.enabled:
        return []
    return [
        ctx.env.process(turnstile_failure_process(zone, gate, ctx))
        for zone in cfg.zones
        for gate in range(1, cfg.gates_per_zone + 1)
    ]
