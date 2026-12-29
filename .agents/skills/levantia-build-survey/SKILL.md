---
name: levantia-build-survey
description: Builds the functional survey (guide plus one sheet per business process, glossary and open questions) from the extracted claims, with an approved process map, traceability to the sources and explicit confidence marks. Publishes the result once its coverage is evaluated.
---

# Build the survey

Turn the claim catalogue into a functional survey organised by **business process**,
following `docs/en/output-contract.md`. The survey is written in the run language
(`extract.py status` shows it; see `levantia_agent.md`, «Language»). Reply to the user
in the language they are writing in.

The script checks the exact headings and marks of the run language. The examples
below are from a Spanish run; use this table in an English one:

| Spanish (`es`) | English (`en`) |
|---|---|
| `guia-funcional.md` | `functional-guide.md` |
| `## Preguntas abiertas` | `## Open questions` |
| `## Trazabilidad` | `## Traceability` |
| `(deducido)` | `(derived)` |
| `(confirmado)` | `(confirmed)` |
| `No se identifican en las fuentes.` | `None identified in the sources.` |
| `PA-001 … Hipótesis: … Impacto: …` | `PA-001 … Hypothesis: … Impact: …` |

Requires a run whose extraction is finished (`extract.py status`). All commands run
from the repository root; the script is
`python3 .agents/skills/levantia-build-survey/scripts/survey.py`.

## 1. Process map (HITL)

1. Read `extract.py digest --run <id>` (claims grouped by subject) and, where a
   subject is unclear, `extract.py list --run <id> --subject "<subject>"`.
2. Write `process/<id>/survey/process-map.json`:

   ```json
   {
     "system": {"name": "…", "summary": "…"},
     "processes": [
       {"id": "P01", "slug": "case-assignment", "title": "Asignación de expedientes",
        "purpose": "…", "subjects": ["Asignación de expedientes", "Turno rotativo"]}
     ],
     "excluded": [{"subject": "…", "reason": "…"}],
     "claim_overrides": [{"claim": "C-000123", "process": "P02", "reason": "…"}]
   }
   ```

   - Processes are business processes or capabilities, never programs, files or
     tables. Several technical subjects usually collapse into one process; one large
     subject may split.
   - `slug` is English kebab-case (file names are in English); `title` and `purpose`
     are in the run language.
   - Every business subject goes to exactly one process or to `excluded` with a
     reason. `technical_only` claims are left out automatically.
   - Granularity follows the system, not a quota: a small system may have two
     processes, a large one dozens.
3. `survey.py map-check --run <id>` until `VALID`.
4. Present the map to the user following `../_shared/human-interaction.md`: option 1
   (recommended) and option 2 are two distinct maps (for example, coarser versus finer
   processes, or a different cut between processes), each with its rationale and
   consequences; option 3 is the user's own text. If the user chooses 2 or 3, update
   the map and run `map-check` again.
5. Record the literal answer:
   `survey.py approve-map --run <id> --option <1|2|3> --answer "<literal answer>"`.
   Any later change to the map or the claims requires a new approval.

## 2. Decisions on uncertainties (HITL)

Assume what the sources support; ask about what they do not. Follow
`../_shared/human-interaction.md`.

1. `survey.py decisions --run <id>` lists the uncertain claims still without a
   decision (`hypothesis` claims and `question` claims), grouped by process and
   subject.
2. Group them into matters: one question settles every claim it answers. Contradictions
   between declared claims are matters too.
3. For each matter that changes a step, rule, actor, decision, data meaning or
   process: one HITL turn with options 1 and 2 (one RECOMENDADA), 3 (the user's text)
   and 4 (keep as open question). Record the answer:

   ```
   survey.py decide --run <id> --claims C-000045,C-000046 \
     --question "¿…?" --proposal-1 "…" --proposal-2 "…" --recommended 1 \
     --option <1|2|3|4> --answer "<literal answer>" \
     [--statement "<resulting functional statement>"] [--kind rule] [--subject "…"] \
     [--matter contradiction]
   ```

   `--matter contradiction` marks a contradiction between sources (default:
   `uncertainty`); the closing report counts them. Options 1 to 3 need `--statement` (run language, functional) and create a `confirmed`
   claim in the subject's process. Option 4 keeps the claims open.
4. For a matter that changes nothing in the survey (a detail with no effect on steps,
   rules, actors or processes):
   `survey.py defer --run <id> --claims C-… --reason "<why it does not matter>"`.
5. Repeat until `decisions` shows no pending claims. A decision is never asked twice.

## 3. Draft

1. `survey.py scaffold --run <id>` creates `process/<id>/survey/draft/` with the
   guide, one sheet per process (`node_md/NN-<slug>.md`), `node_md/90-glossary.md` and
   `node_md/99-open-questions.md`. Existing files are kept.
2. For each process: `survey.py claims --run <id> --process P01`, then replace every
   `<!-- TODO … -->` of its sheet with content. Then the glossary
   (`--glossary`), the open questions (`--open-questions`) and finally the guide,
   which summarises the whole: purpose, actors, end-to-end flow, magnitudes and
   source limitations.
3. Writing rules:
   - Business language. Program, table or field names only in parentheses when they
     help, and never as headings or process names.
   - Cite claims at the end of the line that uses them: `[C-000012]` or
     `[C-000012, C-000013]`. Merge duplicate claims into one statement and cite all.
   - A line citing a `derived` claim carries the mark `(deducido)`.
   - A line citing a `confirmed` claim carries the mark `(confirmado)`.
   - `hypothesis` claims may only be cited under `## Preguntas abiertas`. Claims
     settled by a decision (options 1 to 3) are not cited: cite the confirmed claim.
     Claims kept open (option 4 or `defer`) must be cited in an open question.
   - Open questions: `- **PA-001** — Pregunta. Hipótesis: … Impacto: … [C-…]`,
     numbered across the whole survey, defined once in the sheet they affect and
     repeated in `99-open-questions.md`; cross-cutting ones live only there. Write a
     question also for gaps the claims reveal (no actor, no volumes, contradictions).
   - A section with nothing in the sources says exactly
     `No se identifican en las fuentes.` Do not fill it with generalities.
   - Every business claim assigned to a process must be cited. When one adds nothing
     (a duplicate already covered), list it in `process/<id>/survey/omissions.json` as
     `[{"claim": "C-…", "reason": "…"}]`.
   - A new uncertainty found while writing goes back to step 2 (`decide` or `defer`).
4. `survey.py trace --run <id>` regenerates every traceability section. Never edit
   those blocks by hand.
5. `survey.py check --run <id>` until `OK`. It also refuses uncertainties without a
   decision. Fix the draft, not the checks. Warnings
   about cross-process citations are acceptable when intended.

## 4. Coverage and publication

1. Run `levantia-evaluate-coverage` on the checked draft.
2. `survey.py publish --run <id>` copies the draft to `output/<id>/functional_doc/`
   and the traceability (claims, process map, decisions, omissions, source inventory,
   coverage report) to `output/<id>/traceability/`, and writes the closing report
   `traceability/closing-report.md` from the stored data. It refuses a draft that
   changed after its check or evaluation.
3. Close with the summary of the closing report, in the user's language (what comes from the
   sources, what was deduced and what the user confirmed; decisions; open questions;
   verdict), the main gaps and the paths to open first (`guia-funcional.md` and
   `closing-report.md`). `output/<id>/functional_doc/` is ready to be used as functional
   documentation by a consumer that follows the output contract.

## Limits

- Write only `process/<id>/survey/` (map, draft, omissions); decisions only through
  `decide` and `defer`. Sources, claims, scripts
  and state files are read-only. No ad hoc helpers. No Git.
- Do not invent facts, actors, numbers or citations to fill a section.
