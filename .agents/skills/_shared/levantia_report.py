#!/usr/bin/env python3
"""Closing report of a published survey: what comes from the sources, what was inferred,
what the user decided, what remains open and what to ask for next.

Rendered only from stored data (claims, map, decisions, draft, metrics, evaluation), so
it cannot state anything the run did not record. The report is written in the run language.
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path

import levantia_common as lc
import levantia_i18n as i18n
import levantia_survey as ls

FILE_NAME = "closing-report.md"
COVERAGE_REPORT = "coverage-report.md"
FACT_LEVELS = ("declared", "derived", "confirmed")


def cell(value: object) -> str:
    return " ".join(str(value).split()).replace("|", "\\|")


def short(value: str, limit: int = 220) -> str:
    text = " ".join(value.split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def percent(part: int, total: int, texts: i18n.Texts) -> str:
    return texts.percent.format(value=round(100 * part / total)) if total else "—"


def fact_counts(ids: set[str], claims: dict[str, dict]) -> dict[str, int]:
    return {level: sum(claims[cid]["confidence"] == level for cid in ids) for level in FACT_LEVELS}


def open_question_lines(documents: dict[str, tuple[str, dict]], titles: dict[str, str],
                        texts: i18n.Texts) -> dict[str, list[str]]:
    """Process title (or the cross-cutting group) -> PA lines, each defined once."""
    seen: set[str] = set()
    grouped: dict[str, list[str]] = {}
    ordered = sorted(documents.items(), key=lambda item: item[1][1]["kind"] == "questions")
    for _, (text, info) in ordered:
        lines = text.splitlines()
        for question in ls.question_definitions(text):
            if question["id"] in seen:
                continue
            seen.add(question["id"])
            group = titles.get(info.get("process"), texts.cross_cutting)
            line = re.sub(r"^\s*[-*]\s+", "", lines[question["line"] - 1]).strip()
            grouped.setdefault(group, []).append(line)
    return grouped


def render(*, repository: Path, run_id: str, state: dict, inventory: dict, claims: dict[str, dict],
           process_map: dict, assignment: dict[str, str], decisions: list[dict], metrics: dict,
           evaluation: dict, verdict: str) -> str:
    draft = ls.draft_dir(repository, run_id)
    texts = i18n.texts(state)
    files = ls.expected_files(process_map, texts)
    documents = {path: ((draft / path).read_text(encoding="utf-8"), info) for path, info in files.items()}
    titles = {process["id"]: process["title"] for process in process_map["processes"]}
    cited_all: set[str] = set()
    rows = []
    for path, (text, info) in documents.items():
        ids = set(ls.cited_ids(text)) & set(claims)
        cited_all |= ids
        if info["kind"] == "sheet":
            counts = fact_counts(ids, claims)
            questions = len(ls.question_definitions(text))
            rows.append(f"| {info['number']} {cell(titles[info['process']])} | {counts['declared']} | "
                        f"{counts['derived']} | {counts['confirmed']} | {questions} |")
    totals = fact_counts(cited_all, claims)
    facts = sum(totals.values())
    open_questions = open_question_lines(documents, titles, texts)
    question_total = sum(len(items) for items in open_questions.values())

    user = [d for d in decisions if d["by"] == "user"]
    followed = sum(d["option"] == d.get("recommended") for d in user)
    deferred = [d for d in decisions if d["by"] == "agent"]
    contradictions = sum(d.get("matter") == "contradiction" for d in decisions)

    derived_by_process: dict[str, list[str]] = {}
    for cid in sorted(cited_all):
        claim = claims[cid]
        if claim["confidence"] != "derived":
            continue
        group = titles.get(assignment.get(cid), texts.outside_processes)
        derived_by_process.setdefault(group, []).append(
            texts.derived_item.format(claim=cid, statement=short(claim["statement"], 400),
                                      basis=short(claim["basis"], 400)))

    sources = metrics["sources"]
    claim_metrics = metrics["claims"]
    business = [c for cid, c in claims.items() if assignment.get(cid) not in ls.OUT_OF_SURVEY]
    validity = {level: sum(c["validity"] == level for c in business) for level in texts.validity}
    criteria = {c["id"]: c for c in lc.read_json(lc.SHARED_DIR / "criteria.json")["criteria"]}
    weak = [item for item in evaluation["criteria"] if item["status"] in ("PARTIAL", "NOT_MET")]
    batches = state["extraction"]["batches"]

    out: list[str] = []
    add = out.append
    add(texts.closing_title.format(system=process_map["system"]["name"]))
    add("")
    add(texts.closing_verdict.format(verdict=texts.verdicts[verdict]))
    add(texts.closing_run.format(run=run_id, date=datetime.date.today().isoformat()))
    add(texts.closing_sources.format(source=Path(inventory["source"]["root"]).name,
                                     documents=len(inventory["documents"]), batches=len(batches)))
    add("")
    add(texts.summary_heading)
    add("")
    add(texts.summary_facts.format(facts=facts, **{level: percent(totals[level], facts, texts)
                                                    for level in FACT_LEVELS}))
    add(texts.summary_decisions.format(asked=len(user), followed=followed, deferred=len(deferred)))
    add(texts.summary_questions.format(questions=question_total))
    add(texts.summary_processes.format(processes=len(process_map["processes"]), weak=len(weak)))
    add("")
    add(texts.origin_heading)
    add("")
    add(texts.origin_intro)
    add("")
    add(texts.origin_header)
    add("|---|---|---|---|---|")
    out.extend(rows)
    add(f"| {texts.origin_total} | {totals['declared']} | {totals['derived']} | "
        f"{totals['confirmed']} | {question_total} |")
    add("")
    add(texts.derived_heading)
    add("")
    if derived_by_process:
        add(texts.derived_intro)
        add("")
        add(texts.derived_header)
        add("|---|---|")
        out.extend(f"| {cell(group)} | {len(items)} |" for group, items in derived_by_process.items())
    else:
        add(texts.derived_none)
    add("")
    add(texts.decisions_heading)
    add("")
    if user:
        add(texts.decisions_header)
        add("|---|---|---|---|---|")
        for d in user:
            chosen = f"3: «{short(d['answer'], 160)}»" if d["option"] == "3" else d["option"]
            outcome = (texts.confirmed_outcome.format(claim=d["resultClaim"]) if d["resultClaim"]
                       else texts.open_outcome)
            flag = "" if d["option"] == d.get("recommended") else " ⚠"
            add(f"| {d['id']} | {cell(short(d['question'], 200))} | {d['recommended']} | {cell(chosen)}{flag} | "
                f"{outcome} |")
        add("")
        add(texts.not_recommended_legend)
    else:
        add(texts.decisions_none)
    add("")
    if deferred:
        add(texts.deferred_intro)
        add("")
        add(texts.deferred_header)
        add("|---|---|---|")
        out.extend(f"| {d['id']} | {', '.join(d['claims'])} | {cell(short(d['reason'], 240))} |" for d in deferred)
        add("")
    add(texts.pending_heading)
    add("")
    if open_questions:
        for group, items in open_questions.items():
            add(f"### {group}")
            add("")
            out.extend(f"- {item}" for item in items)
            add("")
    else:
        add(texts.none)
        add("")
    add(texts.quality_heading)
    add("")
    total_claims = claim_metrics["total"]
    add(texts.quality_claims.format(total=total_claims, technical=claim_metrics["technicalOnly"],
                                    share=percent(claim_metrics["technicalOnly"], total_claims, texts),
                                    excluded=claim_metrics["excluded"]))
    add(texts.quality_contradictions.format(count=contradictions))
    add(texts.quality_validity.format(items=", ".join(f"{texts.validity[level]}: {count}"
                                                      for level, count in validity.items())))
    add(texts.quality_without_claims.format(count=len(sources["withoutClaims"])))
    out.extend(f"  - `{path}`" for path in sources["withoutClaims"])
    add(texts.quality_skipped.format(count=len(sources["skipped"])))
    out.extend(f"  - `{item['path']}`: {item['reason']}" for item in sources["skipped"])
    add("")
    add(texts.coverage_heading)
    add("")
    add(texts.coverage_detail.format(verdict=texts.verdicts[verdict], report=COVERAGE_REPORT))
    add("")
    if weak:
        for item in weak:
            add(f"- **{item['id']} {criteria[item['id']][texts.code]}** ({texts.statuses[item['status']]}): "
                + "; ".join(item.get("gaps", [])))
    else:
        add(texts.all_criteria_met)
    add("")
    add(texts.requests_heading)
    add("")
    requests = evaluation.get("requests", [])
    out.extend(f"- {item}" for item in requests) if requests else add(texts.no_requests)
    add("")
    add(texts.appendix_heading)
    add("")
    if derived_by_process:
        for group, items in derived_by_process.items():
            add(f"### {group}")
            add("")
            out.extend(items)
            add("")
    else:
        add(texts.none)
        add("")
    return "\n".join(out).rstrip() + "\n"
