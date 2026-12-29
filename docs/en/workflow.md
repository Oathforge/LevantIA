# Workflow

```
source/<set>/ ──▶ 1. extract ──▶ claims ──▶ 2. process map (approved by the user)
                                                   │
output/<run>/ ◀── 5. publish ◀── 4. coverage ◀── 3. draft, trace, check
```

All commands run from the repository root. The agent drives them; this page explains
what each step does.

## 1. Extract claims (`levantia-extract-claims`)

| Command | Effect |
|---|---|
| `extract.py init --source source/<set> --lang <es\|en> [--run <id>]` | Inventories the documents, fingerprints them, plans batches. |
| `extract.py show --run <id> --batch B0001` | Prints a batch with line numbers. |
| `extract.py ingest --run <id> --batch B0001` | Validates the drafted claims, assigns ids, stores them. |
| `extract.py status --run <id>` | Progress and next action. |
| `extract.py digest --run <id>` | Claims grouped by subject. |
| `extract.py list --run <id> [filters]` | Claims by subject, kind, confidence, batch or id. |

Ingestion rejects claims whose locators fall outside the document or outside the
batch that was read, missing bases for inferences, and unknown kinds. Files that are
not Markdown or text are reported as skipped.

## 2. Process map (`levantia-build-survey`)

The agent groups subjects into business processes, validates the map
(`survey.py map-check`), presents two alternatives to the user and records the literal
answer (`survey.py approve-map`). Any later change to the claims or the map needs a new
approval.

## 2b. Decisions on uncertainties (`levantia-build-survey`)

`survey.py decisions` lists the uncertain claims (hypotheses and questions the sources
state) by process and subject. The agent groups them into matters and asks one
question per matter (`survey.py decide`). A matter that changes nothing in the survey
is kept open without asking (`survey.py defer`, with the reason).

## 3. Draft, trace and check (`levantia-build-survey`)

`survey.py scaffold` creates the guide, one sheet per process, the glossary and the
open questions. The agent writes each sheet from `survey.py claims --process <id>`.
`survey.py trace` generates the traceability sections. `survey.py check` verifies:

- required sections, no leftover placeholders, no broken links, no local paths;
- every citation exists; derived claims carry *(derived)* and confirmed claims
  *(confirmed)* (*(deducido)* and *(confirmado)* in Spanish); hypotheses appear only under open questions; claims settled by a
  decision are not cited;
- no uncertainty is left without a decision, and those kept open are cited in an
  open question;
- every business claim is cited or explicitly omitted with a reason;
- every open question defined in a sheet is consolidated; traceability is current.

## 4. Coverage (`levantia-evaluate-coverage`)

`coverage.py metrics` computes mechanical metrics. The agent judges each criterion
with evidence and gaps (`coverage/evaluation.json`). `coverage.py check-evaluation`
validates it and computes the verdict; `coverage.py report` writes the report in the run language.

## 5. Publish

`survey.py publish` copies the evaluated draft to `output/<run>/functional_doc/` and the
traceability to `output/<run>/traceability/`, and writes the closing report
(`closing-report.md`: what comes from the sources, what was deduced, what the user
confirmed, decisions, open questions and what to ask for). It refuses a draft that changed after its
check or evaluation.

## Human decisions

The agent assumes what the sources support and asks about what they do not: the
source set, the process map and every unclear assumption, uncertainty or
contradiction that changes the behaviour described. Each decision offers two
solutions proposed by the LLM (one recommended), the user's own text and, for
uncertainties, keeping it as an open question. Questions come after the map, one per
matter, so a large corpus does not turn into hundreds of interruptions. See
`.agents/skills/_shared/human-interaction.md`.

## Resuming

State lives in `process/<run>/state.json`. `extract.py status --run <id>` tells the
next action after a pause, a context reset or a new session.

## Layout

```
process/<run>/            private working area
  inventory.json          documents, fingerprints, batches
  state.json              progress, approvals, checks
  drafts/B0001.jsonl      claims drafted by the LLM
  claims/B0001.jsonl      validated claims with ids
  survey/process-map.json approved structure
  survey/draft/           survey being written
  survey/omissions.json   claims deliberately not cited, with reasons
  coverage/               metrics, evaluation, report
output/<run>/             published result
  functional_doc/         guide and sheets (see output contract)
  traceability/           claims, map, omissions, sources, coverage report
```
