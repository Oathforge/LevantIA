# Minimum criteria of a functional survey

A survey is judged by content, not by the presence of headings. The criteria are
defined in `.agents/skills/_shared/criteria.json`; the verdict comes from them.

| Id | Criterion | Type | What it requires |
|---|---|---|---|
| C01 | System purpose and context | Mandatory | What problem the system solves, for whom, in which business context. |
| C02 | Actors and responsibilities | Mandatory | People, roles, units and external systems, with who requests, decides, executes and certifies. "The system" is not an actor. |
| C03 | End-to-end flow with decision points | Mandatory | Ordered steps and explicit decisions, in the guide and in each sheet. |
| C04 | Organised by business process | Mandatory | Sheets are business processes or capabilities, not programs, files or tables. |
| C05 | Rules with condition and outcome | Mandatory | Rules state condition and outcome; errors, edge cases and recovery are described. |
| C06 | Business data and states | Mandatory | Business objects, meaning, states, transitions and authoritative system; not field layouts. |
| C07 | Integrations | Mandatory | What is exchanged, with whom, in which direction, and the source of truth. |
| C08 | Scheduled work and operation | Recommended | Batch or scheduled work, triggers, frequency and recovery, or their absence. |
| C09 | Validity | Recommended | Current, historic and planned behaviour distinguished where it matters. |
| C10 | Provenance and confidence | Mandatory | Every statement traces to its source; derived marked; hypotheses never as facts. |
| C11 | Declared gaps | Mandatory | Contradictions and missing information as open questions with hypothesis and impact. |
| C12 | Magnitudes | Recommended | Volumes, peaks, concurrency and calendars, or a statement that sources lack them. |
| C13 | Glossary | Recommended | Business terms and codes the business uses, defined in business language. |

## Verdict

- **NOT FIT** (`NO APTO` in Spanish): at least one mandatory criterion is not met.
- **FIT WITH RESERVATIONS** (`APTO CON RESERVAS`): a criterion is partial, or a
  recommended one is not met.
- **FIT** (`APTO`): every mandatory criterion is met and no criterion is partial.

Mandatory criteria cannot be marked as not applicable.

## Mechanical guards

The evaluation is the LLM's judgement, but the script refuses some inconsistencies:

- C02 cannot be met if no actor claim was extracted.
- C10 depends on the survey check, which must pass before any evaluation.
- C11 cannot be met if uncertainties remain open but there are no open questions.
- C12 cannot be met without supported metric claims.
- Every met or partial criterion must point to an existing section of the draft.

## What the verdict means

The verdict describes the survey, and through it the sources. Poor sources produce a
short survey with many open questions and an honest NOT FIT; that is the expected
result, not a failure of the run. The gaps list says what to obtain next.
