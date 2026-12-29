# Contrato de salida

Un levantamiento publicado vive en `output/<run>/`:

```
output/<run>/
├── functional_doc/
│   ├── guia-funcional.md          guía (obligatoria; en inglés, functional-guide.md)
│   └── node_md/
│       ├── 01-<slug>.md           una ficha por proceso de negocio
│       ├── …
│       ├── 90-glossary.md         glosario
│       └── 99-open-questions.md   preguntas abiertas consolidadas
└── traceability/
    ├── claims.jsonl               todas las afirmaciones con su origen y confianza
    ├── process-map.json           estructura aprobada
    ├── decisions.json             decisiones tomadas sobre dudas (si las hay)
    ├── omissions.json             afirmaciones no citadas a propósito (si las hay)
    ├── sources.json               inventario y huellas de las fuentes
    ├── coverage-report.md         veredicto, criterios y huecos
    └── closing-report.md          informe de cierre (ver abajo)
```

`functional_doc/` es el entregable: una carpeta que cualquier consumidor que espere
documentación funcional formada por una guía y fichas puede tomar tal cual. El nombre
de la guía depende del idioma de la ejecución (`guia-funcional.md` en español,
`functional-guide.md` en inglés) y la carpeta `node_md/` es fija. `traceability/` sirve para
auditorías y ejecuciones posteriores; quien consume la documentación funcional no lo
necesita.

## Idioma

Cada ejecución tiene un idioma, `es` o `en`, fijado con `extract.py init --lang`. Todo
lo que produce va en ese idioma. Los títulos y marcas de este documento son los de
español; el validador exige en inglés sus equivalentes:

| Español | Inglés |
|---|---|
| `(deducido)` / `(confirmado)` | `(derived)` / `(confirmed)` |
| `## Preguntas abiertas` / `## Trazabilidad` | `## Open questions` / `## Traceability` |
| `No se identifican en las fuentes.` | `None identified in the sources.` |
| APTO / APTO CON RESERVAS / NO APTO | FIT / FIT WITH RESERVATIONS / NOT FIT |

La lista completa está en `.agents/skills/_shared/levantia_i18n.py`.

## Guía (`guia-funcional.md`)

Secciones, en este orden: Qué problema resuelve · Actores y responsabilidades ·
Recorrido general y puntos de decisión · Mapa de procesos · Magnitudes y alcance de lo
observado · Cómo leer este levantamiento · Limitaciones de las fuentes · Trazabilidad.
El mapa de procesos enlaza todas las fichas.

## Ficha de proceso (`node_md/NN-<slug>.md`)

Secciones: Propósito y alcance · Actores · Recorrido · Reglas de negocio · Excepciones
y recuperación · Datos y estados · Integraciones · Tareas programadas · Preguntas
abiertas · Trazabilidad. Una sección sin información en las fuentes dice
«No se identifican en las fuentes.».

## Convenciones dentro de los documentos

- Idioma: el de la ejecución, vocabulario de negocio.
- Citas: `[C-000012]` o `[C-000012, C-000013]` al final de la línea.
- Lo deducido: la marca `(deducido)` en la misma línea.
- Lo resuelto por el usuario: la marca `(confirmado)` en la misma línea; su origen en
  Trazabilidad es la decisión `D-nnn`.
- Hipótesis: solo en «Preguntas abiertas», como
  `- **PA-001** — Pregunta. Hipótesis: … Impacto: …`.
- Trazabilidad: tabla generada con la confianza y el origen de cada afirmación citada
  (documento y líneas, relativos al conjunto de fuentes). No se edita a mano.
- Sin enlaces a ficheros fuente ni rutas absolutas locales, para que la carpeta pueda
  moverse.

## Informe de cierre

`traceability/closing-report.md`, en el idioma de la ejecución, lo genera `survey.py publish` solo a
partir de los datos guardados (no puede afirmar nada que la ejecución no registrara):

1. Qué viene de las fuentes, qué se ha deducido y qué ha confirmado el usuario, por
   proceso y en total, con las preguntas abiertas.
2. Lo deducido por proceso; cada deducción con su motivo está en el anexo A.
3. Decisiones: pregunta, opción recomendada, opción elegida (se marcan las respuestas
   distintas de la recomendada) y resultado; los asuntos dejados abiertos sin
   preguntar, con su motivo.
4. Preguntas abiertas pendientes por proceso, con su impacto.
5. Calidad de las fuentes: contenido solo técnico, contradicciones, vigencia de las
   afirmaciones de negocio, documentos sin afirmaciones y ficheros no analizados.
6. Cobertura: veredicto y criterios con huecos.
7. Qué documentación pedir (`requests` de la evaluación de cobertura).
