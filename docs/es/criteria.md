# Criterios mínimos de un levantamiento funcional

Un levantamiento se juzga por su contenido, no por tener los títulos. Los criterios
están definidos en `.agents/skills/_shared/criteria.json` y de ellos sale el veredicto.

| Id | Criterio | Tipo | Qué exige |
|---|---|---|---|
| C01 | Propósito y contexto del sistema | Obligatorio | Qué problema resuelve el sistema, para quién y en qué contexto de negocio. |
| C02 | Actores y responsabilidades | Obligatorio | Personas, roles, unidades y sistemas externos, con quién solicita, decide, ejecuta y acredita. «El sistema» no es un actor. |
| C03 | Recorrido de extremo a extremo con puntos de decisión | Obligatorio | Pasos ordenados y decisiones explícitas, en la guía y en cada ficha. |
| C04 | Organizado por procesos de negocio | Obligatorio | Las fichas son procesos o capacidades de negocio, no programas, ficheros ni tablas. |
| C05 | Reglas con condición y resultado | Obligatorio | Las reglas indican condición y resultado; se describen errores, casos límite y recuperación. |
| C06 | Datos y estados de negocio | Obligatorio | Objetos de negocio, significado, estados, transiciones y sistema que manda; no listas de campos. |
| C07 | Integraciones | Obligatorio | Qué se intercambia, con quién, en qué sentido y cuál es la fuente fiable. |
| C08 | Tareas programadas y operación | Recomendado | Procesos por lotes o programados, disparo, frecuencia y recuperación, o su ausencia. |
| C09 | Vigencia | Recomendado | Lo vigente, lo histórico y lo previsto distinguidos donde importa. |
| C10 | Origen y confianza | Obligatorio | Cada afirmación remite a su origen; lo deducido marcado; las hipótesis nunca como hechos. |
| C11 | Huecos declarados | Obligatorio | Contradicciones e información que falta como preguntas abiertas con hipótesis e impacto. |
| C12 | Magnitudes | Recomendado | Volúmenes, picos, concurrencia y calendarios, o constancia de que las fuentes no los aportan. |
| C13 | Glosario | Recomendado | Términos y códigos que usa el negocio, definidos en lenguaje de negocio. |

## Veredicto

- **NO APTO**: al menos un criterio obligatorio no se cumple.
- **APTO CON RESERVAS**: algún criterio se cumple a medias, o uno recomendado no se cumple.
- **APTO**: se cumplen todos los obligatorios y ninguno queda a medias.

Los criterios obligatorios no pueden marcarse como «no aplica».

## Salvaguardas mecánicas

La evaluación es un juicio del LLM, pero el script rechaza algunas incoherencias:

- C02 no puede cumplirse si no se extrajo ninguna afirmación de actor.
- C10 depende de la comprobación del levantamiento, que debe pasar antes de evaluar.
- C11 no puede cumplirse si quedan dudas abiertas pero ninguna pregunta abierta.
- C12 no puede cumplirse sin afirmaciones de magnitud con respaldo.
- Todo criterio cumplido o parcial debe apuntar a una sección existente del borrador.

## Qué significa el veredicto

El veredicto describe el levantamiento y, a través de él, las fuentes. Unas fuentes
pobres producen un levantamiento corto, con muchas preguntas abiertas y un NO APTO
honesto; es el resultado esperado, no un fallo de la ejecución. La lista de huecos
indica qué hay que conseguir a continuación.
