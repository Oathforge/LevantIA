# Flujo de trabajo

```
source/<set>/ ──▶ 1. extracción ──▶ afirmaciones ──▶ 2. mapa de procesos (lo aprueba el usuario)
                                                            │
output/<run>/ ◀── 5. publicación ◀── 4. cobertura ◀── 3. borrador, trazabilidad, comprobación
```

Todos los comandos se ejecutan desde la raíz del repositorio. Los lanza el agente;
esta página explica qué hace cada paso.

## 1. Extraer afirmaciones (`levantia-extract-claims`)

| Comando | Efecto |
|---|---|
| `extract.py init --source source/<set> --lang <es\|en> [--run <id>]` | Inventaría los documentos, calcula sus huellas y planifica los lotes. |
| `extract.py show --run <id> --batch B0001` | Muestra un lote con números de línea. |
| `extract.py ingest --run <id> --batch B0001` | Valida las afirmaciones redactadas, asigna ids y las guarda. |
| `extract.py status --run <id>` | Progreso y siguiente acción. |
| `extract.py digest --run <id>` | Afirmaciones agrupadas por tema. |
| `extract.py list --run <id> [filtros]` | Afirmaciones por tema, tipo, confianza, lote o id. |

La incorporación rechaza afirmaciones cuyas referencias caen fuera del documento o del
lote leído, inferencias sin justificación y tipos desconocidos. Los ficheros que no
son Markdown ni texto se informan como no analizados.

## 2. Mapa de procesos (`levantia-build-survey`)

El agente agrupa los temas en procesos de negocio, valida el mapa
(`survey.py map-check`), presenta dos alternativas al usuario y registra su respuesta
literal (`survey.py approve-map`). Cualquier cambio posterior en las afirmaciones o en
el mapa exige una nueva aprobación.

## 2b. Decisiones sobre dudas (`levantia-build-survey`)

`survey.py decisions` lista las afirmaciones dudosas (hipótesis y preguntas que
plantean las propias fuentes) por proceso y tema. El agente las agrupa por asunto y
hace una pregunta por asunto (`survey.py decide`). Un asunto que no cambia nada del
levantamiento queda abierto sin preguntar (`survey.py defer`, con su motivo).

## 3. Borrador, trazabilidad y comprobación (`levantia-build-survey`)

`survey.py scaffold` crea la guía, una ficha por proceso, el glosario y las preguntas
abiertas. El agente redacta cada ficha a partir de `survey.py claims --process <id>`.
`survey.py trace` genera las secciones de trazabilidad. `survey.py check` comprueba:

- secciones obligatorias, sin marcadores pendientes, sin enlaces rotos ni rutas locales;
- que cada cita existe, que lo deducido lleva *(deducido)* y lo confirmado
  *(confirmado)*, que las hipótesis solo aparecen en preguntas abiertas y que no se
  citan afirmaciones ya resueltas por una decisión;
- que ninguna duda queda sin decisión y que las que quedan abiertas se citan en una
  pregunta abierta;
- que cada afirmación de negocio está citada u omitida expresamente con su motivo;
- que cada pregunta abierta de una ficha está consolidada y que la trazabilidad está al día.

## 4. Cobertura (`levantia-evaluate-coverage`)

`coverage.py metrics` calcula métricas mecánicas. El agente juzga cada criterio con
evidencia y huecos (`coverage/evaluation.json`). `coverage.py check-evaluation` lo
valida y calcula el veredicto; `coverage.py report` escribe el informe en el idioma de la ejecución.

## 5. Publicación

`survey.py publish` copia el borrador evaluado a `output/<run>/functional_doc/` y la
trazabilidad a `output/<run>/traceability/`, y escribe el informe de cierre
(`closing-report.md`: qué viene de las fuentes, qué se ha deducido, qué ha confirmado
el usuario, decisiones, preguntas abiertas y qué pedir). Se niega si el borrador cambió después de
su comprobación o de su evaluación.

## Decisiones humanas

El agente asume lo que las fuentes respaldan y pregunta por lo que no: el conjunto de
fuentes, el mapa de procesos y cada asunción poco clara, duda o contradicción que
cambia el comportamiento descrito. Cada decisión ofrece dos soluciones propuestas por
el LLM (una recomendada), el texto propio del usuario y, para las dudas, dejarla como
pregunta abierta. Las preguntas llegan después del mapa, una por asunto, para que un
corpus grande no se convierta en cientos de interrupciones. Ver
`.agents/skills/_shared/human-interaction.md`.

## Retomar

El estado vive en `process/<run>/state.json`. `extract.py status --run <id>` indica la
siguiente acción tras una pausa, un reinicio de contexto o una sesión nueva.

## Estructura

```
process/<run>/            zona de trabajo privada
  inventory.json          documentos, huellas, lotes
  state.json              progreso, aprobaciones, comprobaciones
  drafts/B0001.jsonl      afirmaciones redactadas por el LLM
  claims/B0001.jsonl      afirmaciones validadas con id
  survey/process-map.json estructura aprobada
  survey/draft/           levantamiento en redacción
  survey/omissions.json   afirmaciones no citadas a propósito, con motivo
  coverage/               métricas, evaluación, informe
output/<run>/             resultado publicado
  functional_doc/         guía y fichas (ver contrato de salida)
  traceability/           afirmaciones, mapa, omisiones, fuentes, informe de cobertura
```
