<p align="center">
  <img src="docs/assets/levantia-banner.jpg" alt="LevantIA: levantamiento funcional automatizado y trazable" width="100%">
</p>

<div align="center">

# LevantIA

[![Licencia](https://img.shields.io/badge/licencia-Apache_2.0-blue)](LICENSE)
[![Versión](https://img.shields.io/badge/versión-1.0.0-brightgreen)](VERSION)
![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Dependencias](https://img.shields.io/badge/dependencias-ninguna-success)
![Agent Skills](https://img.shields.io/badge/Agent_Skills-SKILL.md-8A2BE2)
![Markdown](https://img.shields.io/badge/entrada-Markdown-000000?logo=markdown)

[English](README.md) · **Español**

</div>

LevantIA es un agente de IA que lee la documentación de un sistema existente y elabora
su **levantamiento funcional**: qué hace, quién participa, qué reglas aplica y qué
falta por saber.

[Qué obtienes](#qué-obtienes) · [Cómo se usa](#cómo-se-usa) · [Ejemplo](#ejemplo) · [Cómo funciona](#cómo-funciona) · [Documentación](#documentación)

## Qué obtienes

- Una **guía funcional** y una **ficha por proceso de negocio**.
- Un **glosario** y una lista de **preguntas abiertas**.
- Cada afirmación con su **origen** y su grado de **confianza**. Lo que no está en las
  fuentes no se inventa.
- Un **informe de cobertura** con veredicto: APTO, APTO CON RESERVAS o NO APTO.

El levantamiento sale en español o en inglés: el idioma en que lo pidas, o el que
indiques expresamente. El agente te contesta en el idioma en que le escribas.

## Cómo se usa

**Necesitas:** Python 3.11+ y un asistente de IA que pueda leer archivos y ejecutar
comandos en tu equipo (por ejemplo, OpenCode o Claude Code).

**1. Descarga LevantIA**

```bash
git clone https://github.com/Oathforge/LevantIA.git
cd LevantIA
```

**2. Copia la documentación de tu sistema** en una carpeta dentro de `source/`, en
Markdown (`.md`) o texto (`.txt`). Convierte antes los Word o PDF.

```bash
mkdir source/mi-sistema
cp /ruta/a/tu/documentacion/*.md source/mi-sistema/
```

**3. Abre tu asistente de IA** en la carpeta `LevantIA`.

**4. Pídele el levantamiento:**

> Lee `levantia_agent.md` y haz el levantamiento funcional de `source/mi-sistema`.

**5. Responde a sus preguntas.** Primero te propondrá la lista de procesos para que la
apruebes y después te preguntará las dudas importantes.

**Resultado:** está en `output/<ejecución>/functional_doc/`. Empieza por
`guia-funcional.md` (en inglés, `functional-guide.md`).

Si la sesión se interrumpe, escribe: *«Lee `levantia_agent.md` y continúa el
levantamiento donde lo dejaste».*

> [!IMPORTANT]
> Tu asistente envía lo que lee al proveedor del modelo que uses. Comprueba que puedes
> compartir esa documentación. Git ignora por defecto `source/*/`, `process/` y
> `output/`.

## Ejemplo

En [`examples/municipal-library/`](examples/municipal-library/) hay documentación
**ficticia** de una biblioteca municipal: socios, préstamos y reservas. Para probar:

```bash
cp -r examples/municipal-library source/biblioteca
```

> Lee `levantia_agent.md` y haz el levantamiento funcional de `source/biblioteca`.

LevantIA propondrá procesos como *gestión de socios*, *préstamos y devoluciones* y
*reservas*, y preguntará por las dudas, por ejemplo si las sanciones se acumulan.

Fragmento **ilustrativo** del resultado, simplificado (tu ejecución puede variar):

```markdown
## Reglas de negocio

| Regla | Condición | Resultado | Ref |
|---|---|---|---|
| Límite de préstamos | El socio ya tiene 5 ejemplares | No puede llevarse más | `loans.md` |
| Renovación | Nadie ha reservado el título | Se puede renovar una vez | `loans.md` |

## Preguntas abiertas

- **PA-001** — ¿Cuánto tiempo hay para recoger una reserva? Las fuentes mencionan un plazo, pero no lo indican.
```

## Cómo funciona

1. **Extracción:** lee las fuentes por lotes y las convierte en afirmaciones con su
   origen y confianza.
2. **Mapa de procesos:** las agrupa por proceso de negocio; tú apruebas la estructura.
3. **Decisiones:** te pregunta lo que no está claro y cambia el comportamiento.
4. **Borrador:** redacta la guía y las fichas; un comprobador exige citas y marcas.
5. **Cobertura:** evalúa el resultado frente a 13 criterios.
6. **Publicación:** deja el levantamiento y su trazabilidad en `output/`.

## Estructura

```
levantia_agent.md              definición del agente
.agents/skills/
  levantia-extract-claims/     fuentes → afirmaciones
  levantia-build-survey/       afirmaciones → mapa de procesos → levantamiento
  levantia-evaluate-coverage/  levantamiento → veredicto y huecos
  _shared/                     utilidades, criterios, regla de interacción, pruebas
docs/                          documentación (es, en)
examples/                      documentación ficticia para probar
source/                        tu documentación (una carpeta por sistema)
process/                       zona de trabajo (generada)
output/                        resultados (generados)
```

## Documentación

- [Conceptos](docs/es/concepts.md)
- [Flujo de trabajo](docs/es/workflow.md)
- [Criterios mínimos](docs/es/criteria.md)
- [Contrato de salida](docs/es/output-contract.md)
- [Pautas de entrada](docs/es/input-guidelines.md)

## Pruebas

```bash
for d in .agents/skills/*/tests; do (cd "$d" && python3 -m unittest); done
```

## Licencia

[Apache 2.0](LICENSE)
