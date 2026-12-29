<p align="center">
  <img src="docs/assets/levantia-banner.jpg" alt="LevantIA: automated, traceable functional surveys" width="100%">
</p>

<div align="center">

# LevantIA

[![License](https://img.shields.io/badge/license-Apache_2.0-blue)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.0.0-brightgreen)](VERSION)
![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-none-success)
![Agent Skills](https://img.shields.io/badge/Agent_Skills-SKILL.md-8A2BE2)
![Markdown](https://img.shields.io/badge/input-Markdown-000000?logo=markdown)

**English** · [Español](README.es.md)

</div>

LevantIA is an AI agent that reads the documentation of an existing system and writes
its **functional survey**: what it does, who takes part, which rules apply and what is
still unknown.

[What you get](#what-you-get) · [How to use it](#how-to-use-it) · [Example](#example) · [How it works](#how-it-works) · [Documentation](#documentation)

## What you get

- A **functional guide** and **one sheet per business process**.
- A **glossary** and a list of **open questions**.
- Every statement with its **source** and **confidence**. Nothing missing from the
  sources is made up.
- A **coverage report** with a verdict: FIT, FIT WITH RESERVATIONS or NOT FIT
  (in Spanish: APTO, APTO CON RESERVAS or NO APTO).

The survey comes out in **English or Spanish**: the language you ask for it in, or the
one you name explicitly. The agent replies in the language you write to it.

## How to use it

**You need:** Python 3.11+ and an AI assistant that can read files and run commands on
your machine (for example, OpenCode or Claude Code).

**1. Get LevantIA**

```bash
git clone https://github.com/Oathforge/LevantIA.git
cd LevantIA
```

**2. Copy your system's documentation** into a folder under `source/`, as Markdown
(`.md`) or plain text (`.txt`). Convert Word or PDF files first.

```bash
mkdir source/my-system
cp /path/to/your/docs/*.md source/my-system/
```

**3. Open your AI assistant** in the `LevantIA` folder.

**4. Ask for the survey:**

> Read `levantia_agent.md` and do the functional survey of `source/my-system`.

**5. Answer its questions.** It first proposes the list of processes for your approval,
then asks about the doubts that matter.

**Result:** it is in `output/<run>/functional_doc/`. Start with `functional-guide.md` (`guia-funcional.md` in Spanish).

If the session is interrupted, type: *"Read `levantia_agent.md` and continue the survey
where you left off."*

> [!IMPORTANT]
> Your assistant sends what it reads to the provider of the model you use. Make sure
> you are allowed to share that documentation. Git ignores `source/*/`, `process/` and
> `output/` by default.

## Example

[`examples/municipal-library/`](examples/municipal-library/) holds **fictional**
documentation, in Spanish, of a municipal library: members, loans and reservations. To
try it:

```bash
cp -r examples/municipal-library source/library
```

> Read `levantia_agent.md` and do the functional survey of `source/library`.

LevantIA will propose processes such as *membership*, *loans and returns* and
*reservations*, and ask about doubts, such as whether penalties add up.

An **illustrative**, simplified excerpt of the result (your run may differ):

```markdown
## Business rules

| Rule | Condition | Outcome | Ref |
|---|---|---|---|
| Loan limit | The member already has 5 copies | No more can be borrowed | `loans.md` |
| Renewal | Nobody has reserved the title | It can be renewed once | `loans.md` |

## Open questions

- **PA-001** — How long is there to collect a reservation? The sources mention a deadline but do not state it.
```

## How it works

1. **Extract:** the sources are read in batches and turned into claims with their
   origin and confidence.
2. **Process map:** claims are grouped by business process; you approve the structure.
3. **Decisions:** it asks about what is unclear and changes the behaviour.
4. **Draft:** the guide and sheets are written; a checker enforces citations and marks.
5. **Coverage:** the result is evaluated against 13 criteria.
6. **Publish:** the survey and its traceability are left in `output/`.

## Repository layout

```
levantia_agent.md              agent definition
.agents/skills/
  levantia-extract-claims/     sources → claims
  levantia-build-survey/       claims → process map → survey
  levantia-evaluate-coverage/  survey → verdict and gaps
  _shared/                     helpers, criteria, human-interaction rule, tests
docs/                          documentation (en, es)
examples/                      fictional documentation to try it
source/                        your documentation (one folder per system)
process/                       working area (generated)
output/                        results (generated)
```

## Documentation

- [Concepts](docs/en/concepts.md)
- [Workflow](docs/en/workflow.md)
- [Minimum criteria](docs/en/criteria.md)
- [Output contract](docs/en/output-contract.md)
- [Input guidelines](docs/en/input-guidelines.md)

## Tests

```bash
for d in .agents/skills/*/tests; do (cd "$d" && python3 -m unittest); done
```

## License

[Apache 2.0](LICENSE)
