#!/usr/bin/env python3
"""Build the functional survey from the extracted claims.

Commands:
  map-check    validate survey/process-map.json against the claims
  approve-map  record the user's literal approval of the current process map
  decisions    list the uncertainties still waiting for a decision, and the decisions taken
  decide       record the user's answer to one uncertainty (options 1-4)
  defer        keep a non-material uncertainty as an open question without asking
  scaffold     create the draft guide, one sheet per process, glossary and open questions
  claims       print the claims a sheet must cover (process, glossary or open questions)
  trace        regenerate the traceability section of every draft document
  check        validate the draft (structure, citations, confidence marks, coverage)
  publish      copy the evaluated draft and its traceability to output/<run>/ and write the closing report

Structure only: the LLM writes the prose and decides meaning.
"""
from __future__ import annotations

import argparse
import datetime
import json
import shutil
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared"))
import levantia_common as lc  # noqa: E402
import levantia_i18n as i18n  # noqa: E402
import levantia_survey as ls  # noqa: E402
import levantia_report as lr  # noqa: E402

RESOURCES = Path(__file__).resolve().parents[1] / "resources"
COMPACT_FIELDS = ("id", "kind", "subject", "confidence", "statement", "basis", "validity", "technical_refs",
                  "decision")


def context(args):
    repository = args.repository.resolve()
    state = lc.load_state(repository, args.run)
    claims = lc.load_claims(repository, args.run)
    return repository, state, claims


def require_extraction_done(state: dict) -> None:
    pending = [key for key, value in state["extraction"]["batches"].items() if value["status"] != "done"]
    lc.require(not pending, f"extraction is not finished: {len(pending)} batch(es) pending, first {pending[:1]}")


def valid_map(repository: Path, run_id: str, claims: dict) -> tuple[dict, dict[str, str]]:
    process_map = ls.load_map(repository, run_id)
    assignment, errors = ls.validate_map(process_map, claims)
    lc.require(not errors, "process map is invalid: " + "; ".join(errors[:20]))
    return process_map, assignment


# --------------------------------------------------------------------------- map

def cmd_map_check(args) -> int:
    repository, state, claims = context(args)
    require_extraction_done(state)
    process_map = ls.load_map(repository, args.run)
    assignment, errors = ls.validate_map(process_map, claims)
    summary = []
    for process in process_map.get("processes", []) if isinstance(process_map, dict) else []:
        if not isinstance(process, dict):
            continue
        own = [claims[cid] for cid, target in assignment.items() if target == process.get("id")]
        summary.append({"id": process.get("id"), "title": process.get("title"), "claims": len(own),
                        **{level: sum(c["confidence"] == level for c in own) for level in lc.CONFIDENCE_LEVELS}})
    approved = state["survey"].get("mapApproval", {}).get("fingerprint") == lc.fingerprint_value(process_map)
    lc.emit({"status": "INVALID" if errors else "VALID", "errors": errors[:100], "processes": summary,
             "excludedClaims": sum(target == ls.EXCLUDED for target in assignment.values()),
             "technicalClaims": sum(target == ls.TECHNICAL for target in assignment.values()),
             "approved": approved})
    return 1 if errors else 0


def cmd_approve_map(args) -> int:
    repository, state, claims = context(args)
    require_extraction_done(state)
    process_map, _ = valid_map(repository, args.run, claims)
    lc.require(lc.is_text(args.answer), "record the user's literal answer with --answer")
    if args.option == "3":
        lc.require(len(args.answer.strip()) > 1, "option 3 needs the user's own text, not only the number")
    state["survey"]["mapApproval"] = {"fingerprint": lc.fingerprint_value(process_map),
                                      "option": args.option, "answer": args.answer}
    state["survey"].pop("lastCheck", None)
    state["coverage"] = {}
    lc.save_state(repository, args.run, state)
    lc.emit({"status": "MAP_APPROVED", "processes": len(process_map["processes"]), "next": "survey.py scaffold"})
    return 0


def approved_map(repository: Path, state: dict, run_id: str, claims: dict) -> tuple[dict, dict[str, str]]:
    process_map, assignment = valid_map(repository, run_id, claims)
    approval = state["survey"].get("mapApproval", {})
    lc.require(approval.get("fingerprint") == lc.fingerprint_value(process_map),
               "the current process map is not approved: present it to the user and run approve-map")
    return process_map, assignment


# --------------------------------------------------------------------------- decisions

def compact(claim: dict) -> dict:
    return {field: claim[field] for field in COMPACT_FIELDS if claim.get(field) not in ("", [], None)}


def cmd_decisions(args) -> int:
    repository, state, claims = context(args)
    _, assignment = approved_map(repository, state, args.run, claims)
    decisions = ls.load_decisions(repository, args.run)
    groups: dict[str, dict[str, list]] = {}
    for cid in ls.pending_decisions(claims, assignment, decisions):
        claim = claims[cid]
        groups.setdefault(assignment[cid], {}).setdefault(claim["subject"], []).append(compact(claim))
    pending = [{"process": process, "subject": subject, "claims": rows}
               for process, subjects in sorted(groups.items()) for subject, rows in subjects.items()]
    lc.emit({"pending": pending, "pendingClaims": sum(len(item["claims"]) for item in pending),
             "decided": [{key: decision.get(key) for key in ("id", "by", "question", "claims", "option",
                                                               "outcome", "resultClaim")}
                         for decision in decisions]})
    return 0


def parse_claim_ids(raw: str, claims: dict, assignment: dict, decisions: list[dict]) -> list[str]:
    ids = [item.strip() for item in raw.split(",") if item.strip()]
    lc.require(ids, "--claims needs at least one claim id")
    decided = ls.decided_claims(decisions)
    for cid in ids:
        lc.require(cid in claims, f"unknown or retired claim {cid}")
        lc.require(claims[cid]["confidence"] != "confirmed", f"{cid} is already a user decision")
        lc.require(assignment.get(cid) not in ls.OUT_OF_SURVEY,
                   f"{cid} is outside the survey ({assignment.get(cid)}): it needs no decision")
        lc.require(cid not in decided, f"{cid} was already settled by {decided.get(cid, {}).get('id')}")
    lc.require(len(set(ids)) == len(ids), "--claims repeats an id")
    return ids


def next_decision_id(decisions: list[dict]) -> str:
    return f"D-{len(decisions) + 1:03d}"


def store_decision(repository: Path, run_id: str, state: dict, decisions: list[dict], decision: dict) -> None:
    decisions.append(decision)
    lc.write_json(ls.decisions_path(repository, run_id), decisions)
    state["survey"].pop("lastCheck", None)
    state["coverage"] = {}
    lc.save_state(repository, run_id, state)


def cmd_decide(args) -> int:
    repository, state, claims = context(args)
    process_map, assignment = approved_map(repository, state, args.run, claims)
    decisions = ls.load_decisions(repository, args.run)
    ids = parse_claim_ids(args.claims, claims, assignment, decisions)
    for field in ("question", "proposal_1", "proposal_2", "answer"):
        lc.require(lc.is_text(getattr(args, field)), f"--{field.replace('_', '-')} is required")
    if args.option == "3":
        lc.require(len(args.answer.strip()) > 1, "option 3 needs the user's own text, not only the number")
    decision = {"id": next_decision_id(decisions), "by": "user", "question": args.question.strip(),
                "claims": ids, "proposals": {"1": args.proposal_1.strip(), "2": args.proposal_2.strip()},
                "recommended": args.recommended, "option": args.option, "answer": args.answer,
                "outcome": ls.OPEN_QUESTION if args.option == "4" else ls.RESOLVED, "resultClaim": None,
                "matter": args.matter}
    if args.option == "4":
        lc.require(not args.statement, "option 4 keeps the matter open: do not pass --statement")
    else:
        lc.require(lc.is_text(args.statement),
                   f"--statement is required: the functional statement that results from the answer ({i18n.texts(state).name})")
        first = claims[ids[0]]
        kind = args.kind or first["kind"]
        lc.require(kind in lc.CLAIM_KINDS and kind != "question",
                   "--kind is required when the settled claim is a question (and cannot be 'question')")
        cid = f"C-{state['extraction']['nextClaim']:06d}"
        result = {"id": cid, "batch": "decisions", "kind": kind,
                  "subject": " ".join((args.subject or first["subject"]).split()),
                  "statement": args.statement.strip(), "confidence": "confirmed",
                  "basis": i18n.texts(state).decision_basis.format(decision=decision["id"], answer=args.answer.strip()), "sources": [],
                  "relevance": "business", "validity": "current", "technical_refs": [],
                  "decision": decision["id"]}
        candidate, _ = ls.validate_map(process_map, {**claims, cid: result})
        lc.require(candidate.get(cid) not in (None, *ls.OUT_OF_SURVEY),
                   f"subject {result['subject']!r} does not belong to a process of the approved map")
        path = lc.claims_dir(repository, args.run) / ls.DECISION_CLAIMS_FILE
        rows = lc.read_jsonl(path) if path.is_file() else []
        lc.write_jsonl(path, rows + [result])
        state["extraction"]["nextClaim"] += 1
        decision["resultClaim"] = cid
    store_decision(repository, args.run, state, decisions, decision)
    lc.emit({"status": "DECIDED", "decision": decision["id"], "outcome": decision["outcome"],
             "resultClaim": decision["resultClaim"],
             "next": f"cite the result claim with {i18n.texts(state).confirmed_mark}" if decision["resultClaim"]
             else "keep the claims as an open question (PA) in the survey"})
    return 0


def cmd_defer(args) -> int:
    repository, state, claims = context(args)
    _, assignment = approved_map(repository, state, args.run, claims)
    decisions = ls.load_decisions(repository, args.run)
    ids = parse_claim_ids(args.claims, claims, assignment, decisions)
    lc.require(lc.is_text(args.reason), "--reason is required: why the matter does not change the survey")
    decision = {"id": next_decision_id(decisions), "by": "agent", "claims": ids, "option": ls.AGENT_DEFERRAL,
                "reason": args.reason.strip(), "outcome": ls.OPEN_QUESTION, "resultClaim": None,
                "matter": args.matter}
    store_decision(repository, args.run, state, decisions, decision)
    lc.emit({"status": "DEFERRED", "decision": decision["id"], "claims": ids})
    return 0


# --------------------------------------------------------------------------- scaffold

def render(language: str, template: str, **values) -> str:
    return Template((RESOURCES / language / template).read_text(encoding="utf-8")).substitute(**values)


def cmd_scaffold(args) -> int:
    repository, state, claims = context(args)
    process_map, _ = approved_map(repository, state, args.run, claims)
    inventory = lc.load_inventory(repository, args.run)
    draft = ls.draft_dir(repository, args.run)
    texts = i18n.texts(state)
    files = ls.expected_files(process_map, texts)
    system = process_map["system"]["name"]
    rows = [texts.process_table_header, "|---|---|---|"]
    for path, info in files.items():
        if info["kind"] == "sheet":
            process = next(p for p in process_map["processes"] if p["id"] == info["process"])
            rows.append(f"| {info['number']} {process['title']} | [{Path(path).name}]({path}) | {process['purpose']} |")
    created, kept = [], []
    for path, info in files.items():
        target = draft / path
        if target.exists():
            kept.append(path)
            continue
        if info["kind"] == "guide":
            content = render(texts.code, "guide-template.md", system_name=system, date=datetime.date.today().isoformat(),
                             source_name=Path(state["source"]["root"]).name,
                             document_count=len(inventory["documents"]), run_id=args.run,
                             process_table="\n".join(rows))
        elif info["kind"] == "sheet":
            process = next(p for p in process_map["processes"] if p["id"] == info["process"])
            content = render(texts.code, "sheet-template.md", number=info["number"], title=process["title"],
                             purpose=process["purpose"])
        elif info["kind"] == "glossary":
            content = render(texts.code, "glossary-template.md", system_name=system)
        else:
            content = render(texts.code, "open-questions-template.md", system_name=system)
        lc.write_text(target, content)
        created.append(path)
    orphans = sorted(path.relative_to(draft).as_posix() for path in draft.rglob("*.md")
                     if path.relative_to(draft).as_posix() not in files)
    state["survey"]["scaffolded"] = True
    lc.save_state(repository, args.run, state)
    lc.emit({"status": "SCAFFOLDED", "draft": lc.rel(repository, draft), "created": created, "kept": kept,
             "orphans": orphans, "next": "write each sheet with survey.py claims --process <id>"})
    return 0


# --------------------------------------------------------------------------- claims for a sheet

def cmd_claims(args) -> int:
    repository, state, claims = context(args)
    _, assignment = approved_map(repository, state, args.run, claims)
    if args.process:
        selected = [cid for cid, target in assignment.items() if target == args.process]
        lc.require(selected, f"no claims assigned to {args.process}")
    elif args.glossary:
        selected = [cid for cid, claim in claims.items()
                    if claim["kind"] == "term" and assignment.get(cid) not in (ls.EXCLUDED, ls.TECHNICAL)]
    elif args.open_questions:
        superseded = ls.superseded_claims(ls.load_decisions(repository, args.run), claims)
        selected = [cid for cid, claim in claims.items()
                    if ls.needs_decision(claim) and cid not in superseded
                    and assignment.get(cid) not in ls.OUT_OF_SURVEY]
    else:
        selected = [cid for cid, target in assignment.items() if target in (ls.EXCLUDED, ls.TECHNICAL)]
    for cid in selected:
        row = compact(claims[cid])
        row["process"] = assignment.get(cid)
        print(json.dumps(row, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- trace

def draft_documents(repository: Path, run_id: str, process_map: dict, texts: i18n.Texts) -> dict[str, tuple[Path, dict]]:
    draft = ls.draft_dir(repository, run_id)
    return {path: (draft / path, info) for path, info in ls.expected_files(process_map, texts).items()}


def cmd_trace(args) -> int:
    repository, state, claims = context(args)
    process_map, _ = approved_map(repository, state, args.run, claims)
    texts = i18n.texts(state)
    updated, unknown = [], []
    for path, (file, _) in draft_documents(repository, args.run, process_map, texts).items():
        lc.require(file.is_file(), f"missing draft document {path}: run scaffold")
        text = file.read_text(encoding="utf-8")
        ids = ls.cited_ids(text)
        missing = [cid for cid in ids if cid not in claims]
        if missing:
            unknown.append(f"{path}: {', '.join(missing)}")
            continue
        new_text = ls.apply_trace(text, ls.render_trace(ids, claims, state["source"]["root"], texts), texts)
        if new_text != text:
            lc.write_text(file, new_text)
            updated.append(path)
    lc.require(not unknown, "unknown or retired claim ids: " + "; ".join(unknown))
    lc.emit({"status": "TRACED", "updated": updated, "next": "survey.py check"})
    return 0


# --------------------------------------------------------------------------- check

def check_draft(repository: Path, state: dict, run_id: str, claims: dict) -> dict:
    process_map, assignment = approved_map(repository, state, run_id, claims)
    draft = ls.draft_dir(repository, run_id)
    texts = i18n.texts(state)
    documents = draft_documents(repository, run_id, process_map, texts)
    errors, warnings = [], []
    decisions = ls.load_decisions(repository, run_id)
    superseded = ls.superseded_claims(decisions, claims)
    decided = ls.decided_claims(decisions)
    for decision in decisions:
        retired = [cid for cid in decision["claims"] if cid not in claims]
        if retired:
            warnings.append(f"{decision['id']} refers to retired claims {', '.join(retired)}")
    cited_in_questions: set[str] = set()
    cited: set[str] = set()
    defined_questions: dict[str, str] = {}
    consolidated: set[str] = set()
    expected = set(documents)
    for extra in sorted(p.relative_to(draft).as_posix() for p in draft.rglob("*") if p.is_file()):
        if extra not in expected:
            errors.append(f"{extra}: not part of the approved map (remove it or update the map)")
    for path, (file, info) in documents.items():
        if not file.is_file():
            errors.append(f"{path}: missing (run scaffold)")
            continue
        text = file.read_text(encoding="utf-8")
        lines = text.splitlines()
        headings = [section["title"] for section in ls.h2_sections(text)]
        for title in ls.sections_by_kind(texts)[info["kind"]]:
            count = headings.count(title)
            if count != 1:
                errors.append(f"{path}: section '## {title}' must appear exactly once (found {count})")
        if ls.TODO_MARK in text:
            errors.append(f"{path}: unfinished TODO placeholders remain")
        if ls.ABSOLUTE_PATH.search(text):
            errors.append(f"{path}: contains an absolute local path")
        if ls.trace_span(lines) is None:
            errors.append(f"{path}: trace block markers are missing")
        for target in ls.LINK.findall(text):
            if "://" in target or target.startswith(("#", "mailto:")):
                continue
            resolved = (file.parent / target.split("#", 1)[0]).resolve()
            if not resolved.is_relative_to(draft.resolve()) or not resolved.is_file():
                errors.append(f"{path}: broken or external relative link {target!r}")
        if info["kind"] == "guide":
            for sheet, sheet_info in ls.expected_files(process_map, texts).items():
                if sheet_info["kind"] == "sheet" and f"]({sheet}" not in text:
                    errors.append(f"{path}: the guide must link {sheet}")
        for item in ls.citations(text):
            for cid in item["ids"]:
                claim = claims.get(cid)
                where = f"{path}:{item['line']}"
                if claim is None:
                    errors.append(f"{where}: unknown or retired claim {cid}")
                    continue
                cited.add(cid)
                in_questions = item["section"] == texts.open_questions_section or info["kind"] == "questions"
                if in_questions:
                    cited_in_questions.add(cid)
                if cid in superseded:
                    errors.append(f"{where}: {cid} was settled by {decided[cid]['id']}: cite {superseded[cid]} instead")
                if claim["confidence"] == "confirmed" and texts.confirmed_mark not in item["text"]:
                    errors.append(f"{where}: confirmed claim {cid} needs the mark {texts.confirmed_mark} on the same line")
                if claim["confidence"] == "hypothesis" and not in_questions:
                    errors.append(f"{where}: hypothesis {cid} may only be cited under '## {texts.open_questions_section}'")
                if claim["confidence"] == "derived" and texts.derived_mark not in item["text"]:
                    errors.append(f"{where}: derived claim {cid} needs the mark {texts.derived_mark} on the same line")
                if assignment.get(cid) in (ls.EXCLUDED, ls.TECHNICAL):
                    warnings.append(f"{where}: cites {cid}, which the map excludes ({assignment[cid]})")
                elif info["kind"] == "sheet" and assignment.get(cid) != info["process"]:
                    warnings.append(f"{where}: cites {cid} from {assignment.get(cid)} (cross-process reference)")
        for question in ls.question_definitions(text):
            if info["kind"] == "questions":
                consolidated.add(question["id"])
                continue
            if question["section"] != texts.open_questions_section:
                errors.append(f"{path}:{question['line']}: {question['id']} must be defined under "
                              f"'## {texts.open_questions_section}'")
            if question["id"] in defined_questions:
                errors.append(f"{path}:{question['line']}: {question['id']} is already defined in "
                              f"{defined_questions[question['id']]}")
            defined_questions[question["id"]] = path
    for qid, path in sorted(defined_questions.items()):
        if qid not in consolidated:
            errors.append(f"{ls.QUESTIONS}: must repeat {qid} (defined in {path})")
    omissions_path = ls.survey_dir(repository, run_id) / "omissions.json"
    omissions: dict[str, str] = {}
    if omissions_path.is_file():
        raw = lc.read_json(omissions_path)
        lc.require(isinstance(raw, list), "omissions.json must be a list of {claim, reason}")
        for item in raw:
            if not (isinstance(item, dict) and item.get("claim") in claims and lc.is_text(item.get("reason"))):
                errors.append(f"omissions.json: invalid entry {item!r}")
            else:
                omissions[item["claim"]] = item["reason"]
    pending = ls.pending_decisions(claims, assignment, decisions)
    for cid in pending[:50]:
        errors.append(f"{cid} ({assignment[cid]}) is an unresolved uncertainty: ask the user "
                      f"(survey.py decide) or keep it as an open question (survey.py defer)")
    if len(pending) > 50:
        errors.append(f"... and {len(pending) - 50} more unresolved uncertainties")
    for decision in decisions:
        if decision["outcome"] != ls.OPEN_QUESTION:
            continue
        live = [cid for cid in decision["claims"] if cid in claims]
        uncertain = [cid for cid in live if ls.needs_decision(claims[cid])]
        if uncertain:
            for cid in uncertain:
                if cid not in cited_in_questions:
                    errors.append(f"{cid} is kept open by {decision['id']}: cite it in an open question (PA)")
        elif live and not set(live) & cited_in_questions:
            errors.append(f"{decision['id']} keeps the matter open: cite one of its claims in an open question (PA)")
    uncited = [cid for cid, target in assignment.items()
               if target not in ls.OUT_OF_SURVEY and cid not in cited and cid not in omissions
               and cid not in superseded]
    for cid in uncited[:50]:
        errors.append(f"{cid} ({assignment[cid]}) is neither cited nor listed in omissions.json")
    if len(uncited) > 50:
        errors.append(f"... and {len(uncited) - 50} more uncited claims")
    for path, (file, _) in documents.items():
        if file.is_file():
            text = file.read_text(encoding="utf-8")
            ids = [cid for cid in ls.cited_ids(text) if cid in claims]
            expected_block = ls.render_trace(ids, claims, state["source"]["root"], texts)
            lines = text.splitlines()
            span = ls.trace_span(lines)
            if span and "\n".join(lines[span[0] - 1:span[1]]) != expected_block:
                errors.append(f"{path}: traceability is out of date (run survey.py trace)")
    business = [cid for cid, target in assignment.items() if target not in (ls.EXCLUDED, ls.TECHNICAL)]
    return {
        "status": "ERRORS" if errors else "OK",
        "errors": errors[:200],
        "errorCount": len(errors),
        "warnings": warnings[:100],
        "warningCount": len(warnings),
        "stats": {"businessClaims": len(business), "cited": len(cited & set(business)),
                  "omitted": len(omissions), "openQuestions": len(set(defined_questions) | consolidated),
                  "decisions": len(decisions), "pendingDecisions": len(pending)},
    }


def cmd_check(args) -> int:
    repository, state, claims = context(args)
    result = check_draft(repository, state, args.run, claims)
    state["survey"]["lastCheck"] = {"status": result["status"],
                                    "fingerprint": lc.fingerprint_tree(ls.draft_dir(repository, args.run))}
    lc.save_state(repository, args.run, state)
    lc.emit(result)
    return 0 if result["status"] == "OK" else 1


# --------------------------------------------------------------------------- publish

def cmd_publish(args) -> int:
    repository, state, claims = context(args)
    process_map, assignment = approved_map(repository, state, args.run, claims)
    draft = ls.draft_dir(repository, args.run)
    fingerprint = lc.fingerprint_tree(draft)
    last_check = state["survey"].get("lastCheck", {})
    lc.require(last_check.get("status") == "OK" and last_check.get("fingerprint") == fingerprint,
               "the current draft has not passed survey.py check")
    coverage = state.get("coverage", {})
    lc.require(coverage.get("evaluation", {}).get("fingerprint") == fingerprint,
               "the current draft has no coverage evaluation: run the coverage skill")
    report = lc.run_dir(repository, args.run) / "coverage" / "coverage-report.md"
    lc.require(coverage.get("report", {}).get("fingerprint") == fingerprint and report.is_file(),
               "the coverage report is missing or stale: run coverage.py report")
    target = lc.output_dir(repository, args.run)
    if target.exists():
        shutil.rmtree(target)
    functional = target / "functional_doc"
    for path in ls.expected_files(process_map, i18n.texts(state)):
        destination = functional / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(draft / path, destination)
    trace = target / "traceability"
    trace.mkdir(parents=True, exist_ok=True)
    lc.write_jsonl(trace / "claims.jsonl", claims.values())
    shutil.copyfile(ls.map_path(repository, args.run), trace / "process-map.json")
    shutil.copyfile(report, trace / "coverage-report.md")
    for name in ("omissions.json", "decisions.json"):
        extra = ls.survey_dir(repository, args.run) / name
        if extra.is_file():
            shutil.copyfile(extra, trace / name)
    inventory = lc.load_inventory(repository, args.run)
    lc.write_json(trace / "sources.json", {"root": inventory["source"]["root"],
                                           "fingerprint": inventory["source"]["fingerprint"],
                                           "documents": inventory["documents"],
                                           "skipped": inventory["skipped"]})
    coverage_folder = lc.run_dir(repository, args.run) / "coverage"
    closing = lr.render(repository=repository, run_id=args.run, state=state, inventory=inventory, claims=claims,
                        process_map=process_map, assignment=assignment,
                        decisions=ls.load_decisions(repository, args.run),
                        metrics=lc.read_json(coverage_folder / "metrics.json"),
                        evaluation=lc.read_json(coverage_folder / "evaluation.json"),
                        verdict=coverage["evaluation"]["verdict"])
    lc.write_text(trace / lr.FILE_NAME, closing)
    state["survey"]["published"] = {"fingerprint": fingerprint, "path": lc.rel(repository, target)}
    lc.save_state(repository, args.run, state)
    lc.emit({"status": "PUBLISHED", "functionalDoc": lc.rel(repository, functional),
             "traceability": lc.rel(repository, trace),
             "closingReport": lc.rel(repository, trace / lr.FILE_NAME),
             "verdict": coverage["evaluation"].get("verdict")})
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    for name, func in (("map-check", cmd_map_check), ("decisions", cmd_decisions), ("scaffold", cmd_scaffold),
                       ("trace", cmd_trace), ("check", cmd_check), ("publish", cmd_publish)):
        command = sub.add_parser(name)
        command.add_argument("--run", required=True)
        command.set_defaults(func=func)
    approve = sub.add_parser("approve-map")
    approve.add_argument("--run", required=True)
    approve.add_argument("--option", required=True, choices=("1", "2", "3"),
                         help="1 or 2: an LLM alternative; 3: the user's own text")
    approve.add_argument("--answer", required=True, help="the user's literal answer")
    approve.set_defaults(func=cmd_approve_map)
    decide = sub.add_parser("decide", help="record the user's answer to one uncertainty")
    decide.add_argument("--run", required=True)
    decide.add_argument("--claims", required=True, help="comma-separated ids of the claims the question settles")
    decide.add_argument("--question", required=True, help="the question asked, as presented")
    decide.add_argument("--proposal-1", required=True, help="option 1 as presented")
    decide.add_argument("--proposal-2", required=True, help="option 2 as presented")
    decide.add_argument("--recommended", required=True, choices=("1", "2"))
    decide.add_argument("--option", required=True, choices=ls.USER_OPTIONS,
                        help="1 or 2: an LLM proposal; 3: the user's own text; 4: keep as open question")
    decide.add_argument("--answer", required=True, help="the user's literal answer")
    decide.add_argument("--statement", help="options 1-3: the resulting functional statement, in the run language")
    decide.add_argument("--kind", choices=lc.CLAIM_KINDS, help="kind of the resulting claim (default: first claim)")
    decide.add_argument("--subject", help="subject of the resulting claim (default: first claim)")
    decide.add_argument("--matter", choices=ls.MATTERS, default=ls.MATTERS[0],
                        help="uncertainty (default) or contradiction between sources")
    decide.set_defaults(func=cmd_decide)
    defer = sub.add_parser("defer", help="keep a non-material uncertainty as an open question")
    defer.add_argument("--run", required=True)
    defer.add_argument("--claims", required=True)
    defer.add_argument("--reason", required=True)
    defer.add_argument("--matter", choices=ls.MATTERS, default=ls.MATTERS[0])
    defer.set_defaults(func=cmd_defer)
    claims = sub.add_parser("claims")
    claims.add_argument("--run", required=True)
    group = claims.add_mutually_exclusive_group(required=True)
    group.add_argument("--process", help="process id, e.g. P01")
    group.add_argument("--glossary", action="store_true")
    group.add_argument("--open-questions", action="store_true")
    group.add_argument("--excluded", action="store_true")
    claims.set_defaults(func=cmd_claims)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    lc.cli(main)
