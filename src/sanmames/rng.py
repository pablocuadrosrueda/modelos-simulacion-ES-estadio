"""Flujos de números aleatorios independientes por fuente de azar.

Cada fuente tiene su ``numpy.random.Generator``, derivado de la semilla de la réplica
con ``SeedSequence`` y un índice fijo (su posición en :data:`STREAM_NAMES`): la misma
semilla reproduce la réplica y consumir más o menos números de una fuente no altera las
demás (números aleatorios comunes, memoria §5.3). Solo se añaden nombres al final.
"""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np

STREAM_NAMES: tuple[str, ...] = (
    "arrivals",  # franja e instante de llegada
    "assignment",  # macrozona, puerta y bloque
    "group",  # estándar / mayores / PMR
    "speed",  # velocidad de marcha
    "distance",  # distancia puerta -> asiento
    "service",  # servicio en torno
    "read_failure",  # I2: ocurrencia y tiempo extra
    "vomitory",  # paso por el vomitorio
    "seat_conflict",  # I1: ocurrencia y resolución
    "turnstile_failure",  # I3: tiempo entre fallos y reparación
    "exit_choice",  # desempates al elegir salida
    "reaction",  # tiempo de reacción a la alarma
    "gate_choice",  # desempates al redirigir (I4)
)
"""Fuentes de azar. El índice de cada nombre es su posición: no reordenar."""

STREAM_INDEX: dict[str, int] = {name: i for i, name in enumerate(STREAM_NAMES)}


def _key_ints(key: tuple[str | int, ...]) -> tuple[int, ...]:
    """Codifica una identidad ``(str | int, ...)`` como enteros >= 0, sin ambigüedad.

    Cada parte va precedida de una etiqueta de tipo (0 = entero, 1 = texto), y el
    texto se codifica en UTF-8 con un byte inicial para que ``"A"`` y ``"\\x00A"``
    no coincidan.
    """
    out: list[int] = []
    for part in key:
        if isinstance(part, bool) or not isinstance(part, (int, np.integer, str)):
            raise TypeError(f"Las partes de la clave deben ser str o int >= 0, no {part!r}")
        if isinstance(part, str):
            out += [1, int.from_bytes(b"\x01" + part.encode("utf-8"), "big")]
        else:
            if part < 0:
                raise ValueError(f"Las partes enteras de la clave deben ser >= 0, no {part!r}")
            out += [0, int(part)]
    return tuple(out)


class RngStreams:
    """Colección de generadores independientes, uno por fuente de azar.

    ``seed`` es la semilla (entero >= 0) de la réplica. Los generadores se crean bajo
    demanda y se cachean: ``rngs["x"]`` es siempre el mismo objeto en una réplica.
    """

    def __init__(self, seed: int) -> None:
        if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or seed < 0:
            raise ValueError(f"seed debe ser un entero >= 0, no {seed!r}")
        self.seed = int(seed)
        self._cache: dict[str, np.random.Generator] = {}

    @staticmethod
    def seed_sequence(seed: int, name: str) -> np.random.SeedSequence:
        """``SeedSequence`` del flujo ``name`` para la semilla ``seed``.

        Equivale al hijo ``STREAM_INDEX[name]`` de ``SeedSequence(seed).spawn``,
        pero sin depender del orden en que se piden los flujos.
        """
        try:
            idx = STREAM_INDEX[name]
        except KeyError:
            raise KeyError(f"Flujo aleatorio desconocido: {name!r}. Ver STREAM_NAMES.") from None
        return np.random.SeedSequence(entropy=seed, spawn_key=(idx,))

    def __getitem__(self, name: str) -> np.random.Generator:
        gen = self._cache.get(name)
        if gen is None:
            gen = np.random.default_rng(self.seed_sequence(self.seed, name))
            self._cache[name] = gen
        return gen

    def substream(self, name: str, *key: str | int) -> np.random.Generator:
        """Generador nuevo derivado del flujo ``name`` y de la identidad ``key``.

        Para fuentes por recurso (p. ej. un torno ``("A", 1, 2)``): depende solo de la
        semilla, del flujo y de ``key``, no del orden ni del número de recursos. No
        consume números de ``rngs[name]`` ni se cachea.
        """
        base = self.seed_sequence(self.seed, name)
        return np.random.default_rng(
            np.random.SeedSequence(entropy=self.seed, spawn_key=(*base.spawn_key, *_key_ints(key)))
        )

    def get(self, name: str) -> np.random.Generator:
        """Alias de ``rngs[name]``."""
        return self[name]

    def __iter__(self) -> Iterator[str]:
        return iter(STREAM_NAMES)

    def __repr__(self) -> str:
        return f"RngStreams(seed={self.seed})"
