# Concepts

## Functional survey

A business-level description of how an existing system behaves today: what problem it
solves, who takes part, the end-to-end flow and its decisions, the rules with their
conditions and outcomes, exceptions, business data and states, integrations, scheduled
work, magnitudes, and the gaps that the sources leave open. It does not describe the
implementation, and it does not design the future system.

LevantIA builds it **only from the documentation provided**, whatever its shape.

## Source set

A folder under `source/` holding the documentation of one system: reports,
per-artifact analyses, requirement lists, manuals converted to Markdown or plain text.
No structure, naming or producer is assumed. See [input guidelines](input-guidelines.md).

## Run

One survey of one source set, identified by a run id (`process/<run>/`). A run is
bound to the exact bytes of its source set: if the sources change, start a new run.
Runs are resumable at any point.

## Batch

A bounded slice of the source set (by default about 48 KB of text), cut at headings
when possible. Batches are the reading unit: they keep context bounded, so a corpus of
any size is processed the same way, only with more batches.

## Claim

An atomic statement about the system extracted from a batch. Every claim has:

| Field | Meaning |
|---|---|
| `id` | `C-nnnnnn`, assigned on ingestion. |
| `kind` | actor, process, step, decision, rule, exception, data_entity, state, integration, job, screen, metric, term, constraint, question. |
| `subject` | The business process or capability it belongs to. The process map is built from subjects. |
| `statement` | One fact in business language, in the run language. |
| `confidence` | `declared`, `derived`, `hypothesis` or `confirmed` (below). |
| `basis` | Why a derived claim follows, or why a hypothesis is plausible. |
| `sources` | Exact origin: document path and line range. |
| `relevance` | `business`, or `technical_only` for content without business behaviour. |
| `validity` | current, historic, planned or unknown. |
| `technical_refs` | Program, table or field names, kept apart from the business statement. |
| `decision` | Only in confirmed claims: the decision (`D-nnn`) that produced it. |

The claim catalogue is the **decoupling point**: whatever the input looks like, it
becomes claims with this structure, and everything after extraction works only on
claims.

## Confidence

- **Declared**: the source states it.
- **Derived**: it follows from what the source states. Shown in the survey with the
  mark *(derived)* (*(deducido)* in Spanish).
- **Hypothesis**: plausible but not supported (a meaning guessed from a name, a
  missing actor, a probable volume). It never appears as a fact: the agent asks the
  user about it or keeps it as an open question.
- **Confirmed**: the user settled an uncertainty in a decision. It is never
  extracted; `survey.py decide` creates it from the answer. Shown in the survey with
  the mark *(confirmed)* (*(confirmado)* in Spanish), and its traceability points to the decision.

When a source declares its own uncertainty ("inferred", "assumed", "pending"), the
claim inherits it.

## Process map

The structure of the survey: which business processes exist and which subjects belong
to each. It is the one structural decision the user approves. Subjects that do not
belong to the survey are excluded with a reason; technical-only claims are left out
automatically.

## Decision

`D-nnn`: the record of how an uncertainty was settled (`survey/decisions.json`,
published in `traceability/decisions.json`). It keeps the uncertain claims, the
question, both proposals, the recommended one, the option chosen and the literal
answer. Options 1 to 3 produce a confirmed claim that replaces the uncertain ones;
option 4 keeps them as an open question. The agent may also keep a matter open
without asking (`by: agent`) when it changes nothing in the survey, with the reason.

## Open question

`PA-nnn`: something the sources do not settle, with a working hypothesis and its
impact, addressed to whoever knows the system. Defined in the sheet it affects and
consolidated in `node_md/99-open-questions.md`.

## Coverage

The evaluation of the survey against the [minimum criteria](criteria.md), with
evidence per criterion, the gaps to close and a verdict: FIT, FIT WITH
RESERVATIONS or NOT FIT (in Spanish: APTO, APTO CON RESERVAS or NO APTO).
