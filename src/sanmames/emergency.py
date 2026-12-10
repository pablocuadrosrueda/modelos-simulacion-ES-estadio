"""Fase D · Evacuación de emergencia (E7, E8; memoria §3.1).

En ``emergency.alarm_min`` suena la alarma (E7): se cierran los accesos, quien sigue en
una cola exterior abandona y las salidas se ensanchan por ``exit_width_factor``. Quien
está dentro espera su reacción Triangular(30, 60, 120) s, camina a ``speed_factor``
veces su velocidad hasta la salida de su macrozona con menos cola y registra ``t_safe``
al cruzarla (el último marca E8). ``alarm_process`` interrumpe a los espectadores, que
continúan con :func:`evacuation_process`.
"""

from __future__ import annotations

import math
from collections.abc import Generator, Sequence
from typing import TYPE_CHECKING, Any

import simpy

from .arrivals import sample_service_times
from .entities import Spectator, min_to_s, s_to_min
from .exit import choose_exit, exit_pass_time_s

if TYPE_CHECKING:
    from .runner import SimContext

BLOCKED_EXIT_ID = 1
"""Salida que se inutiliza en ``blocked_exit_zone`` con ``blocked_exit``."""

NOT_ARRIVED = "not_arrived"
OUTSIDE_QUEUE = "outside_queue"
INSIDE = "inside"
ALREADY_OUT = "already_out"


def status_at_alarm(spectator: Spectator, t_alarm_min: float) -> str:
    """Dónde está el espectador al sonar la alarma.

    ``NOT_ARRIVED``: no ha llegado, ya no llega y no cuenta. ``OUTSIDE_QUEUE``: no ha
    terminado el control y abandona. ``INSIDE``: ha pasado el torno y evacúa.
    ``ALREADY_OUT``: ya salió por la salida ordinaria.
    """
    if not math.isnan(spectator.t_exit):
        return ALREADY_OUT
    if spectator.t_arrival > t_alarm_min:
        return NOT_ARRIVED
    if math.isnan(spectator.t_end_control) or spectator.t_end_control > t_alarm_min:
        return OUTSIDE_QUEUE
    return INSIDE


def alarm_process(
    ctx: SimContext, journeys: Sequence[simpy.Process] | None = None
) -> Generator[Any, Any, None]:
    """Proceso SimPy que en ``alarm_min`` dispara la evacuación (E7).

    Si está activa: pasa a la fase de evacuación, cierra las puertas, sortea un tiempo
    de reacción por espectador (números comunes), ensancha las salidas, inutiliza la
    bloqueada si procede e interrumpe los procesos vivos de ``journeys``. Lanza
    ``ValueError`` si ``alarm_min`` ya ha pasado.
    """
    em = ctx.config.emergency
    if not em.enabled:
        return
    env = ctx.env
    assert ctx.entry is not None and ctx.exits is not None, "recursos de E0 sin crear"

    t_alarm_s = min_to_s(em.alarm_min)
    if env.now > t_alarm_s:
        raise ValueError(f"emergency.alarm_min = {em.alarm_min} ya ha pasado")
    yield env.timeout(t_alarm_s - env.now)

    cfg = ctx.config
    ctx.phase = "evacuation"
    for key in ctx.entry.gate_open:
        ctx.entry.gate_open[key] = False

    exits = ctx.exits
    exits.reaction_s = sample_service_times(em.reaction_s, cfg.n_spectators, ctx.rngs["reaction"])
    evac_pass_s = exit_pass_time_s(cfg.exit_width_m * em.exit_width_factor, cfg.exit_rate_per_m_min)
    for key in exits.pass_time_s:
        exits.pass_time_s[key] = evac_pass_s
    if em.blocked_exit:
        exits.blocked.add((em.blocked_exit_zone, BLOCKED_EXIT_ID))

    for journey in journeys or ():
        if journey.is_alive:
            journey.interrupt("alarm")


def evacuation_process(spectator: Spectator, ctx: SimContext) -> Generator[Any, Any, None]:
    """Proceso SimPy de evacuación de un espectador (reacción -> marcha -> salida).

    Según :func:`status_at_alarm`, quien está fuera en cola abandona y quien está dentro
    espera su reacción, recorre la distancia completa ``distance_m`` esté donde esté, a
    ``speed_mps * speed_factor``, y cruza la salida no bloqueada con menos cola (E8).
    Rellena ``abandoned`` o bien ``exit_id``, ``t_exit_queue`` y ``t_safe``.
    """
    env = ctx.env
    em = ctx.config.emergency
    assert ctx.exits is not None and len(ctx.exits.reaction_s), "la alarma no ha sonado"

    status = status_at_alarm(spectator, em.alarm_min)
    if status == OUTSIDE_QUEUE:
        spectator.abandoned = True
        return
    if status != INSIDE:
        return
    _close_open_conflict(spectator, ctx)

    yield env.timeout(float(ctx.exits.reaction_s[spectator.id]))
    yield env.timeout(spectator.distance_m / (spectator.speed_mps * em.speed_factor))

    exit_id = choose_exit(spectator, ctx)
    key = (spectator.zone, exit_id)
    spectator.exit_id = exit_id
    spectator.t_exit_queue = s_to_min(env.now)
    with ctx.exits.exits[key].request() as req:
        yield req
        yield env.timeout(ctx.exits.pass_time_s[key])
    spectator.t_safe = s_to_min(env.now)


def _close_open_conflict(spectator: Spectator, ctx: SimContext) -> None:
    """Un conflicto I1 en curso al sonar la alarma se da por terminado entonces.

    Solo puede tener uno abierto quien tuvo conflicto y aún no se ha sentado; para
    el resto no se recorre la lista de incidencias, por rendimiento.
    """
    if not spectator.conflict or not math.isnan(spectator.t_seated):
        return
    t_alarm = ctx.config.emergency.alarm_min
    for inc in ctx.incidents:
        if inc.kind == "I1" and inc.spectator_id == spectator.id and math.isnan(inc.t_end):
            inc.t_end = t_alarm
