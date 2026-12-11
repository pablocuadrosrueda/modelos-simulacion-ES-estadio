# Estado del proyecto

_Última actualización: 2026-11-25. **Inc0–Inc6 completos.** La memoria de la
Parte 2 está integrada y lista en `docs/memoria_parte2/Memoria_Parte2.pdf`
(28 páginas, fuente LaTeX en `docs/memoria_parte2/latex/`); qué se entrega y cómo
reproducirlo, en `docs/ENTREGA.md`. Entrega de la memoria: 11 de diciembre de
2026; defensa: 14 o 17 de diciembre._

## Estado final

* **Ajuste editorial de T6.3 (2026-12-11, petición de Chema):** el apartado de
  uso de IA precisa el apoyo en la redacción y revisión de algunas partes de la
  memoria e indica su elaboración y maquetación en LaTeX. Se elimina la ficha
  de Anthropic/Claude y se regenera el PDF final desde las fuentes.
* **Hecho:** modelo completo (entrada, asiento, salida, incidencias I1–I4 y
  evacuación), campaña definitiva (2.965 réplicas de 19 escenarios en
  `results/final`), figuras, verificación interna de A, B y C, y memoria única de
  la Parte 2 con fecha en la portada y sin textos pendientes.
* **Validación:** interna y de coherencia con la Parte 1. **No hay validación
  externa** con datos reales de colas, salida o evacuación, y el ritmo por torno
  no se ha comprobado en la fuente F2; la memoria lo declara como limitación.
* **Pendientes manuales (fuera del repo):**
  1. Revisión del PDF por el usuario antes de entregarlo.
  2. Entrega (11 de diciembre de 2026) y preparación de la defensa.
* **Parte 1:** no se modifica (decisión del grupo, 2026-12-10). Los cambios
  respecto a la especificación (ρ de X2 = 0,81, cierre de X6 en t = −30 min, X5
  con 9 acomodadores, tamaño de réplicas) y su motivo quedan en la sección 3 de
  la memoria de la Parte 2.

## Hecho

**Inc0 · completado.** Paquete `sanmames` (`pyproject.toml`, `Makefile`, ruff y
pytest), `configs/base.json` + experimentos X0–X7 y S1 como diff, `config.py`
(carga, fusión profunda, validación estricta), `rng.py` (`RngStreams`, un
generador por fuente), contratos (`entities.py`, `metrics.KPI_COLUMNS`,
`runner.SimContext`, stubs con docstring) documentados en `docs/CONTRATOS.md`, y
docs para agentes. Automatización (T0.5, PR #7): CI con ruff + pytest en Python
3.10 y 3.12 y job de docs (`scripts/check_pr_docs.py`), plantilla de PR,
`make check`, `make hooks` y `make docs-check`. Pendiente fuera del repo: activar
la protección de `main` exigiendo esos checks.

**Inc1 · rebanada vertical — completado.**

* T1.1 (A, hecho; PR #1): `arrivals.py`. Franja por perfil + instante uniforme;
  zona/puerta/bloque, grupo, velocidad (normal truncada por inversión de la FDA)
  y distancia, cada uno de su flujo y vectorizados. Espectadores **ordenados por
  llegada** (`id` crece con `t_arrival`); los atributos no dependen del perfil
  (NRC en X2). Tests en `tests/test_arrivals.py` (chi-cuadrado α = 0,001).
* T1.2 (A, hecho; PR #2): `entry.py` con un `PriorityResource` por puerta,
  `priority_of` y `entry_process` sin incidencias por `spectator.gate`. Espera
  hasta `t_arrival` (D16); servicio en torno como atributo `service_s` (D17).
* T1.3 (B, hecho; PR #4): `stadium.py`. Vomitorio FIFO de `vomitory_capacity`
  plazas por `(zona, bloque)`, `stewards_per_zone` acomodadores por zona,
  `seating_process` sin conflictos e `is_late`. Paso por vomitorio sorteado por
  `id` en E0 (D18).
* T1.4 (C, hecho; PR #6): `run_replica`, llegada → entrada → asiento, hasta
  sentarse todos o alcanzar `max_sim_hours` desde apertura (D19). Todas las
  columnas de `SPECTATOR_COLUMNS` y metadatos. `configs/dev/i1_mini.json`: 600
  espectadores, zona A, FIFO, sin incidencias. Alcance inicial ampliado después por T2.8/T3.3/T4.3.
* T1.5 (C, hecho; PR #3): KPIs de entrada y cola máxima por puerta. Utilización
  nominal desde apertura (D12); esperas pendientes no se sustituyen por ceros;
  métricas de fases futuras en NaN.
* T1.6 (C, hecho; PR #9): réplicas con semillas comunes entre variantes, tabla
  con las columnas acordadas y CLI que acepta nombres o rutas de experimento y
  guarda `results/<fichero>_kpis.csv`. Incluye corrección numérica en métricas
  para esperas nulas con redondeo s/min (tolerancia 1e-9 min), con tests.
* T1.7 (C, hecho; PR #10): siete pruebas nuevas de conservación en cada
  transición, cola pendiente al alcanzar el límite y muchos tornos frente a una
  puerta saturada con las mismas llegadas y servicios. Los dos xfail de salida
  se activaron posteriormente en T3.3/T3.4.

**Inc2 · completado.**

* T2.3 (A, hecho; PR #14): I3 en
  `entry.py`. Cada torno `(zona, puerta, k)` alterna Exponencial(`mtbf_min`) en
  marcha y Uniforme(`repair_min`) parado; pide una plaza con `PRIORITY_FAILURE`
  y `preempt=False` (adelanta a toda la cola, también a `PRIORITY_HIGH`, sin
  cortar un servicio), suma en `failed_turnstiles` y registra `I3` con
  `resource = "A-G1-T2"`, `t_start` y `t_end`. `turnstile_failure_process` lanza
  un sub-bucle por torno; nueva `start_turnstile_failure_processes(ctx)` para E0.
  Generador por torno con `RngStreams.substream` (D22): calendario idéntico con
  2, 3 o 4 tornos. Además, sin cola `t_start_control = t_arrival` exacto (aviso
  de B sobre redondeo s/min). Tests en `tests/test_turnstile_failure.py`,
  `tests/test_rng.py` y `tests/test_entry.py`.
* T2.4 (A, hecho; PR #8): `priority_of` con `queue_discipline == "priority"`:
  los grupos de `priority_groups` piden con `PRIORITY_HIGH` y adelantan a los
  normales; no expulsiva (`preempt=False`) y FIFO dentro de cada nivel (D20).
  Tests en `tests/test_entry.py`, con un escenario exacto a mano y la
  comprobación, con la misma semilla, de que X3 baja la espera de mayores y PMR.
* T2.5 (B, hecho; PR #13): I1 en
  `incidents.py` (`sample_seat_conflicts`, `has_seat_conflict`, `seat_conflict`)
  e integrado en `seating_process`: al llegar al asiento, con `u < prob`, el
  espectador retiene la plaza del vomitorio, espera a un acomodador de su zona y
  resuelve en Triangular(1, 3, 10) min. Ocurrencia y duración sorteadas en E0 por
  `id` (D21, números comunes). Tests en `tests/test_seat_conflict.py`.
* T2.6 (B, hecho; PR #5): `log_incident` y `gate_closure_process` (I4): cierra la
  puerta en `start_min`, registra `I4`, la reabre tras `duration_min` y dispara
  `reopen_event`, que se sustituye por uno nuevo (D13). La elección de puerta
  llega con T2.7; lanzada desde el runner en T2.8 (C).
* T2.7 (A, hecho; PR #16): `choose_gate`
  en `entry.py`, evaluado al llegar (E1). Puerta asignada abierta: esa. Cerrada
  con `redirect_on_gate_closure`: la abierta de su macrozona con menos cola por
  `(len(queue), count, nº de puerta)`, sin azar; sin redirección o sin otra
  abierta: espera en un bucle que lee `reopen_event` en cada vuelta y entra en
  su puerta en orden de llegada (D13). `gate_used` es la puerta real. Quien ya
  está en cola al cerrarse sigue su curso (hipótesis D23, pendiente del grupo).
  Tests en `tests/test_choose_gate.py`, incluido X6 saturado en punta.

* T2.2 (A, hecho; PR #21): I2 en `entry.py`.
  `build_entry_resources` sortea en E0, del flujo `read_failure`, un `u` y un
  extra Uniforme(`extra_s`) por `id` (`sample_read_failures`) y los guarda en
  `EntryResources`; hay relectura si `u < prob` (`has_read_failure`, D26). La
  relectura sigue al servicio sin liberar el torno: `read_failure = True`,
  `t_end_control` incluye el extra e incidencia `I2` de la puerta usada. Mismos
  fallos y extras con 2/3/4 tornos y con otro perfil; al subir `prob` el
  conjunto crece. Tests en `tests/test_read_failure.py`.
* T2.1 (A, hecho; PR #25): comprobación de
  capacidad de la memoria (§4.3) en `src/sanmames/capacity.py` (E[S], disponibilidad,
  capacidad, ρ en la franja pico real, vomitorios, vaciado y evacuación) y con
  simulación (reparto, ritmo por torno con cola ≈ teórico, 2/3/4/10 tornos,
  utilización), con X0 completo. Tests en `tests/test_capacity.py`, script
  `scripts/validate_capacity.py` y resultados en `docs/VERIFICACION.md`: todas las
  comprobaciones cuadran. Réplica completa de X0: 3,0 s (10 réplicas: 30,2 s).
* Estudio X6 (A, hecho; PR #28; no es tarea del tablero): sensibilidad del instante del cierre I4 (`start_min` de −45 a +20,
  10 y 20 min, con y sin redirección, 5 réplicas con semillas comunes) en
  `scripts/study_gate_closure.py` y `docs/ESTUDIO_X6.md`. Con redirección el cierre
  se absorbe siempre; sin ella el efecto es máximo a −30 (+292 ± 24 s de espera
  media en A-1, +0,67 p. p. de entrada tardía) y nulo a +20 (+4 s). **Decidido (D31):
  `start_min = −30`**, ya aplicado en `configs/base.json` con un test de regresión.

**Inc3: completado.**

* T3.1 y T3.2 (B, hecho; PR #15): `exit.py` con
  `exit_pass_time_s` (60 / (anchura * 66), unos 0,23 s), `build_exit_resources`
  (6 salidas de capacidad 1 por zona), `release_time_min` (simultánea, o la grada
  superior `exit_stagger_min` después), `choose_exit` (menos cola, sin bloqueadas,
  desempate con números comunes, D24) y `exit_process` (liberación, marcha, cola y
  paso). Tests en `tests/test_exit.py`, incluida la validación del apartado 4.3 de
  la memoria: 12.195 personas de una zona cruzan las 6 salidas en 7,7 min.

**Inc4: completado.**

* T4.1 y T4.2 (B, hecho; PR #19): `emergency.py`
  con `status_at_alarm` (no ha llegado, en cola exterior, dentro o ya fuera),
  `alarm_process` (fase de evacuación, accesos cerrados, reacción sorteada por
  `id`, salidas ensanchadas, salida 1 de la zona A bloqueada si toca, e
  interrupción de los procesos de los espectadores) y `evacuation_process`
  (abandono o reacción, marcha más rápida, salida con menos cola y `t_safe`).
  Decisión D28. Tests en `tests/test_emergency.py`, incluida la validación del
  apartado 4.3 de la memoria: una macrozona evacúa en 5,9 min, y en 7,1 min con
  una salida bloqueada.
* T4.3 (C, hecho; PR #24): el runner admite I2 y emergencia; cada recorrido
  captura la interrupción de la alarma y sigue con la evacuación. KPIs de
  emergencia y metadatos de fin y alarma (D30).

**Inc5: completado.**

* T5.1 a T5.3 (C, hecho; PR #26 y #29): piloto y campaña definitiva de **2.965
  réplicas de 19 escenarios** (13 principales de X0 a X7, con X5 en 3, 6 y 9
  acomodadores y X6 en -30, y seis de S1), entre 30 y 247 réplicas por escenario
  hasta que la semianchura del IC de la espera media no pasa del 5 % (máximo
  4,99 %). Datos en `results/final`, informe en `docs/RESULTADOS_T5.3.md`
  (`scripts/report_campaign.py`), calculados con el commit `fd6475c`. T5.2 (PR
  #17): IC t de Student, réplicas necesarias y contrastes emparejados por semilla.

* T5.4 (B, hecho; PR #27): tiempo de réplica de
  los 13 escenarios en `docs/VERIFICACION.md`, de 3,4 a 4,3 s, y 4,7 s en X7. En
  X7 bajaba de 6,9 s al quitar una búsqueda en todas las incidencias para cada
  espectador al evacuar; resultados idénticos. Sin más cuellos de botella en los
  módulos de B.

**Inc6: completado.**

* T6.1 (C, hecho; PR #30): figuras P1 a P8 y S1 en PNG y SVG con IC del 95 %,
  en `results/figures` (`scripts/plot_results.py`, índice en
  `docs/GRAFICAS_T6.1.md`).
* T6.2 (A, B y C, hecho; PR #33, #32 y #31). Evidencia: `docs/VERIFICACION.md`
  (A), `docs/VALIDACION_T6.2.md` y `scripts/validate_b.py` (B),
  `docs/VERIFICACION_C_T6.2.md` y `scripts/verify_results.py` (C). No hay
  validación externa con datos reales de colas ni la cifra publicada de F2: se
  declara como limitación.

* T6.2, parte de A (hecho; PR #33):
  entrada y capacidad contrastadas con `results/final` **sin regenerar datos**
  (`scripts/validate_final.py`, `tests/test_validacion_entrada.py`, resultados en
  `docs/VERIFICACION.md`). Cuadran con la memoria: E[S] 4,3 s (I2 3,001 ± 0,011 %),
  disponibilidad 97,4 % (I3 60,1 ± 1,0 averías frente a 59,4), 13,54 pers/min
  medidos con cola frente a 13,59, ρ = 0,70 / 0,93 / 1,40, repartos por zona,
  franja y grupo (χ², p ≥ 0,2), conservación en las 2.965 réplicas y números
  comunes (KPIs de entrada idénticos semilla a semilla). Nuevo modelo fluido en
  `capacity.py`: reproduce la espera de X1_2tornos (3,83 frente a 4,02 ± 0,08 min;
  P95 11,76 frente a 11,9) y del cierre X6 (9,66 frente a 9,63 ± 0,12 sin
  redirección; 0,59 frente a 0,54 con ella). Casos límite: la espera crece a
  ρ − 1 con 2 tornos, plana con 4, y cierre en −30 con/sin redirección.
  `busy_rate_per_turnstile` pasa a `capacity.py` (estaba duplicada en el test y
  el script de T2.1). No cambia ningún parámetro, hipótesis ni dato de
  `results/final`. Pendiente de B y C, listado en VERIFICACION: salida 7,7 min,
  evacuación 5,9/7,1 min, dispersión de I1, KPIs de C.

* T6.3, parte de A (hecho; PR #34): borrador
  de la Parte 2 en Markdown en `docs/memoria_parte2/` (solo hay el PDF de la
  Parte 1, sin fuente ni formato para la Parte 2). `A1_modelo_implementado.md`
  (entrada, I2, I3, números comunes y desviaciones D31, D23, D25, D33, D34, ρ de
  X2), `A2_verificacion.md` (resumen de VERIFICACION) y
  `A3_respuestas_P1_P2_P3_P4_P7.md` (respuestas con IC y n, figura, hallazgo
  frente a supuesto, limitaciones y cruces con B y C). Cifras de `results/final`
  sin regenerar. Una «PENDIENTE DE CONFIRMAR»: contraste emparejado X6 con
  redirección − X0, que no está en `comparisons.csv`. No cambia código ni datos.

* **T6.3, integración (A, hecho; PR #40).**
  `docs/memoria_parte2/INFORME_COHERENCIA.md` contrasta las cifras repetidas de
  A, B y C con `results/final` (solo lectura) y fija la regla de terminología:
  la memoria no cita nombres de código, ficheros ni números de decisión. Memoria
  única en `docs/memoria_parte2/latex/` (`main.tex` y un `.tex` por sección):
  introducción, modelo, desviaciones respecto a la Parte 1, verificación y
  método, P1–P8 en orden, sensibilidad, conclusiones y referencias, con las
  figuras de `results/figures`. Estilo de la Parte 1 (XeLaTeX, Inter, A4, misma
  cabecera). Compila con `latexmk -xelatex` (TeX Live 2026): 26 páginas, sin
  errores ni cajas desbordadas. Siguen «PENDIENTE DE CONFIRMAR», en rojo: el
  contraste sin conflictos de B (0,08 ± 0,01 puntos), la comprobación con F2 y
  la fecha de entrega. La hipótesis del cierre (cola ya formada) va como
  hipótesis adoptada con `% DECIDIR`. No cambia código, datos ni los Markdown de
  A, B y C.

## Siguiente paso

T6.3 cerrada (ver «Estado final»). Queda revisar el PDF, entregar y preparar la
defensa.

* T6.3 parte C (hecho; PR #36): `C1_metodo_estadistico_y_campana.md`,
  `C2_sensibilidad.md` y `C3_conclusiones_y_limites.md` (su PDF de lectura se
  retiró al integrar la memoria conjunta). Contraste adicional para P7 (X6 con redirección
  menos X0): +0,04989 ± 0,00346 min, 180 parejas.
* T6.3 parte B (hecho; PR #35): `B1`, `B2` y `B3` en `docs/memoria_parte2/`,
  redactados como texto final.

## Cierre de T6.3 · instrucciones por rol

Estado: las tres partes y la integración inicial en LaTeX están en `main`
(`docs/memoria_parte2/latex/`, PR #40). **Quedan cuatro cosas, y cada
una tiene dueño.** Las discrepancias de cifras están en
`docs/memoria_parte2/INFORME_COHERENCIA.md` (§5, «Qué decide cada uno»).
Reglas comunes: no tocar `results/`, `src/` ni `configs/`; no cambiar la
memoria en LaTeX (es de A; si ves algo, dilo en un aviso); cada PR actualiza
`docs/ESTADO.md` y `docs/TAREAS.md`; antes del PR, `make docs-check` limpio.
Fuente de verdad de las cifras: `results/final`.

### Rol B (Pablo Pérez, Claude Code) — rama `feat/perez-T6.3-cierre`

**Estado:** hecho en la rama `feat/perez-T6.3-cierre` (opción «reproducirlo» del
punto 1, con las 180 semillas; ver aviso de B a A).

1. **Contraste «sin conflictos» de X0** (informe, n.º 2 y 3). B2 da 4,38 % de
   entrada tardía sin conflictos (0,08 ± 0,01 puntos, 20 réplicas), y no lo
   reproduce ningún script del repo. Elige una opción y deja la evidencia:
   * **Reproducirlo:** un script en `scripts/` (por ejemplo ampliando
     `scripts/validate_b.py`) que repita X0 sin I1 con las mismas semillas, y
     una tabla en `docs/VALIDACION_T6.2.md` con n, media e IC. Recomendado con
     las 180 semillas de `results/final`, no solo con 20.
   * **Retirarlo:** quitar la frase de `B2_verificacion.md` y dejar solo lo que
     sí se reproduce.
2. **IC en B3** (informe, n.º 9–11): añadir IC y n a P5 y P6 con los valores del
   informe (por ejemplo P6: 291,73 ± 11,92 / 36,84 ± 2,39 / 6,67 ± 0,55 s,
   n = 180). Opcional: n = 5 en el caso de acomodadores casi ilimitados (n.º 15).
3. Corregir en B2 la entrada tardía y el acceso de X0 a los valores de 180
   réplicas: 4,578 ± 0,052 % y 1,972 ± 0,008 min (los de 20 réplicas pueden
   quedar solo como submuestra del contraste, diciéndolo).
4. Avisar en `docs/AVISOS.md` a A cuando esté hecho, indicando qué opción
   elegiste en el punto 1: A actualizará el LaTeX.

### Rol C (Chema, Codex) — rama `feat/chema-T6.3-cierre`

**Preparado para revisión.** Detalle: `docs/memoria_parte2/REVISION_C_CIERRE.md`.

1. Hecho: C2 redondeado a **−0,0861 ± 0,0182 min**, n = 180; fuentes y PDF C
   corregidos, hashes y maquetación revisados (11 páginas).
2. Hecho: C3 incluye IC/n del colectivo afectado de X6: sin redirección
   9,6259 ± 0,1204 min (45); con redirección 0,5433 ± 0,0260 min (199).
3. Hecho: T6.1 confirmado como `hecho` en ESTADO/TAREAS, PR #30 fusionado.
4. Hecho: compilada y revisada la memoria única (26 páginas). Tablas 4/19 y
   resultados de C contrastados con CSV, sin discrepancias numéricas. No se
   edita el LaTeX de A; se le avisa de la legibilidad de la figura S1.
5. Hecho sobre el código integrado de `main` en `eeea932`: replay de 19
   escenarios con los 21 KPIs coincidentes; informe C actualizado. No se
   modifican `results/`, `src/` ni `configs/`.

### Grupo (los tres) — decidir antes de la entrega

* **D23 · cola ya formada en el cierre de puerta. Decidida el 2026-11-25 por el
  rol A, comunicada a B y C** (motivo y limitación en `docs/DECISIONES.md`; se
  quitan los `% DECIDIR` del LaTeX). Texto anterior: figuraba «pendiente de
  confirmar por el grupo» y la memoria la usa como hipótesis adoptada con su
  limitación (redirección optimista), con un `% DECIDIR` en el LaTeX. **Propuesta
  de A: confirmarla.** Cambiarla obligaría a repetir X6 y todo lo que depende de
  él. Si se confirma: A actualiza `docs/DECISIONES.md` (D23 «decidida») y quita el
  `% DECIDIR`. Si alguien discrepa, que lo diga en el chat del grupo antes de
  tocar nada.
* **Fecha de entrega** en la portada de la memoria (A la pone).
* **Fuente F2:** si alguno tiene el dato original, dilo en un aviso; si no, la
  memoria lo declara como limitación.

### Rol A (Pablo Cuadros, Claude Code) — después de B, C y el grupo

**Estado:** hecho en `feat/cuadros-T6.3-entrega`.

* D23 decidida (rol A, comunicada a B y C) y `% DECIDIR` retirados del LaTeX.
* Memoria con las cifras de cierre de B y C, comprobadas en `results/final` o
  `results/figures/statistics.csv` (`INFORME_COHERENCIA.md` §6). A3 actualizado.
* Figura S1 en tres paneles legibles; revisión de formato de las 26 páginas.
* Paquete de entrega: `docs/ENTREGA.md`, README al día y
  `docs/memoria_parte2/Memoria_Parte2.pdf`. `make check` (453 passed,
  2 skipped), `make docs-check` y `verify_results.py --replay` correctos.
* Pendientes manuales: fecha de entrega en la portada (`\fechaentrega`) y la
  limitación F2 (declarada, no comprobable con el repo).
* T6.3 `hecho`: fecha de portada puesta (11 de diciembre de 2026); sin `\pend` en la memoria.

## Reparto

| Rol | Módulos | Integrante | Sesión de agente |
|---|---|---|---|
| A | config, rng, entities, arrivals, entry | Pablo Cuadros | Claude Code |
| B | stadium, exit, emergency, incidents (I1, I4) | Pablo Pérez | Claude Code |
| C | metrics, runner, analysis, experiments, tests | Chema | Codex |

## Revisión local del rol C

Por petición de Chema: antes de implementar, describir objetivo, cambios y
dependencias. Preparar código, tests y documentación **sin commit**. Al terminar,
explicar los cambios y dar comandos completos para probarlos, con la ruta del
clon; indicar tareas siguientes con sus dependencias. Incorporar correcciones.
Commit cuando Chema lo indique; la publicación y el PR se tratan después.
Autorización vigente (2026-11-23): implementar y publicar las siguientes tareas del rol C (T5.2, T2.8, T3.3, T3.4, T4.3, T5.1 y T5.3)
por ramas/PR separados, sin fusionarlos directamente.

## Verificación

Cierre C de T6.3 (2026-11-25): `make check`, 453 passed y 2 skipped
(lentas opcionales), lint/docs-check limpios. Cifras corregidas y PDF C
reexportado; revisión
numérica/visual de la integración LaTeX, sin editarla. Replay de los 19 escenarios
tras la integración: correcto. Ver `docs/memoria_parte2/REVISION_C_CIERRE.md`.


Reparación de integración (2026-11-25): PR #37 dejó un `if` y un `with`
sin cuerpo al combinar las correcciones de A y C de `capacity.py`. Se conserva
una sola condición basada en `ANALYSIS_ONLY`, se completa el test del runner y
se mantienen las regresiones de ambos roles. `capacity.py` y los datos finales
no se modifican. Informe de reproducción regenerado con la exclusión explícita.
Validación: 453 passed y 2 skipped (lentas opcionales), lint/docs-check limpios;
19 escenarios reproducidos con los 21 KPIs coincidentes.


T6.3 C (2026-11-25): `make check`, 450 passed y 2 skipped (capacidad y réplica
completa lentas opcionales), lint y docs-check limpios. PDF de 11 páginas
revisado visualmente y cifras contrastadas
con CSV. Etiquetas P3/P6 corregidas. Tras el merge de T6.2, el verificador excluye
de la huella del modelo solo `capacity.py` (comprobación analítica no usada por
el runner); dos regresiones confirman que se siguen rechazando cambios del runner.


T6.2 C (2026-11-25, Python 3.12): `make check`, 421 passed y 1 skipped
(capacidad lenta opcional), lint y docs-check limpios. Catorce pruebas nuevas
detectan corrupción de auditoría, reloj, reparto, resumen, contrastes, precisión,
KPIs, colectivos y reproducción; comprueban invariancia al reordenar y que un
fallo no sobrescriba el informe. Se normaliza CRLF→LF al verificar el código
para admitir el checkout de Windows sin ocultar cambios reales. Reproducidos
realmente los 19 escenarios, una semilla cada uno, con los 21 KPIs y metadatos de auditoría coincidentes.

T6.2, parte de A (2026-11-25, Python 3.13.2): `make check`, 434 passed y 2
skipped (lentos opcionales; con `RUN_SLOW=1` pasan, incluida la réplica que
reproduce `kpis.csv`), lint y docs-check limpios. `git diff` sin cambios en
`results/`.

T6.1 (2026-11-25, Python 3.12): `make check`, 407 passed y 1 skipped
(prueba lenta opcional de capacidad), lint y docs-check limpios. Siete pruebas
nuevas de emparejamiento, identidades, unidades, conteo y exportación; revisión
visual de las nueve figuras. CI Windows ampliada a la exportación de figuras.

Rama T5.4 sobre `main` tras el PR #25 (Python 3.13.2): 386 passed, 1 skipped; `make lint` limpio.

Rama T4.3 con todo `main`: Python 3.12, `make check` limpio, 368 tests correctos,
sin xfail. Restaurado el import pytest necesario en conservación tras la fusión
de T3.3/T3.4; el PR #23 recoge también el arreglo de contexto del equipo.

* T1.4: `i1_mini`, semilla 20261105: 600 filas, 600 sentados, último asiento en
  t = +31,907 min.
* T1.6: `make run EXP=configs/dev/i1_mini.json REPS=3` genera tres filas en
  `results/i1_mini_kpis.csv`, semillas 20261105/20261106/20261107 y 600 entradas
  por réplica. El CSV es generado, no versionado.
* T1.7 (PR #10): siete pruebas de conservación por espectador en cada
  transición, cola pendiente al alcanzar el límite y muchos tornos con demanda
  idéntica. Desde su carpeta, `PYTHONPATH=src make test
  VENV=../modelos-simulacion-ES-estadio/.venv` y `make lint
  VENV=../modelos-simulacion-ES-estadio/.venv`. Se comparte el entorno, pero
  `PYTHONPATH=src` selecciona el código de esa carpeta.

## Hipótesis y texto pendiente para la Parte 2

* I3 conserva la definición literal D25: incluye averías posteriores a la entrada.
  El recuento no equivale al número de averías que afectaron a espectadores.
* D23 se mantiene: el cierre solo afecta a quienes llegan mientras dura; las
  personas ya en cola siguen atendidas. Cualquier cambio sería otro modelo.
* X5 resuelta por el grupo (D33): se mantienen los parámetros y la saturación
  con tres; se amplía a nueve. Resultados en `RESULTADOS_T5.3.md`.
* X6 resuelta (D31): cierre en −30, aplicado y recalculado. Corregir en la Parte
  2 el +20 de la memoria de la Parte 1; los resultados antiguos son históricos.
* Verificación de A: el pico real anticipado da ρ≈0,81, no 0,65 como decía la
  Parte 1. Corregir el texto; capacidad pura de salida ≈7,7 min y simulación
  añade marcha/cola. No se modifican parámetros por esa diferencia.
* T6.2 (A): correcciones del PDF de la Parte 2 en `docs/VERIFICACION.md`
  («Discrepancias»): ρ de X2 = 0,81; cierre I4 en −30 (D31); y matizar «la cola
  crece sin parar» con 2 tornos (crece durante la punta y se vacía después).
* Duda abierta (T6.2): §6 pide que el ritmo por torno coincida con F2. El modelo
  da 13,6 pers/min, igual al derivado de los parámetros de la memoria, pero la
  cifra publicada en F2 no está en el repo: contrastarla al redactar la Parte 2.

Resueltas el 2026-11-20 (ver `docs/DECISIONES.md`): reparto de roles (arriba),
I2/I3 en `entry.py` (D8), utilización de tornos (D12), puerta cerrada sin
redirección (D13), evacuación de quien está en tránsito (D14, hipótesis) y
medición temprana de rendimiento (D15). Resuelta el 2026-11-23: el doble D19 de
la fusión paralela se renumeró; D19 es el alcance del runner y D20 la prioridad.

## Análisis de C (T5.2, fusionada en PR #17)

IC t-Student, réplicas estimadas con el piloto, resúmenes por escenario y
diferencias emparejadas por seed. 41 pruebas propias. Formato D29/CONTRATOS.
Los dos xfail antiguos de salida ya están activados; no quedan pruebas xfail.
