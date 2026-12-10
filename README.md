# Simulación del acceso, salida e incidencias en San Mamés

Modelo de **simulación de eventos discretos** en Python 3 + [SimPy](https://simpy.readthedocs.io/)
de la entrada, permanencia, salida e incidencias del público en un partido de máxima
afluencia en el estadio de San Mamés (Bilbao): 48.775 espectadores, 24 puertas y 72 tornos.
Con él se comparan políticas de gestión (X0–X7) y la sensibilidad a los parámetros (S1).

## Integrantes

* Pablo Cuadros Rueda
* Pablo Pérez Molina
* José María Chamorro Bueno

Asignatura: **Diseño de Modelos de Simulación**, Escuela Politécnica Superior de Jaén
(Universidad de Jaén), curso 2026/2027.

## Requisitos e instalación

Requiere Python ≥ 3.10.

```bash
make install            # crea el entorno virtual e instala el paquete con pytest y ruff
```

O, sin `make`:

```bash
python3 -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

`make install` crea el entorno en `.venv/`. Si la ruta de la carpeta contiene `:`,
`python -m venv` no puede crearlo ahí y se usa `~/.venvs/modelos-simulacion-ES-estadio`
(`make venv-path` muestra la ruta; `make install VENV=/otra/ruta` elige otra). Los
comandos siguientes suponen el entorno activado.

## Uso

**Un experimento.** Guarda la tabla de KPIs por escenario y réplica en
`results/<experimento>_kpis.csv`:

```bash
python scripts/run_experiment.py --list                         # experimentos disponibles
python scripts/run_experiment.py X0 --reps 10                   # nombre o prefijo único
python scripts/run_experiment.py configs/dev/i1_mini.json --reps 3
make run EXP=X1_2tornos REPS=5
```

`configs/dev/` contiene configuraciones pequeñas (600 espectadores) para pruebas rápidas;
`configs/experiments/` contiene X0–X7 y S1, definidos como cambios sobre `configs/base.json`.
La semilla de la réplica `r` es `20261105 + r`, común a todos los escenarios (números
aleatorios comunes).

**Reproducir la campaña completa** (piloto, réplicas definitivas y S1; unos 50 min).
Usar una carpeta nueva para no mezclarla con `results/final`:

```bash
python scripts/run_campaign.py --output results/campana_nueva --workers 4
python scripts/run_campaign.py --output results/campana_nueva --workers 4 --resume  # si se interrumpe
```

**Informe y figuras** a partir de una campaña terminada (por defecto, `results/final`):

```bash
python scripts/report_campaign.py                 # escribe results/informe_campana.md
python scripts/plot_results.py --output results/figuras_nuevas   # P1–P8 y S1 en PNG y SVG
```

**Verificar la reproducibilidad.** Audita las tablas de `results/final` y, con `--replay`,
vuelve a simular una réplica por escenario y comprueba que los 21 KPIs coinciden:

```bash
python scripts/verify_results.py --replay         # escribe results/verificacion.md
```

## Tests

```bash
make test               # pytest
make check              # ruff + pytest
RUN_SLOW=1 make test    # incluye los tests lentos (réplicas completas)
```

## Estructura

```
.
├── Makefile                 # install, test, lint, format, check, run, run-base, venv-path
├── pyproject.toml
├── configs/
│   ├── base.json            # escenario base X0 con todos los parámetros
│   ├── experiments/         # X0–X7 y S1
│   └── dev/                 # configuraciones pequeñas para pruebas rápidas
├── results/
│   ├── final/               # campaña definitiva: tablas agregadas, piloto y manifest.json
│   └── figures/             # figuras P1–P8 y S1, estadísticos dibujados y manifest.json
├── scripts/                 # run_experiment, run_campaign, run_pilot, report_campaign,
│                            # plot_results, verify_results
├── src/sanmames/            # paquete: config, rng, entities, arrivals, entry, stadium,
│                            # exit, emergency, incidents, metrics, runner, analysis,
│                            # experiments, capacity
└── tests/
```

La especificación y el análisis completos están en las memorias de la Parte 1 y la
Parte 2, entregadas aparte.
