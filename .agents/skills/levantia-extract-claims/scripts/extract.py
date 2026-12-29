#!/usr/bin/env python3
"""Inventory a source set, plan reading batches and ingest the claims the LLM extracts.

Commands:
  init     inventory source/<set>, plan batches and create process/<run>/
  status   pipeline status and the next action
  show     print a batch with line numbers (the only text the LLM needs to read)
  ingest   validate a drafted batch of claims, assign ids and store them
  digest   claims grouped by subject (input for the process map)
  list     claims filtered by subject, kind, confidence, batch or id

Structure only: the LLM reads the batches and decides what each passage means.
Nothing here assumes document names, headings, numbering or a business domain.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared"))
import levantia_common as lc  # noqa: E402
import levantia_i18n as i18n  # noqa: E402
import levantia_survey as ls  # noqa: E402

DEFAULT_BUDGET = 48_000  # bytes of source text per batch


# --------------------------------------------------------------------------- inventory

def discover(repository: Path, source: str) -> tuple[list[dict], list[dict]]:
    root = lc.local(repository, source)
    parts = Path(lc.rel(repository, root)).parts if root.exists() else ()
    lc.require(len(parts) >= 2 and parts[0] == lc.SOURCE_ROOT,
               f"the source set must be a folder under {lc.SOURCE_ROOT}/: {source}")
    lc.require(root.is_dir(), f"source set not found: {source}")
    documents, skipped = [], []
    for path in sorted(root.rglob("*")):
        relative = lc.rel(repository, path) if not path.is_symlink() else str(path)
        lc.require(not path.is_symlink(), f"symbolic links are not allowed in the source set: {relative}")
        if not path.is_file():
            continue
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            skipped.append({"path": relative, "reason": "hidden file"})
            continue
        if path.suffix.lower() not in lc.TEXT_SUFFIXES:
            skipped.append({"path": relative, "reason": f"unsupported format {path.suffix or '(none)'}; "
                                                       "convert it to Markdown or text first"})
            continue
        data = path.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            skipped.append({"path": relative, "reason": "not UTF-8"})
            continue
        if not text.strip():
            skipped.append({"path": relative, "reason": "empty"})
            continue
        sections = lc.outline(text)
        documents.append({
            "path": relative,
            "sha256": lc.sha256_bytes(data),
            "bytes": len(data),
            "lines": len(text.splitlines()),
            "title": sections[0]["title"] if sections else "",
            "headings": len(sections),
        })
    lc.require(documents, f"the source set has no readable documents ({', '.join(lc.TEXT_SUFFIXES)})")
    return documents, skipped


def segments(text: str) -> list[dict]:
    """Split a document at every heading; each segment knows its byte size and heading level."""
    lines = text.splitlines(keepends=True)
    heads = {item["start"]: item["level"] for item in lc.outline(text)}
    starts = sorted({1, *heads})
    result = []
    for index, start in enumerate(starts):
        end = (starts[index + 1] - 1) if index + 1 < len(starts) else len(lines)
        if end < start:
            continue
        size = sum(len(line.encode("utf-8")) for line in lines[start - 1:end])
        result.append({"start": start, "end": end, "bytes": size, "level": heads.get(start, 7)})
    return result


def line_windows(text: str, start: int, end: int, budget: int) -> list[dict]:
    lines = text.splitlines(keepends=True)
    windows, current_start, size = [], start, 0
    for number in range(start, end + 1):
        line_size = len(lines[number - 1].encode("utf-8"))
        if size and size + line_size > budget:
            windows.append({"start": current_start, "end": number - 1, "bytes": size})
            current_start, size = number, 0
        size += line_size
    windows.append({"start": current_start, "end": end, "bytes": size})
    return windows


def plan_units(path: str, text: str, budget: int) -> list[dict]:
    """Reading units of at most ``budget`` bytes, cut at headings whenever possible."""
    total_lines = len(text.splitlines())
    total_bytes = len(text.encode("utf-8"))
    if total_bytes <= budget:
        return [{"path": path, "start": 1, "end": total_lines, "bytes": total_bytes}]
    units, current = [], None

    def flush():
        nonlocal current
        if current:
            units.append({"path": path, **current})
            current = None

    for segment in segments(text):
        if segment["bytes"] > budget:
            flush()
            units.extend({"path": path, **window}
                         for window in line_windows(text, segment["start"], segment["end"], budget))
            continue
        if current and (current["bytes"] + segment["bytes"] > budget
                        or (current["bytes"] >= budget // 2 and segment["level"] <= 2)):
            flush()
        if current is None:
            current = {"start": segment["start"], "end": segment["end"], "bytes": segment["bytes"]}
        else:
            current["end"] = segment["end"]
            current["bytes"] += segment["bytes"]
    flush()
    return units


def plan_batches(units: list[dict], budget: int) -> list[dict]:
    batches, current = [], []
    size = 0
    for unit in units:
        if current and size + unit["bytes"] > budget:
            batches.append(current)
            current, size = [], 0
        current.append(unit)
        size += unit["bytes"]
    if current:
        batches.append(current)
    return [{"id": f"B{index:04d}", "units": batch, "bytes": sum(u["bytes"] for u in batch)}
            for index, batch in enumerate(batches, 1)]


# --------------------------------------------------------------------------- commands

def cmd_init(args) -> int:
    repository = args.repository.resolve()
    documents, skipped = discover(repository, args.source)
    source_root = lc.rel(repository, lc.local(repository, args.source))
    run_id = lc.validate_run_id(args.run or lc.slugify(Path(source_root).name))
    lc.require(args.budget >= 4_000, "budget must be at least 4000 bytes")
    fingerprint = lc.fingerprint_value([{"path": d["path"], "sha256": d["sha256"]} for d in documents])
    folder = lc.run_dir(repository, run_id)
    if (folder / "state.json").exists():
        state = lc.load_state(repository, run_id)
        lc.require(state["source"]["root"] == source_root,
                   f"run {run_id!r} belongs to {state['source']['root']}; choose another --run")
        language = i18n.language_of(state)
        lc.require(args.lang in (None, language),
                   f"run {run_id!r} is written in {language!r} and keeps it; start a new run for another language")
        lc.require(state["source"]["fingerprint"] == fingerprint,
                   f"SOURCE_CHANGED: the source set changed since run {run_id!r} was initialised; "
                   "start a new run with another --run")
        lc.emit({"status": "ALREADY_INITIALISED", "run": run_id, "language": language, "next": next_action(repository, run_id)})
        return 0
    lc.require(args.lang, "--lang is required: the language the user asked for the survey in (es or en)")
    units = []
    for document in documents:
        text = lc.local(repository, document["path"]).read_text(encoding="utf-8")
        units.extend(plan_units(document["path"], text, args.budget))
    batches = plan_batches(units, args.budget)
    inventory = {"run": run_id, "source": {"root": source_root, "fingerprint": fingerprint},
                 "budget": args.budget, "documents": documents, "skipped": skipped, "batches": batches}
    state = {
        "schema": lc.SCHEMA_VERSION,
        "run": run_id,
        "language": args.lang,
        "source": {"root": source_root, "fingerprint": fingerprint},
        "extraction": {"nextClaim": 1, "retired": [],
                       "batches": {batch["id"]: {"status": "pending"} for batch in batches}},
        "survey": {},
        "coverage": {},
    }
    lc.write_json(folder / "inventory.json", inventory)
    (folder / "drafts").mkdir(parents=True, exist_ok=True)
    (folder / "claims").mkdir(parents=True, exist_ok=True)
    lc.save_state(repository, run_id, state)
    lc.emit({"status": "INITIALISED", "run": run_id, "language": args.lang, "sourceRoot": source_root,
             "documents": len(documents), "skipped": skipped, "batches": len(batches),
             "sourceBytes": sum(d["bytes"] for d in documents),
             "next": next_action(repository, run_id)})
    return 0


def next_action(repository: Path, run_id: str) -> str:
    state = lc.load_state(repository, run_id)
    pending = [key for key, value in state["extraction"]["batches"].items() if value["status"] != "done"]
    if pending:
        return f"extract batch {pending[0]} ({len(pending)} pending): extract.py show --batch {pending[0]}"
    survey, coverage = state.get("survey", {}), state.get("coverage", {})
    if "mapApproval" not in survey:
        return "write survey/process-map.json, run survey.py map-check and present it for approval"
    claims = lc.load_claims(repository, run_id)
    assignment, _ = ls.validate_map(ls.load_map(repository, run_id), claims)
    pending = ls.pending_decisions(claims, assignment, ls.load_decisions(repository, run_id))
    if pending:
        return (f"{len(pending)} uncertain claim(s) without a decision: survey.py decisions, then ask the user "
                "(survey.py decide) or keep the non-material ones open (survey.py defer)")
    if not survey.get("scaffolded"):
        return "survey.py scaffold"
    last_check = survey.get("lastCheck", {})
    if last_check.get("status") != "OK":
        return "write the sheets, then survey.py trace and survey.py check"
    draft = lc.run_dir(repository, run_id) / "survey" / "draft"
    if last_check.get("fingerprint") != lc.fingerprint_tree(draft):
        return "the draft changed after the last check: survey.py trace and survey.py check"
    evaluation = coverage.get("evaluation", {})
    if evaluation.get("fingerprint") != last_check.get("fingerprint"):
        return "coverage.py metrics, write coverage/evaluation.json, coverage.py check-evaluation"
    if coverage.get("report", {}).get("fingerprint") != last_check.get("fingerprint"):
        return "coverage.py report"
    if survey.get("published", {}).get("fingerprint") != last_check.get("fingerprint"):
        return "survey.py publish"
    return "published: nothing pending"


def cmd_status(args) -> int:
    repository = args.repository.resolve()
    state = lc.load_state(repository, args.run)
    batches = state["extraction"]["batches"]
    done = [key for key, value in batches.items() if value["status"] == "done"]
    claims = lc.load_claims(repository, args.run)
    by_confidence = {level: sum(1 for c in claims.values() if c["confidence"] == level)
                     for level in lc.CONFIDENCE_LEVELS}
    lc.emit({
        "run": args.run,
        "language": i18n.language_of(state),
        "sourceRoot": state["source"]["root"],
        "batches": {"total": len(batches), "done": len(done), "pending": len(batches) - len(done)},
        "claims": {"total": len(claims), **by_confidence,
                   "technicalOnly": sum(1 for c in claims.values() if c["relevance"] == "technical_only")},
        "mapApproved": "mapApproval" in state.get("survey", {}),
        "lastCheck": state.get("survey", {}).get("lastCheck", {}).get("status"),
        "coverageVerdict": state.get("coverage", {}).get("evaluation", {}).get("verdict"),
        "next": next_action(repository, args.run),
    })
    return 0


def find_batch(inventory: dict, batch_id: str) -> dict:
    for batch in inventory["batches"]:
        if batch["id"] == batch_id:
            return batch
    raise lc.LevantiaError(f"unknown batch {batch_id!r}")


def cmd_show(args) -> int:
    repository = args.repository.resolve()
    lc.load_state(repository, args.run)
    inventory = lc.load_inventory(repository, args.run)
    batch = find_batch(inventory, args.batch)
    lc.verify_documents(repository, inventory, (unit["path"] for unit in batch["units"]))
    print(f"# Batch {batch['id']} — {len(batch['units'])} unit(s), {batch['bytes']} bytes")
    print(f"# Draft claims to: process/{args.run}/drafts/{batch['id']}.jsonl")
    for unit in batch["units"]:
        lines = lc.local(repository, unit["path"]).read_text(encoding="utf-8").splitlines()
        print(f"\n=== {unit['path']} L{unit['start']}-{unit['end']} (of {len(lines)}) ===")
        for number in range(unit["start"], unit["end"] + 1):
            print(f"{number:>6}| {lines[number - 1]}")
    return 0


def overlaps(source: dict, units: list[dict]) -> bool:
    start, end = (int(value) for value in source["lines"].split("-"))
    return any(unit["path"] == source["path"] and start <= unit["end"] and end >= unit["start"]
               for unit in units)


def cmd_ingest(args) -> int:
    repository = args.repository.resolve()
    state = lc.load_state(repository, args.run)
    inventory = lc.load_inventory(repository, args.run)
    batch = find_batch(inventory, args.batch)
    record = state["extraction"]["batches"][batch["id"]]
    lc.require(record["status"] != "done" or args.replace,
               f"batch {batch['id']} is already ingested; use --replace to redo it")
    folder = lc.run_dir(repository, args.run)
    draft = lc.local(repository, args.draft) if args.draft else folder / "drafts" / f"{batch['id']}.jsonl"
    lc.require(draft.is_relative_to(folder / "drafts"), f"drafts must live under process/{args.run}/drafts/")
    lc.require(draft.is_file(), f"draft not found: {lc.rel(repository, draft)}")
    documents = lc.document_lines(inventory)
    rows, errors = [], []
    for number, raw in enumerate(draft.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            value = json.loads(raw)
            claim = lc.validate_claim(value, documents)
            if claim["sources"]:
                lc.require(any(overlaps(source, batch["units"]) for source in claim["sources"]),
                           "no source falls inside the batch that was read")
            rows.append(claim)
        except json.JSONDecodeError as exc:
            errors.append(f"line {number}: invalid JSON ({exc.msg})")
        except lc.LevantiaError as exc:
            errors.append(f"line {number}: {exc}")
    if errors:
        lc.emit({"status": "INVALID_DRAFT", "batch": batch["id"], "errors": errors[:100],
                 "errorCount": len(errors)})
        return 1
    lc.require(rows or lc.is_text(args.empty_reason),
               "the draft has no claims: pass --empty-reason explaining why the batch has no functional content")
    target = lc.claims_dir(repository, args.run) / f"{batch['id']}.jsonl"
    extraction = state["extraction"]
    if target.exists():
        extraction["retired"].extend(row["id"] for row in lc.read_jsonl(target))
    numbered = []
    for claim in rows:
        numbered.append({"id": f"C-{extraction['nextClaim']:06d}", "batch": batch["id"], **claim})
        extraction["nextClaim"] += 1
    lc.write_jsonl(target, numbered)
    record.update({"status": "done", "claims": len(numbered),
                   "draftSha256": lc.sha256_bytes(draft.read_bytes())})
    if rows:
        record.pop("emptyReason", None)
    else:
        record["emptyReason"] = args.empty_reason.strip()
    invalidated = "mapApproval" in state.get("survey", {})
    if invalidated:
        state["survey"].pop("mapApproval", None)
        state["survey"].pop("lastCheck", None)
        state["coverage"] = {}
    lc.save_state(repository, args.run, state)
    lc.emit({"status": "INGESTED", "batch": batch["id"], "claims": len(numbered),
             "firstId": numbered[0]["id"] if numbered else None,
             "warning": "claims changed after the map approval: re-run map-check and approve again"
             if invalidated else None,
             "next": next_action(repository, args.run)})
    return 0


def cmd_digest(args) -> int:
    repository = args.repository.resolve()
    lc.load_state(repository, args.run)
    groups: dict[str, dict] = {}
    for claim in lc.load_claims(repository, args.run).values():
        if args.relevance and claim["relevance"] != args.relevance:
            continue
        key = lc.subject_key(claim["subject"])
        group = groups.setdefault(key, {"subject": claim["subject"], "count": 0, "kinds": {},
                                        "confidence": {level: 0 for level in lc.CONFIDENCE_LEVELS},
                                        "technicalOnly": 0})
        group["count"] += 1
        group["kinds"][claim["kind"]] = group["kinds"].get(claim["kind"], 0) + 1
        group["confidence"][claim["confidence"]] += 1
        group["technicalOnly"] += claim["relevance"] == "technical_only"
    ordered = sorted(groups.values(), key=lambda item: (-item["count"], item["subject"].casefold()))
    print(f"# {len(ordered)} subject(s); subject | claims | kinds | {'/'.join(lc.CONFIDENCE_LEVELS)} | technical_only")
    for group in ordered:
        kinds = ", ".join(f"{kind}:{count}" for kind, count in sorted(group["kinds"].items()))
        confidence = "/".join(str(group["confidence"][level]) for level in lc.CONFIDENCE_LEVELS)
        print(f"{group['subject']} | {group['count']} | {kinds} | {confidence} | {group['technicalOnly']}")
    return 0


def cmd_list(args) -> int:
    repository = args.repository.resolve()
    lc.load_state(repository, args.run)
    subjects = {lc.subject_key(item) for item in args.subject or []}
    ids = set(args.id or [])
    for claim in lc.load_claims(repository, args.run).values():
        if subjects and lc.subject_key(claim["subject"]) not in subjects:
            continue
        if ids and claim["id"] not in ids:
            continue
        if args.kind and claim["kind"] not in args.kind:
            continue
        if args.confidence and claim["confidence"] not in args.confidence:
            continue
        if args.batch and claim["batch"] not in args.batch:
            continue
        print(json.dumps(claim, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="inventory a source set and plan batches")
    init.add_argument("--source", required=True, help="folder under source/, e.g. source/<set>")
    init.add_argument("--run", help="run id (default: slug of the source folder)")
    init.add_argument("--lang", choices=tuple(i18n.LANGUAGES), help="language of the survey; required for a new run")
    init.add_argument("--budget", type=int, default=DEFAULT_BUDGET, help="bytes of source text per batch")
    init.set_defaults(func=cmd_init)

    for name, func in (("status", cmd_status), ("digest", cmd_digest), ("list", cmd_list)):
        command = sub.add_parser(name)
        command.add_argument("--run", required=True)
        command.set_defaults(func=func)
        if name == "digest":
            command.add_argument("--relevance", choices=lc.RELEVANCE_LEVELS)
        if name == "list":
            command.add_argument("--subject", action="append")
            command.add_argument("--id", action="append")
            command.add_argument("--kind", action="append", choices=lc.CLAIM_KINDS)
            command.add_argument("--confidence", action="append", choices=lc.CONFIDENCE_LEVELS)
            command.add_argument("--batch", action="append")

    show = sub.add_parser("show", help="print a batch with line numbers")
    show.add_argument("--run", required=True)
    show.add_argument("--batch", required=True)
    show.set_defaults(func=cmd_show)

    ingest = sub.add_parser("ingest", help="validate and store a drafted batch of claims")
    ingest.add_argument("--run", required=True)
    ingest.add_argument("--batch", required=True)
    ingest.add_argument("--draft", help="default: process/<run>/drafts/<batch>.jsonl")
    ingest.add_argument("--replace", action="store_true", help="redo an ingested batch (retires its ids)")
    ingest.add_argument("--empty-reason", help="required when the batch has no functional content")
    ingest.set_defaults(func=cmd_ingest)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    lc.cli(main)
