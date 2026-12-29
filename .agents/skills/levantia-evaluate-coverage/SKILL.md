---
name: levantia-evaluate-coverage
description: Evaluates a checked survey draft against the minimum criteria of a functional survey, with mechanical metrics and evidence per criterion, and renders a coverage report in the run language (Spanish or English) with a verdict (fit, fit with reservations, not fit) and the gaps to close.
---

# Evaluate coverage

Judge whether the survey is good enough to be used as functional documentation, and
say exactly what is missing. The criteria are in `../_shared/criteria.json` and
explained in `docs/en/criteria.md`. Reply to the user in the
language they are writing in; everything written to `evaluation.json` is in the run
language (`extract.py status` shows it).

Requires a draft that passed `survey.py check` (`levantia-build-survey`). The script
is `python3 .agents/skills/levantia-evaluate-coverage/scripts/coverage.py`.

## Workflow

1. `coverage.py criteria --run <id>` prints the criteria and what each one requires.
2. `coverage.py metrics --run <id>` computes mechanical metrics: claims by confidence,
   citations, decisions (asked, resolved, kept open, deferred), open uncertainties,
   open questions, sections without content, source documents that
   produced no claims, empty batches. Metrics inform the judgement; they do not
   replace it.
3. Read the draft and write `process/<id>/coverage/evaluation.json` (example from a
   Spanish run; in an English one, texts, file names and headings are English):

   ```json
   {
     "summary": "Dos a cinco frases sobre el estado del levantamiento.",
     "criteria": [
       {"id": "C01", "status": "MET", "justification": "…",
        "evidence": ["guia-funcional.md#Qué problema resuelve"], "gaps": []},
       {"id": "C02", "status": "PARTIAL", "justification": "…",
        "evidence": ["node_md/01-case-assignment.md#Actores"],
        "gaps": ["Las fuentes no identifican quién aprueba la reasignación."]}
     ],
     "requests": ["Procedimiento de reasignación de expedientes y quién la autoriza."]
   }
   ```

   - `requests` (required when any criterion is PARTIAL or NOT_MET): the documentation
     or answers to ask for to close the gaps and open questions, in the run language, concrete
     and addressed to whoever knows the system. They feed the closing report.

   - One entry per criterion. `status`: MET, PARTIAL, NOT_MET or NOT_APPLICABLE
     (only for recommended criteria).
   - `evidence` (required for MET and PARTIAL): `file#Heading` pointing to the draft.
   - `gaps` (required for PARTIAL and NOT_MET): concrete, in the run language, actionable by
     whoever knows the system.
   - Judge content, not presence: a section that exists but only lists fields does not
     meet C06; actors named "el sistema" do not meet C02; sheets named after programs
     do not meet C04.
   - Be strict. The verdict tells the reader whether the survey can be relied on.
4. `coverage.py check-evaluation --run <id>` validates the evaluation against the
   draft and the metrics and computes the verdict:
   - **NOT FIT** (`NO APTO`) if any mandatory criterion is NOT_MET;
   - **FIT WITH RESERVATIONS** (`APTO CON RESERVAS`) if any criterion is PARTIAL or a recommended one is NOT_MET;
   - **FIT** (`APTO`) otherwise.
5. `coverage.py report --run <id>` renders `process/<id>/coverage/coverage-report.md`.
6. Continue with `survey.py publish`. A NOT FIT survey is still published, because it
   is the best possible reading of the sources; the verdict and the gaps tell the
   reader what to obtain next. Explain this to the user.

## Improving instead of publishing

If a gap can be closed from the sources already extracted (a claim that was not used,
a section left empty by mistake), fix the draft, run `survey.py trace` and
`survey.py check`, and evaluate again. Do not upgrade a status without changing the
draft. Gaps that need information the sources do not contain stay as gaps and open
questions.

## Limits

Write only `process/<id>/coverage/evaluation.json`. Metrics, reports and state are
produced by the script. No ad hoc helpers. No Git.
