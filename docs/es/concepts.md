# Conceptos

## Levantamiento funcional

Descripción, en lenguaje de negocio, de cómo funciona hoy un sistema existente: qué
problema resuelve, quién participa, el recorrido de extremo a extremo y sus
decisiones, las reglas con su condición y su resultado, las excepciones, los datos y
estados de negocio, las integraciones, las tareas programadas, las magnitudes y los
huecos que dejan las fuentes. No describe la implementación ni diseña el sistema
futuro.

LevantIA lo construye **solo a partir de la documentación aportada**, tenga la forma
que tenga.

## Conjunto de fuentes

Una carpeta bajo `source/` con la documentación de un sistema: informes, análisis por
artefacto, listas de requisitos, manuales convertidos a Markdown o texto plano. No se
presupone estructura, nomenclatura ni productor. Ver [pautas de entrada](input-guidelines.md).

## Ejecución

Un levantamiento de un conjunto de fuentes, identificado por un id de ejecución
(`process/<run>/`). Una ejecución queda ligada a los bytes exactos de sus fuentes: si
cambian, se empieza otra. Se puede retomar en cualquier punto.

## Lote

Un fragmento acotado del conjunto de fuentes (por defecto, unos 48 KB de texto),
cortado por títulos cuando es posible. Es la unidad de lectura: mantiene el contexto
acotado, de modo que cualquier tamaño de corpus se procesa igual, solo que con más
lotes.

## Afirmación

Un hecho atómico sobre el sistema extraído de un lote. Cada afirmación tiene:

| Campo | Significado |
|---|---|
| `id` | `C-nnnnnn`, asignado al incorporarla. |
| `kind` | actor, process, step, decision, rule, exception, data_entity, state, integration, job, screen, metric, term, constraint, question. |
| `subject` | Proceso o capacidad de negocio al que pertenece. El mapa de procesos se construye a partir de estos temas. |
| `statement` | Un hecho en lenguaje de negocio, en el idioma de la ejecución. |
| `confidence` | `declared`, `derived`, `hypothesis` o `confirmed` (ver abajo). |
| `basis` | Por qué se deduce, o por qué una hipótesis es plausible. |
| `sources` | Origen exacto: ruta del documento y rango de líneas. |
| `relevance` | `business`, o `technical_only` para contenido sin comportamiento de negocio. |
| `validity` | current, historic, planned o unknown. |
| `technical_refs` | Nombres de programas, tablas o campos, separados del enunciado de negocio. |
| `decision` | Solo en afirmaciones confirmadas: la decisión (`D-nnn`) que la produjo. |

El catálogo de afirmaciones es el **punto de desacople**: sea cual sea la forma de la
entrada, acaba convertida en afirmaciones con esta estructura, y todo lo posterior
trabaja solo con afirmaciones.

## Confianza

- **Declarada**: la fuente lo dice.
- **Deducida**: se sigue de lo que dice la fuente. En el levantamiento lleva la marca
  *(deducido)*.
- **Hipótesis**: plausible pero sin respaldo (un significado adivinado por un nombre,
  un actor que falta, un volumen probable). Nunca aparece como hecho: el agente
  pregunta al usuario o la deja como pregunta abierta.
- **Confirmada**: el usuario resolvió una duda en una decisión. Nunca se extrae;
  la crea `survey.py decide` a partir de la respuesta. En el levantamiento lleva la
  marca *(confirmado)* y su trazabilidad apunta a la decisión.

Cuando una fuente declara su propia incertidumbre («inferido», «supuesto»,
«pendiente»), la afirmación la hereda.

## Mapa de procesos

La estructura del levantamiento: qué procesos de negocio hay y qué temas pertenecen a
cada uno. Es la única decisión estructural que aprueba el usuario. Los temas que no
forman parte del levantamiento se excluyen con su motivo; las afirmaciones solo
técnicas quedan fuera automáticamente.

## Decisión

`D-nnn`: el registro de cómo se resolvió una duda (`survey/decisions.json`, publicado
en `traceability/decisions.json`). Guarda las afirmaciones dudosas, la pregunta, las
dos propuestas, cuál se recomendó, la opción elegida y la respuesta literal. Las
opciones 1 a 3 crean una afirmación confirmada que sustituye a las dudosas; la opción
4 las mantiene como pregunta abierta. El agente también puede dejar un asunto abierto
sin preguntar (`by: agent`) cuando no cambia nada del levantamiento, con su motivo.

## Pregunta abierta

`PA-nnn`: algo que las fuentes no resuelven, con una hipótesis de trabajo y su
impacto, dirigida a quien conoce el sistema. Se define en la ficha a la que afecta y
se consolida en `node_md/99-open-questions.md`.

## Cobertura

La evaluación del levantamiento frente a los [criterios mínimos](criteria.md), con
evidencia por criterio, los huecos que cerrar y un veredicto: APTO, APTO CON RESERVAS
o NO APTO.
