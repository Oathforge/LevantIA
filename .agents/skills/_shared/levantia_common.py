#!/usr/bin/env python3
"""Shared helpers for LevantIA skills: paths, run state, JSON I/O, outlines and claims.

Helpers validate structure, identity and traceability. They never decide what a
passage means: that judgement belongs to the LLM.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Iterable

SOURCE_ROOT = "source"
PROCESS_ROOT = "process"
OUTPUT_ROOT = "output"
TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
SCHEMA_VERSION = 1

RUN_ID = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
CLAIM_ID = re.compile(r"^C-\d{6}$")
LINES = re.compile(r"^(\d+)(?:-(\d+))?$")

CLAIM_KINDS = (
    "actor",          # person, role, unit or external system that acts
    "process",        # business process or capability
    "step",           # step of a process
    "decision",       # decision point and its branches
    "rule",           # condition -> outcome
    "exception",      # error, edge case or recovery
    "data_entity",    # business object and its meaning
    "state",          # state or lifecycle transition
    "integration",    # exchange with another system
    "job",            # scheduled or batch work
    "screen",         # user-facing screen, query or report
    "metric",         # volume, frequency, peak, limit
    "term",           # glossary term
    "constraint",     # legal, operational or organisational constraint
    "question",       # uncertainty already stated by the source
)
# "confirmed" is never extracted: only survey.py decide creates it from a user answer.
EXTRACTED_CONFIDENCE = ("declared", "derived", "hypothesis")
CONFIDENCE_LEVELS = EXTRACTED_CONFIDENCE + ("confirmed",)
RELEVANCE_LEVELS = ("business", "technical_only")
VALIDITY_LEVELS = ("current", "historic", "planned", "unknown")
CLAIM_FIELDS = {"kind", "subject", "statement", "confidence", "basis", "sources",
                "relevance", "technical_refs", "validity"}

SHARED_DIR = Path(__file__).resolve().parent
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


class LevantiaError(ValueError):
    """A contract violation reported to the agent; the run state is left unchanged."""


def require(condition: object, message: str) -> None:
    if not condition:
        raise LevantiaError(message)


def is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


# --------------------------------------------------------------------------- paths

def local(repository: Path, relative: str | Path) -> Path:
    """Resolve a repository-relative path, refusing absolute paths and escapes."""
    raw = str(relative).replace("\\", "/")
    require(raw and not raw.startswith("/") and not re.match(r"^[A-Za-z]:", raw),
            f"path must be repository-relative: {relative}")
    root = repository.resolve()
    target = (root / raw).resolve()
    require(target == root or target.is_relative_to(root), f"path escapes the repository: {relative}")
    return target


def rel(repository: Path, path: Path) -> str:
    return path.resolve().relative_to(repository.resolve()).as_posix()


def validate_run_id(run_id: str) -> str:
    require(isinstance(run_id, str) and RUN_ID.match(run_id),
            f"invalid run id {run_id!r}: use lowercase letters, digits and hyphens")
    return run_id


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:64].strip("-") or "run"


def run_dir(repository: Path, run_id: str) -> Path:
    return local(repository, f"{PROCESS_ROOT}/{validate_run_id(run_id)}")


def output_dir(repository: Path, run_id: str) -> Path:
    return local(repository, f"{OUTPUT_ROOT}/{validate_run_id(run_id)}")


# --------------------------------------------------------------------------- hashing and I/O

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def fingerprint_value(value: object) -> str:
    return sha256_bytes(canonical_json(value))


def fingerprint_tree(root: Path) -> str:
    """Hash a folder by relative paths and exact bytes."""
    entries = []
    if root.exists():
        for path in sorted(item for item in root.rglob("*") if item.is_file()):
            entries.append({"path": path.relative_to(root).as_posix(),
                            "sha256": sha256_bytes(path.read_bytes())})
    return fingerprint_value(entries)


def _atomic_write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(data)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def write_text(path: Path, content: str) -> None:
    _atomic_write(path, content)


def read_json(path: Path) -> Any:
    require(path.is_file(), f"missing file: {path.name}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise LevantiaError(f"{path.name}: invalid JSON ({exc.msg}, line {exc.lineno})") from exc


def write_json(path: Path, value: Any) -> None:
    _atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise LevantiaError(f"{path.name}:{number}: invalid JSON ({exc.msg})") from exc
        require(isinstance(value, dict), f"{path.name}:{number}: each line must be a JSON object")
        rows.append(value)
    return rows


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    _atomic_write(path, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


# --------------------------------------------------------------------------- run state

def state_path(repository: Path, run_id: str) -> Path:
    return run_dir(repository, run_id) / "state.json"


def load_state(repository: Path, run_id: str) -> dict:
    path = state_path(repository, run_id)
    require(path.is_file(), f"run {run_id!r} is not initialised: run extract.py init first")
    state = read_json(path)
    require(state.get("schema") == SCHEMA_VERSION, f"run {run_id!r} uses an unsupported state schema")
    return state


def save_state(repository: Path, run_id: str, state: dict) -> None:
    write_json(state_path(repository, run_id), state)


def load_inventory(repository: Path, run_id: str) -> dict:
    return read_json(run_dir(repository, run_id) / "inventory.json")


def document_lines(inventory: dict) -> dict[str, int]:
    return {doc["path"]: doc["lines"] for doc in inventory["documents"]}


def verify_documents(repository: Path, inventory: dict, paths: Iterable[str]) -> None:
    """Refuse to work on a document whose bytes changed since the inventory."""
    known = {doc["path"]: doc for doc in inventory["documents"]}
    for path in sorted(set(paths)):
        require(path in known, f"document not in the inventory: {path}")
        current = local(repository, path)
        require(current.is_file(), f"SOURCE_CHANGED: {path} no longer exists; start a new run")
        require(sha256_bytes(current.read_bytes()) == known[path]["sha256"],
                f"SOURCE_CHANGED: {path} changed since the inventory; start a new run")


# --------------------------------------------------------------------------- outline

def outline(text: str) -> list[dict]:
    """Headings with level, title and 1-based inclusive line range of their subtree."""
    lines = text.splitlines()
    found, fence = [], None
    for number, line in enumerate(lines, 1):
        marker = FENCE.match(line)
        if marker:
            token = marker.group(1)[0]
            fence = None if fence == token else (fence or token)
            continue
        match = None if fence else HEADING.match(line)
        if match:
            found.append({"level": len(match.group(1)), "title": match.group(2).strip(), "start": number})
    total = len(lines)
    for index, section in enumerate(found):
        section["end"] = next((item["start"] - 1 for item in found[index + 1:]
                               if item["level"] <= section["level"]), total)
    return found


# --------------------------------------------------------------------------- claims

def parse_lines(value: object, line_count: int) -> tuple[int, int]:
    match = LINES.match(str(value).strip()) if isinstance(value, (str, int)) else None
    require(match is not None, f"invalid line locator {value!r}: use 'N' or 'START-END'")
    start = int(match.group(1))
    end = int(match.group(2) or start)
    require(1 <= start <= end <= line_count,
            f"line locator {value!r} is outside the document (1-{line_count})")
    return start, end


def validate_claim(raw: object, documents: dict[str, int]) -> dict:
    """Normalise one claim drafted by the LLM. ``documents`` maps path -> line count."""
    require(isinstance(raw, dict), "claim must be a JSON object")
    unknown = sorted(set(raw) - CLAIM_FIELDS - {"id", "batch"})
    require(not unknown, f"unknown claim fields: {', '.join(unknown)}")
    kind = raw.get("kind")
    require(kind in CLAIM_KINDS, f"invalid kind {kind!r}; expected one of {', '.join(CLAIM_KINDS)}")
    subject = raw.get("subject")
    require(is_text(subject) and len(subject) <= 120, "subject must be a short non-empty text (<=120)")
    statement = raw.get("statement")
    require(is_text(statement) and len(statement) <= 1500, "statement must be a non-empty text (<=1500)")
    confidence = raw.get("confidence")
    require(confidence != "confirmed", "confirmed claims are created only by survey.py decide")
    require(confidence in EXTRACTED_CONFIDENCE, f"invalid confidence {confidence!r}")
    basis = raw.get("basis", "")
    if confidence != "declared":
        require(is_text(basis), f"{confidence} claims need a basis explaining the inference")
    relevance = raw.get("relevance", "business")
    require(relevance in RELEVANCE_LEVELS, f"invalid relevance {relevance!r}")
    validity = raw.get("validity", "unknown")
    require(validity in VALIDITY_LEVELS, f"invalid validity {validity!r}")
    refs = raw.get("technical_refs", [])
    require(isinstance(refs, list) and all(is_text(item) for item in refs),
            "technical_refs must be a list of texts")
    sources = raw.get("sources", [])
    require(isinstance(sources, list), "sources must be a list")
    if confidence != "hypothesis":
        require(sources, f"{confidence} claims need at least one source")
    normalised_sources = []
    for source in sources:
        require(isinstance(source, dict) and set(source) == {"path", "lines"},
                "each source must be {\"path\": ..., \"lines\": ...}")
        path = source["path"]
        require(path in documents, f"source path not in the inventory: {path!r}")
        start, end = parse_lines(source["lines"], documents[path])
        normalised_sources.append({"path": path, "lines": f"{start}-{end}"})
    return {
        "kind": kind,
        "subject": " ".join(subject.split()),
        "statement": statement.strip(),
        "confidence": confidence,
        "basis": basis.strip() if isinstance(basis, str) else "",
        "sources": normalised_sources,
        "relevance": relevance,
        "validity": validity,
        "technical_refs": [item.strip() for item in refs],
    }


def claims_dir(repository: Path, run_id: str) -> Path:
    return run_dir(repository, run_id) / "claims"


def load_claims(repository: Path, run_id: str) -> dict[str, dict]:
    """All accepted claims, keyed by id, in id order."""
    folder = claims_dir(repository, run_id)
    claims: dict[str, dict] = {}
    if folder.is_dir():
        for path in sorted(folder.glob("*.jsonl")):
            for row in read_jsonl(path):
                require(CLAIM_ID.match(str(row.get("id"))), f"{path.name}: claim without a valid id")
                require(row["id"] not in claims, f"duplicate claim id {row['id']}")
                claims[row["id"]] = row
    return dict(sorted(claims.items()))


def subject_key(subject: str) -> str:
    return " ".join(subject.split()).casefold()


# --------------------------------------------------------------------------- CLI

def emit(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def cli(main: Callable[[], int]) -> None:
    try:
        code = main()
    except (LevantiaError, OSError, UnicodeDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        code = 1
    raise SystemExit(code)
