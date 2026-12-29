#!/usr/bin/env python3
"""Evaluate a survey draft against the minimum criteria of a functional survey.

Commands:
  criteria          print the criteria the LLM must judge
  metrics           compute mechanical metrics of the current draft
  check-evaluation  validate coverage/evaluation.json written by the LLM
  report            render the coverage report in the run language

The LLM judges meaning; this script checks evidence, consistency with the
mechanical metrics and freshness against the current draft.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared"))
import levantia_common as lc  # noqa: E402
import levantia_i18n as i18n  # noqa: E402
import levantia_survey as ls  # noqa: E402

STATUSES = ("MET", "PARTIAL", "NOT_MET", "NOT_APPLICABLE")


def load_criteria() -> list[dict]:
    return lc.read_json(lc.SHARED_DIR / "criteria.json")["criteria"]


def coverage_dir(repository: Path, run_id: str) -> Path:
    return lc.run_dir(repository, run_id) / "coverage"


def current_draft(repository: Path, state: dict, run_id: str) -> tuple[dict, str]:
    """The approved map and the draft fingerprint, provided the draft passed its check."""
    process_map = ls.load_map(repository, run_id)
    lc.require(state["survey"].get("mapApproval", {}).get("fingerprint") == lc.fingerprint_value(process_map),
               "the current process map is not approved")
    fingerprint = lc.fingerprint_tree(ls.draft_dir(repository, run_id))
    last_check = state["survey"].get("lastCheck", {})
    lc.require(last_check.get("fingerprint") == fingerprint and last_check.get("status") == "OK",
               "run survey.py trace and survey.py check on the current draft first")
    return process_map, fingerprint


def cmd_criteria(args) -> int:
    texts = i18n.texts(lc.load_state(args.repository.resolve(), args.run))
    for criterion in load_criteria():
        kind = (texts.mandatory if criterion["mandatory"] else texts.recommended).lower()
        print(f"{criterion['id']} [{kind}] {criterion[texts.code]}: {criterion['test_' + texts.code]}")
    return 0


def cmd_metrics(args) -> int:
    repository = args.repository.resolve()
    state = lc.load_state(repository, args.run)
    process_map, fingerprint = current_draft(repository, state, args.run)
    claims = lc.load_claims(repository, args.run)
    assignment, _ = ls.validate_map(process_map, claims)
    inventory = lc.load_inventory(repository, args.run)
    draft = ls.draft_dir(repository, args.run)
    documents = {}
    questions: set[str] = set()
    cited: set[str] = set()
    texts = i18n.texts(state)
    for path, info in ls.expected_files(process_map, texts).items():
        text = (draft / path).read_text(encoding="utf-8")
        ids = ls.cited_ids(text)
        cited.update(ids)
        lines = text.splitlines()
        empty_sections = []
        for section in ls.h2_sections(text):
            body = "\n".join(lines[section["start"]:section["end"]]).strip()
            if section["title"] != texts.trace_section and (not body or body == texts.none_found):
                empty_sections.append(section["title"])
        defined = {item["id"] for item in ls.question_definitions(text)}
        questions.update(defined)
        documents[path] = {
            "kind": info["kind"],
            "citations": {level: sum(claims[c]["confidence"] == level for c in ids) for level in lc.CONFIDENCE_LEVELS},
            "openQuestions": len(defined),
            "sectionsWithoutContent": empty_sections,
        }
    decisions = ls.load_decisions(repository, args.run)
    superseded = ls.superseded_claims(decisions, claims)
    open_uncertain = [cid for cid, claim in claims.items() if ls.needs_decision(claim) and cid not in superseded
                      and assignment.get(cid) not in ls.OUT_OF_SURVEY]
    contributing = {source["path"] for claim in claims.values() for source in claim["sources"]}
    batches = state["extraction"]["batches"]
    metrics = {
        "fingerprint": fingerprint,
        "claims": {
            "total": len(claims),
            **{level: sum(c["confidence"] == level for c in claims.values()) for level in lc.CONFIDENCE_LEVELS},
            "technicalOnly": sum(target == ls.TECHNICAL for target in assignment.values()),
            "excluded": sum(target == ls.EXCLUDED for target in assignment.values()),
            "cited": len(cited),
        },
        "actorClaims": sum(c["kind"] == "actor" and assignment.get(cid) not in (ls.EXCLUDED, ls.TECHNICAL)
                           for cid, c in claims.items()),
        "validityKnown": sum(c["validity"] != "unknown" for c in claims.values()),
        "metricClaims": sum(c["kind"] == "metric" and c["confidence"] != "hypothesis" for c in claims.values()),
        "openUncertainties": len(open_uncertain),
        "decisions": {
            "askedUser": sum(d["by"] == "user" for d in decisions),
            "resolvedByUser": sum(d["outcome"] == ls.RESOLVED for d in decisions),
            "keptOpenByUser": sum(d["by"] == "user" and d["outcome"] == ls.OPEN_QUESTION for d in decisions),
            "deferredByAgent": sum(d["by"] == "agent" for d in decisions),
            "supersededClaims": len(superseded),
        },
        "openQuestions": len(questions),
        "processes": len(process_map["processes"]),
        "documents": documents,
        "sources": {
            "documents": len(inventory["documents"]),
            "withoutClaims": sorted(d["path"] for d in inventory["documents"] if d["path"] not in contributing),
            "skipped": inventory["skipped"],
            "emptyBatches": {key: value.get("emptyReason") for key, value in batches.items()
                             if value.get("claims") == 0},
        },
    }
    lc.write_json(coverage_dir(repository, args.run) / "metrics.json", metrics)
    lc.emit({key: value for key, value in metrics.items() if key != "documents"}
            | {"documentsWithEmptySections": {p: d["sectionsWithoutContent"] for p, d in documents.items()
                                              if d["sectionsWithoutContent"]}})
    return 0


def evidence_exists(draft: Path, item: object) -> bool:
    if not (isinstance(item, str) and "#" in item):
        return False
    path, heading = item.split("#", 1)
    file = draft / path
    if not file.is_file() or not file.resolve().is_relative_to(draft.resolve()):
        return False
    titles = {section["title"] for section in lc.outline(file.read_text(encoding="utf-8"))}
    return heading.strip() in titles


def verdict(evaluation: dict, criteria: list[dict]) -> str:
    mandatory = {c["id"] for c in criteria if c["mandatory"]}
    statuses = {item["id"]: item["status"] for item in evaluation["criteria"]}
    if any(statuses[cid] == "NOT_MET" for cid in mandatory):
        return "NOT_FIT"
    if any(status in ("PARTIAL", "NOT_MET") for status in statuses.values()):
        return "FIT_WITH_RESERVATIONS"
    return "FIT"


def validate_evaluation(repository: Path, run_id: str, evaluation: object, metrics: dict) -> list[str]:
    criteria = load_criteria()
    errors = []
    if not isinstance(evaluation, dict) or not isinstance(evaluation.get("criteria"), list):
        return ["evaluation.json must be an object with a 'criteria' list"]
    if not lc.is_text(evaluation.get("summary")):
        errors.append("summary is required (in the run language, two to five sentences)")
    draft = ls.draft_dir(repository, run_id)
    seen = {}
    for index, item in enumerate(evaluation["criteria"]):
        if not isinstance(item, dict):
            errors.append(f"criteria[{index}] must be an object")
            continue
        cid, status = item.get("id"), item.get("status")
        if cid in seen:
            errors.append(f"{cid} is evaluated twice")
        seen[cid] = status
        if status not in STATUSES:
            errors.append(f"{cid}: invalid status {status!r}")
            continue
        if not lc.is_text(item.get("justification")):
            errors.append(f"{cid}: justification is required")
        evidence = item.get("evidence", [])
        if status in ("MET", "PARTIAL"):
            if not (isinstance(evidence, list) and evidence):
                errors.append(f"{cid}: {status} needs evidence as 'file#Heading' entries")
            for entry in evidence if isinstance(evidence, list) else []:
                if not evidence_exists(draft, entry):
                    errors.append(f"{cid}: evidence {entry!r} does not name an existing draft file and heading")
        gaps = item.get("gaps", [])
        if status in ("PARTIAL", "NOT_MET") and not (isinstance(gaps, list) and gaps
                                                     and all(lc.is_text(g) for g in gaps)):
            errors.append(f"{cid}: {status} needs the list of gaps")
    expected = {c["id"] for c in criteria}
    for cid in sorted(expected - set(seen)):
        errors.append(f"{cid} is not evaluated")
    for cid in sorted(set(seen) - expected):
        errors.append(f"unknown criterion {cid}")
    for criterion in criteria:
        if criterion["mandatory"] and seen.get(criterion["id"]) == "NOT_APPLICABLE":
            errors.append(f"{criterion['id']} is mandatory and cannot be NOT_APPLICABLE")
    requests = evaluation.get("requests", [])
    if not (isinstance(requests, list) and all(lc.is_text(item) for item in requests)):
        errors.append("requests must be a list of texts (in the run language): documentation or answers to ask for")
    elif not requests and any(status in ("PARTIAL", "NOT_MET") for status in seen.values()):
        errors.append("requests is required when a criterion is PARTIAL or NOT_MET: say what to ask for")
    if seen.get("C02") == "MET" and metrics["actorClaims"] == 0:
        errors.append("C02 cannot be MET: no actor claim was extracted from the sources")
    if seen.get("C11") == "MET" and metrics["openQuestions"] == 0 and metrics["openUncertainties"] > 0:
        errors.append("C11 cannot be MET: there are open uncertainties but no open questions")
    if seen.get("C12") == "MET" and metrics["metricClaims"] == 0:
        errors.append("C12 cannot be MET without metric claims; use PARTIAL if the absence is declared")
    return errors


def cmd_check_evaluation(args) -> int:
    repository = args.repository.resolve()
    state = lc.load_state(repository, args.run)
    _, fingerprint = current_draft(repository, state, args.run)
    folder = coverage_dir(repository, args.run)
    metrics_path = folder / "metrics.json"
    lc.require(metrics_path.is_file(), "run coverage.py metrics first")
    metrics = lc.read_json(metrics_path)
    lc.require(metrics.get("fingerprint") == fingerprint, "metrics are stale: run coverage.py metrics again")
    evaluation = lc.read_json(folder / "evaluation.json")
    errors = validate_evaluation(repository, args.run, evaluation, metrics)
    if errors:
        lc.emit({"status": "INVALID_EVALUATION", "errors": errors})
        return 1
    result = verdict(evaluation, load_criteria())
    state["coverage"]["evaluation"] = {"fingerprint": fingerprint, "verdict": result,
                                       "sha256": lc.sha256_bytes((folder / "evaluation.json").read_bytes())}
    state["coverage"].pop("report", None)
    lc.save_state(repository, args.run, state)
    lc.emit({"status": "EVALUATION_VALID", "verdict": result, "verdictLabel": i18n.texts(state).verdicts[result],
             "next": "coverage.py report"})
    return 0


def cell(value: str) -> str:
    return " ".join(value.split()).replace("|", "\\|")


def cmd_report(args) -> int:
    repository = args.repository.resolve()
    state = lc.load_state(repository, args.run)
    process_map, fingerprint = current_draft(repository, state, args.run)
    folder = coverage_dir(repository, args.run)
    stored = state["coverage"].get("evaluation", {})
    lc.require(stored.get("fingerprint") == fingerprint, "run coverage.py check-evaluation on the current draft")
    lc.require(stored.get("sha256") == lc.sha256_bytes((folder / "evaluation.json").read_bytes()),
               "evaluation.json changed after its check: run check-evaluation again")
    evaluation = lc.read_json(folder / "evaluation.json")
    metrics = lc.read_json(folder / "metrics.json")
    criteria = {c["id"]: c for c in load_criteria()}
    texts = i18n.texts(state)
    rows = []
    gap_lines = []
    for item in evaluation["criteria"]:
        criterion = criteria[item["id"]]
        kind = texts.mandatory if criterion["mandatory"] else texts.recommended
        rows.append(f"| {item['id']} | {criterion[texts.code]} | {kind} | {texts.statuses[item['status']]} | "
                    f"{cell(item['justification'])} |")
        for gap in item.get("gaps", []):
            gap_lines.append(f"- **{item['id']}** — {gap}")
    claims = metrics["claims"]
    decisions = metrics["decisions"]
    sources = metrics["sources"]
    without = "\n".join(f"- `{path}`" for path in sources["withoutClaims"]) or texts.none_item
    skipped = "\n".join(f"- `{item['path']}`: {item['reason']}" for item in sources["skipped"]) or texts.none_item
    values = (
        metrics["processes"],
        claims["total"],
        f"{claims['declared']} / {claims['derived']} / {claims['hypothesis']} / {claims['confirmed']}",
        f"{decisions['askedUser']} / {decisions['resolvedByUser']} / {decisions['keptOpenByUser']}",
        decisions["deferredByAgent"],
        claims["technicalOnly"],
        claims["excluded"],
        claims["cited"],
        metrics["openQuestions"],
        sources["documents"],
    )
    figures = "\n".join(f"| {label} | {value} |" for label, value in zip(texts.figures, values))
    content = f"""{texts.coverage_title.format(system=process_map['system']['name'])}

{texts.verdict.format(verdict=texts.verdicts[stored['verdict']])}

{evaluation['summary'].strip()}

{texts.criteria_heading}

{texts.criteria_header}
|---|---|---|---|---|
{chr(10).join(rows)}

{texts.gaps_heading}

{chr(10).join(gap_lines) or texts.none_item}

{texts.figures_heading}

{texts.figures_header}
|---|---|
{figures}

{texts.without_claims_heading}

{without}

{texts.skipped_heading}

{skipped}
"""
    lc.write_text(folder / "coverage-report.md", content)
    state["coverage"]["report"] = {"fingerprint": fingerprint}
    lc.save_state(repository, args.run, state)
    lc.emit({"status": "REPORTED", "report": lc.rel(repository, folder / "coverage-report.md"),
             "verdict": texts.verdicts[stored["verdict"]], "next": "survey.py publish"})
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    for name, func in (("criteria", cmd_criteria), ("metrics", cmd_metrics), ("check-evaluation", cmd_check_evaluation),
                       ("report", cmd_report)):
        command = sub.add_parser(name)
        command.add_argument("--run", required=True)
        command.set_defaults(func=func)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    lc.cli(main)
