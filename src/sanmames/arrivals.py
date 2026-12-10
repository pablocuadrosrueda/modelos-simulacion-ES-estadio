"""Generación de espectadores y horas de llegada (E0, RF02; memoria §3.1 y §4.3).

Franja de 15 min según el perfil activo e instante uniforme dentro de ella; macrozona,
puerta, bloque, grupo, velocidad Normal(1,45; 0,23) truncada en [0,6; 2,2] × factor
del grupo y distancia Uniforme(60, 180) m. Cada atributo sale de su propio flujo, así
que cambiar un parámetro no desplaza los demás (números aleatorios comunes). Se
devuelven ordenados por llegada: ``id`` crece con ``t_arrival``.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import truncnorm

from .config import ArrivalBin, Config, Triangular, TruncNormal
from .entities import Spectator
from .rng import RngStreams


def _choice(rng: np.random.Generator, n: int, probs: list[float] | tuple[float, ...]) -> np.ndarray:
    """``n`` índices 0..k-1 según ``probs`` (renormalizadas: la config tolera 1e-6)."""
    p = np.asarray(probs, dtype=float)
    return rng.choice(len(p), size=n, p=p / p.sum())


def sample_arrival_times(
    profile: tuple[ArrivalBin, ...], n: int, rng: np.random.Generator
) -> np.ndarray:
    """Devuelve ``n`` horas de llegada (min respecto al inicio), sin ordenar.

    Sortea la franja con las probabilidades de ``profile`` (``config.active_profile``)
    y un instante uniforme en ``[start_min, end_min)``; ``rng`` es el flujo ``"arrivals"``.
    """
    bins = _choice(rng, n, [b.prob for b in profile])
    start = np.array([b.start_min for b in profile])[bins]
    end = np.array([b.end_min for b in profile])[bins]
    return rng.uniform(start, end)


def sample_truncated_normal(params: TruncNormal, n: int, rng: np.random.Generator) -> np.ndarray:
    """``n`` muestras de una normal truncada en ``[params.min, params.max]``.

    Por inversión de la función de distribución: consume exactamente ``n``
    uniformes del flujo (sin rechazo), lo que mantiene alineados los números
    aleatorios comunes. Con ``sd == 0`` devuelve la media recortada al rango.
    """
    if params.sd == 0:
        return np.full(n, float(np.clip(params.mean, params.min, params.max)))
    a = (params.min - params.mean) / params.sd
    b = (params.max - params.mean) / params.sd
    u = rng.random(n)
    x = truncnorm.ppf(u, a, b, loc=params.mean, scale=params.sd)
    return np.clip(x, params.min, params.max)  # por redondeo en las colas


def sample_service_times(params: Triangular, n: int, rng: np.random.Generator) -> np.ndarray:
    """``n`` tiempos de servicio (s) ~ Triangular(low, mode, high).

    Consume exactamente ``n`` números del flujo. Admite la triangular degenerada
    (``low == high``), que numpy rechaza.
    """
    if params.low == params.high:
        return np.full(n, float(params.low))
    return rng.triangular(params.low, params.mode, params.high, size=n)


def generate_spectators(config: Config, rngs: RngStreams) -> list[Spectator]:
    """Crea los ``config.n_spectators`` espectadores con sus atributos iniciales.

    Los campos que se rellenan durante la simulación quedan con su valor por
    defecto. ``id`` va de 0 a N-1 en orden de llegada. Determinista dada la
    semilla.
    """
    n = config.n_spectators

    t_arrival = np.sort(sample_arrival_times(config.active_profile, n, rngs["arrivals"]))

    assign = rngs["assignment"]
    zone_idx = _choice(assign, n, config.zone_share)
    gates = assign.integers(1, config.gates_per_zone + 1, size=n)
    blocks = assign.integers(1, config.blocks_per_zone + 1, size=n)

    group_names = list(config.groups)
    group_idx = _choice(rngs["group"], n, [config.groups[g].share for g in group_names])
    factors = np.array([config.groups[g].speed_factor for g in group_names])[group_idx]

    speeds = sample_truncated_normal(config.speed_mps, n, rngs["speed"]) * factors
    distances = rngs["distance"].uniform(config.distance_m.low, config.distance_m.high, size=n)
    services = sample_service_times(config.service_time_s, n, rngs["service"])

    return [
        Spectator(
            id=i,
            zone=config.zones[zone_idx[i]],
            gate=int(gates[i]),
            block=int(blocks[i]),
            tier=config.tier_of_block(int(blocks[i])),
            group=group_names[group_idx[i]],
            speed_mps=float(speeds[i]),
            distance_m=float(distances[i]),
            t_arrival=float(t_arrival[i]),
            service_s=float(services[i]),
        )
        for i in range(n)
    ]
