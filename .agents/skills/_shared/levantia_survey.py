#!/usr/bin/env python3
"""Shared survey model: process map, draft layout, citations, open questions and traceability.

The output layout follows the functional documentation contract described in
docs/en/output-contract.md: a guide plus one sheet per business process. The guide
file name and the headings depend on the language of the run (levantia_i18n); node_md/
is fixed.
"""
from __future__ import annotations

import re
from pathlib import Path

import levantia_common as lc
import levantia_i18n as i18n

SHEETS_DIR = "node_md"
GLOSSARY = f"{SHEETS_DIR}/90-glossary.md"
QUESTIONS = f"{SHEETS_DIR}/99-open-questions.md"

TODO_MARK = "<!-- TODO"
TRACE_START = "<!-- levantia:trace:start -->"
TRACE_END = "<!-- levantia:trace:end -->"

REF_GROUP = re.compile(r"\[(C-\d{6}(?:\s*,\s*C-\d{6})*)\]")
REF_ID = re.compile(r"C-\d{6}")
PA_DEFINITION = re.compile(r"^\s*[-*]\s+\*\*(PA-\d{3,})\*\*")
PA_ID = re.compile(r"\bPA-\d{3,}\b")
PROCESS_ID = re.compile(r"^P\d{2}$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
ABSOLUTE_PATH = re.compile(r"(?<![\w.])/(?:home|Users|mnt|tmp|var|opt|root)/|\b[A-Za-z]:\\")
EXCLUDED = "EXCLUDED"
TECHNICAL = "TECHNICAL"
OUT_OF_SURVEY = (EXCLUDED, TECHNICAL)

DECISION_ID = re.compile(r"^D-\d{3,}$")
DECISION_CLAIMS_FILE = "decisions.jsonl"
RESOLVED = "resolved"            # options 1-3: the answer becomes a confirmed claim
OPEN_QUESTION = "open_question"  # option 4 or deferral: the matter stays as a PA
USER_OPTIONS = ("1", "2", "3", "4")
MATTERS = ("uncertainty", "contradiction")
AGENT_DEFERRAL = "deferred"      # the agent kept a non-material uncertainty as a PA without asking


def survey_dir(repository: Path, run_id: str) -> Path:
    return lc.run_dir(repository, run_id) / "survey"


def draft_dir(repository: Path, run_id: str) -> Path:
    return survey_dir(repository, run_id) / "draft"


def map_path(repository: Path, run_id: str) -> Path:
    return survey_dir(repository, run_id) / "process-map.json"


def decisions_path(repository: Path, run_id: str) -> Path:
    return survey_dir(repository, run_id) / "decisions.json"


# --------------------------------------------------------------------------- decisions

def load_decisions(repository: Path, run_id: str) -> list[dict]:
    path = decisions_path(repository, run_id)
    if not path.is_file():
        return []
    decisions = lc.read_json(path)
    lc.require(isinstance(decisions, list), "decisions.json must be a list")
    return decisions


def needs_decision(claim: dict) -> bool:
    """Uncertainties the sources leave open: hypotheses and questions the source itself states."""
    return claim["confidence"] == "hypothesis" or (claim["kind"] == "question" and claim["confidence"] != "confirmed")


def decided_claims(decisions: list[dict]) -> dict[str, dict]:
    """Claim id -> the decision that settled it."""
    return {cid: decision for decision in decisions for cid in decision["claims"]}


def superseded_claims(decisions: list[dict], claims: dict[str, dict]) -> dict[str, str]:
    """Uncertain claims replaced by a user answer: claim id -> the confirmed claim that replaces it."""
    return {cid: decision["resultClaim"] for decision in decisions if decision["outcome"] == RESOLVED
            for cid in decision["claims"] if cid in claims and needs_decision(claims[cid])}


def pending_decisions(claims: dict[str, dict], assignment: dict[str, str], decisions: list[dict]) -> list[str]:
    decided = decided_claims(decisions)
    return [cid for cid, claim in claims.items()
            if needs_decision(claim) and cid not in decided and assignment.get(cid) not in OUT_OF_SURVEY]


# --------------------------------------------------------------------------- process map

def validate_map(process_map: object, claims: dict[str, dict]) -> tuple[dict[str, str], list[str]]:
    """Return (claim id -> process id | EXCLUDED | TECHNICAL, errors)."""
    errors: list[str] = []
    if not isinstance(process_map, dict):
        return {}, ["process-map.json must be a JSON object"]
    system = process_map.get("system")
    if not (isinstance(system, dict) and lc.is_text(system.get("name")) and lc.is_text(system.get("summary"))):
        errors.append("system.name and system.summary are required")
    processes = process_map.get("processes")
    if not isinstance(processes, list) or not processes:
        return {}, errors + ["processes must be a non-empty list"]
    owner: dict[str, str] = {}
    ids, slugs = set(), set()
    for index, process in enumerate(processes):
        where = f"processes[{index}]"
        if not isinstance(process, dict):
            errors.append(f"{where} must be an object")
            continue
        pid, slug = process.get("id"), process.get("slug")
        if not (isinstance(pid, str) and PROCESS_ID.match(pid)) or pid in ids:
            errors.append(f"{where}.id must be unique and look like P01")
        if not (isinstance(slug, str) and SLUG.match(slug)) or slug in slugs:
            errors.append(f"{where}.slug must be unique English kebab-case")
        ids.add(pid)
        slugs.add(slug)
        for field in ("title", "purpose"):
            if not lc.is_text(process.get(field)):
                errors.append(f"{where}.{field} is required")
        subjects = process.get("subjects")
        if not (isinstance(subjects, list) and subjects and all(lc.is_text(s) for s in subjects)):
            errors.append(f"{where}.subjects must be a non-empty list of claim subjects")
            continue
        for subject in subjects:
            key = lc.subject_key(subject)
            if key in owner:
                errors.append(f"subject {subject!r} is mapped twice ({owner[key]} and {pid})")
            owner[key] = pid
    for index, item in enumerate(process_map.get("excluded", [])):
        if not (isinstance(item, dict) and lc.is_text(item.get("subject")) and lc.is_text(item.get("reason"))):
            errors.append(f"excluded[{index}] needs subject and reason")
            continue
        key = lc.subject_key(item["subject"])
        if key in owner:
            errors.append(f"subject {item['subject']!r} is both mapped ({owner[key]}) and excluded")
        owner[key] = EXCLUDED
    overrides: dict[str, str] = {}
    for index, item in enumerate(process_map.get("claim_overrides", [])):
        target = item.get("process") if isinstance(item, dict) else None
        claim = item.get("claim") if isinstance(item, dict) else None
        if claim not in claims:
            errors.append(f"claim_overrides[{index}]: unknown claim {claim!r}")
        elif target not in ids | {EXCLUDED}:
            errors.append(f"claim_overrides[{index}]: process must be a process id or {EXCLUDED}")
        elif not lc.is_text(item.get("reason")):
            errors.append(f"claim_overrides[{index}]: reason is required")
        else:
            overrides[claim] = target
    assignment: dict[str, str] = {}
    unmapped: dict[str, int] = {}
    for cid, claim in claims.items():
        if cid in overrides:
            assignment[cid] = overrides[cid]
        elif claim["relevance"] == "technical_only":
            assignment[cid] = TECHNICAL
        elif lc.subject_key(claim["subject"]) in owner:
            assignment[cid] = owner[lc.subject_key(claim["subject"])]
        else:
            unmapped[claim["subject"]] = unmapped.get(claim["subject"], 0) + 1
    for subject, count in sorted(unmapped.items()):
        errors.append(f"unmapped subject {subject!r} ({count} claim(s)): add it to a process or to excluded")
    used = set(assignment.values())
    for pid in sorted(ids - used):
        if isinstance(pid, str):
            errors.append(f"process {pid} receives no claim: a process must come from the sources")
    return assignment, errors


def load_map(repository: Path, run_id: str) -> dict:
    path = map_path(repository, run_id)
    lc.require(path.is_file(), f"write process/{run_id}/survey/process-map.json first")
    return lc.read_json(path)


def expected_files(process_map: dict, texts: i18n.Texts) -> dict[str, dict]:
    """Draft-relative path -> {kind, process?} for every file the survey must contain."""
    files = {texts.guide_file: {"kind": "guide"}}
    for index, process in enumerate(process_map["processes"], 1):
        files[f"{SHEETS_DIR}/{index:02d}-{process['slug']}.md"] = {
            "kind": "sheet", "process": process["id"], "number": f"{index:02d}"}
    files[GLOSSARY] = {"kind": "glossary"}
    files[QUESTIONS] = {"kind": "questions"}
    return files


# --------------------------------------------------------------------------- document parsing

def sections_by_kind(texts: i18n.Texts) -> dict[str, tuple[str, ...]]:
    return {"guide": texts.guide_sections, "sheet": texts.sheet_sections,
            "glossary": texts.glossary_sections, "questions": texts.questions_sections}


def h2_sections(text: str) -> list[dict]:
    return [section for section in lc.outline(text) if section["level"] == 2]


def section_at(sections: list[dict], line: int) -> str | None:
    for section in sections:
        if section["start"] <= line <= section["end"]:
            return section["title"]
    return None


def trace_span(lines: list[str]) -> tuple[int, int] | None:
    """1-based inclusive line span of the generated trace block, markers included."""
    start = next((n for n, line in enumerate(lines, 1) if line.strip() == TRACE_START), None)
    if start is None:
        return None
    end = next((n for n, line in enumerate(lines[start:], start + 1) if line.strip() == TRACE_END), None)
    return (start, end) if end else None


def citations(text: str) -> list[dict]:
    """Every claim reference outside the trace block: line, section, ids and the line text."""
    lines = text.splitlines()
    span = trace_span(lines)
    sections = h2_sections(text)
    found = []
    for number, line in enumerate(lines, 1):
        if span and span[0] <= number <= span[1]:
            continue
        ids = [cid for group in REF_GROUP.findall(line) for cid in REF_ID.findall(group)]
        if ids:
            found.append({"line": number, "section": section_at(sections, number), "ids": ids, "text": line})
    return found


def question_definitions(text: str) -> list[dict]:
    lines = text.splitlines()
    sections = h2_sections(text)
    return [{"id": match.group(1), "line": number, "section": section_at(sections, number)}
            for number, line in enumerate(lines, 1) if (match := PA_DEFINITION.match(line))]


def source_display(path: str, source_root: str) -> str:
    prefix = source_root.rstrip("/") + "/"
    return path[len(prefix):] if path.startswith(prefix) else path


def line_label(lines: str) -> str:
    start, _, end = lines.partition("-")
    return start if not end or end == start else lines


def render_trace(ids: list[str], claims: dict[str, dict], source_root: str, texts: i18n.Texts) -> str:
    rows = [TRACE_START]
    if not ids:
        rows.append(texts.no_references)
    else:
        rows += [texts.relative_paths.format(source=Path(source_root).name), "",
                 texts.trace_header, "|---|---|---|"]
        for cid in ids:
            claim = claims[cid]
            if claim["confidence"] == "confirmed":
                origin = texts.decision_origin.format(decision=claim["decision"])
            else:
                origin = "; ".join(f"`{source_display(s['path'], source_root)}` L{line_label(s['lines'])}"
                                   for s in claim["sources"]) or texts.no_source
            rows.append(f"| {cid} | {texts.confidence[claim['confidence']]} | {origin} |")
    rows.append(TRACE_END)
    return "\n".join(rows)


def apply_trace(text: str, block: str, texts: i18n.Texts) -> str:
    lines = text.splitlines()
    span = trace_span(lines)
    if span:
        new_lines = lines[:span[0] - 1] + block.splitlines() + lines[span[1]:]
    else:
        heading = next((n for n, line in enumerate(lines, 1)
                        if lc.HEADING.match(line) and lc.HEADING.match(line).group(2).strip() == texts.trace_section
                        and len(lc.HEADING.match(line).group(1)) == 2), None)
        lc.require(heading is not None, f"missing '## {texts.trace_section}' heading")
        new_lines = lines[:heading] + [""] + block.splitlines() + lines[heading:]
    return "\n".join(new_lines).rstrip("\n") + "\n"


def cited_ids(text: str) -> list[str]:
    ids = {cid for item in citations(text) for cid in item["ids"]}
    return sorted(ids)
