---
name: levantia-extract-claims
description: Reads any existing documentation of a system (reports, per-artifact analyses, requirement dumps, manuals converted to Markdown or text) in bounded batches and turns it into atomic, traceable claims with kind, provenance and confidence. First step of a functional survey. Does not write the survey.
---

# Extract claims

Turn a source set of any shape and size into a catalogue of **claims**: atomic
statements about the system, each with its kind, its exact origin and how much it can
be trusted. The catalogue is what makes the survey independent of the input format:
whatever the documents look like, they end up as claims with the same structure.

Read `docs/en/concepts.md` for the claim model. Claims are written in the run language, in business language, whatever the language
of the sources. Choose it as `levantia_agent.md` («Language») says; reply to the user
in the language they are writing in.

## Do not assume the shape of the input

- Do not rely on file names, heading names, numbering, section markers, templates or
  the tool that produced the documents. Use them as hints only.
- Documents may be organised per business process, per program, per table, per
  screen or not at all. They may repeat the same content many times, contain
  boilerplate, or mix business and technical detail. Extract the substance once per
  batch; duplicates across batches are merged later.
- Size changes the number of batches, not the procedure.

## Workflow

All commands run from the repository root.

1. **Select the source set.** It is a folder under `source/`. If there are several and
   the user did not name one, ask (selection, not a business decision). Only `.md`,
   `.markdown` and `.txt` are read; other formats are reported as skipped and must be
   converted first.
2. **Initialise the run:**
   `python3 .agents/skills/levantia-extract-claims/scripts/extract.py init --source source/<set> --lang <es|en> [--run <id>]`
   `--lang` is the run language. It is fixed for the run.
   It inventories the documents, fingerprints them and plans batches of bounded size,
   cut at headings when possible. Report documents, skipped files and batch count.
   A changed source set requires a new run id; never reuse a run on different bytes.
3. **For each pending batch**, in order:
   - `extract.py show --run <id> --batch <B>` prints the batch with line numbers. Read
     only that; it is the reading unit.
   - Write the claims as JSON Lines to `process/<id>/drafts/<B>.jsonl` (format below).
   - `extract.py ingest --run <id> --batch <B>` validates, assigns ids and stores them.
     On `INVALID_DRAFT`, fix the reported lines and ingest again.
   - A batch with no functional content (an index, a pure field layout, a changelog)
     is ingested with an empty draft and `--empty-reason "<why>"`.
   - Report progress every few batches; do not ask permission to continue.
4. `extract.py status --run <id>` shows progress and the next action at any time,
   including after a pause or a context reset. Resume from it; do not reread batches
   already ingested.
5. When no batch is pending, continue with `levantia-build-survey`.

## Claim format (one JSON object per line)

The example is from a Spanish run; in an English run, `subject`, `statement` and
`basis` are in English.

```json
{"kind": "rule", "subject": "Asignación de expedientes", "confidence": "declared",
 "statement": "Si la provincia del expediente coincide con la del usuario, se asigna a ese usuario.",
 "sources": [{"path": "source/<set>/<file>.md", "lines": "120-134"}],
 "relevance": "business", "validity": "current", "technical_refs": ["PROGRAM-X"]}
```

- `kind`: actor, process, step, decision, rule, exception, data_entity, state,
  integration, job, screen, metric, term, constraint, question.
- `subject`: the business process or capability the claim belongs to, in a short
  stable phrase. Reuse the same subject text for the same thing across batches: the
  process map is built from subjects. Do not use program or file names as subjects.
- `statement`: one fact in business language, in the run language. Technical identifiers go in
  `technical_refs`, not in the statement, unless the business itself uses them.
- `confidence`:
  - `declared`: the source states it. Needs `sources`.
  - `derived`: follows from what the source states (order of steps, who calls whom,
    which state comes before another). Needs `sources` and `basis`.
  - `hypothesis`: plausible but not supported (a meaning guessed from a name, a
    missing actor, a probable volume). Needs `basis`; `sources` optional.
- `sources`: paths as printed by `show`, lines `N` or `START-END`; at least one range
  must fall inside the batch being read.
- `relevance`: `technical_only` for content with no business behaviour (parameter
  areas, field layouts, infrastructure details, retry plumbing). Kept for
  traceability, left out of the survey.
- `validity`: current, historic, planned or unknown (default).

## Extraction rules

- One fact per claim. Keep conditions and outcomes together in the same rule.
- Inherit the source's own uncertainty: if the document says something is inferred,
  assumed, unclear or pending, the claim is `derived` or `hypothesis`, never
  `declared`. Pending points listed by the source become `question` claims.
- A meaning inferred only from a name or a naming pattern is a `hypothesis`.
- Do not infer create/read/update/delete operations from the presence of fields.
- "The system" is not an actor. When the source only says "the system does X",
  record the behaviour; record a `hypothesis` actor only when there is a basis.
- Magnitudes (volumes, peaks, frequencies, limits) are `metric` claims; never invent
  numbers.
- Do not summarise a whole document in one claim and do not copy text verbatim at
  length; claims are short and atomic.

## Limits

- Sources are read-only. Do not edit scripts, schemas or state files by hand, and do
  not write ad hoc helpers. Only drafts under `process/<id>/drafts/` are yours to write.
- Do not run Git.
