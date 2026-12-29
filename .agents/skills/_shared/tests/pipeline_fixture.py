"""Synthetic repository and CLI runner shared by the skill tests. Never uses real sources."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
EXTRACT = SKILLS / "levantia-extract-claims/scripts/extract.py"
SURVEY = SKILLS / "levantia-build-survey/scripts/survey.py"
COVERAGE = SKILLS / "levantia-evaluate-coverage/scripts/coverage.py"
sys.path.insert(0, str(SKILLS / "_shared"))

OVERVIEW = """# Lending desk

## Purpose
Members borrow tools from the community workshop.

## Requests
A member files a request with the tool and the dates.
The desk clerk approves requests for tools marked as fragile.

## Returns
Late returns block new requests until the clerk clears them.
"""

TECHNICAL = """# Parameter block REQPARM

| Field | Format |
|---|---|
| REQ-ID | A12 |
| MEMBER | N8 |
"""

RUN = "lending"


class PipelineCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="levantia-test-"))
        self.repo = self.tmp / "repo"
        source = self.repo / "source" / "lending-docs"
        (source / "detail").mkdir(parents=True)
        (source / "overview.md").write_text(OVERVIEW, encoding="utf-8")
        (source / "detail" / "reqparm.md").write_text(TECHNICAL, encoding="utf-8")
        (source / "diagram.png").write_bytes(b"\x89PNG")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cli(self, script: Path, *args: str, expect: int = 0) -> dict | str:
        result = subprocess.run([sys.executable, str(script), "--repository", str(self.repo), *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expect, f"{args}\nstdout={result.stdout}\nstderr={result.stderr}")
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError:
            return result.stdout + result.stderr

    def draft(self, batch: str, rows: list[dict]) -> None:
        path = self.repo / "process" / RUN / "drafts" / f"{batch}.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    # A complete, valid walk through extraction, used by the later stages.
    def extract_all(self) -> None:
        self.cli(EXTRACT, "init", "--source", "source/lending-docs", "--run", RUN, "--lang", "es")
        ov = "source/lending-docs/overview.md"
        tech = "source/lending-docs/detail/reqparm.md"
        self.draft("B0001", [
            {"kind": "process", "subject": "Préstamo de herramientas", "confidence": "declared",
             "statement": "Los socios toman prestadas herramientas del taller.", "sources": [{"path": ov, "lines": "3-4"}]},
            {"kind": "rule", "subject": "Préstamo de herramientas", "confidence": "declared",
             "statement": "Las herramientas frágiles requieren aprobación del encargado.", "sources": [{"path": ov, "lines": "8"}]},
            {"kind": "actor", "subject": "Préstamo de herramientas", "confidence": "derived",
             "basis": "La aprobación la hace el encargado del mostrador.",
             "statement": "El encargado del mostrador decide las solicitudes frágiles.", "sources": [{"path": ov, "lines": "8"}]},
            {"kind": "rule", "subject": "Devoluciones", "confidence": "declared",
             "statement": "Una devolución tardía bloquea nuevas solicitudes hasta que el encargado la libera.",
             "sources": [{"path": ov, "lines": "11"}]},
            {"kind": "metric", "subject": "Devoluciones", "confidence": "hypothesis",
             "basis": "Las fuentes no dan plazos.", "statement": "El plazo de devolución podría ser semanal.",
             "sources": []},
            {"kind": "data_entity", "subject": "Área de parámetros", "confidence": "declared",
             "relevance": "technical_only", "statement": "Bloque de parámetros con identificador y socio.",
             "technical_refs": ["REQPARM"], "sources": [{"path": tech, "lines": "1-6"}]},
        ])
        self.cli(EXTRACT, "ingest", "--run", RUN, "--batch", "B0001")

    def write_map(self) -> None:
        process_map = {
            "system": {"name": "Taller comunitario", "summary": "Préstamo de herramientas entre socios."},
            "processes": [
                {"id": "P01", "slug": "tool-lending", "title": "Préstamo de herramientas",
                 "purpose": "Solicitar y aprobar préstamos.", "subjects": ["Préstamo de herramientas"]},
                {"id": "P02", "slug": "returns", "title": "Devoluciones",
                 "purpose": "Recibir herramientas y gestionar retrasos.", "subjects": ["Devoluciones"]},
            ],
            "excluded": [],
        }
        path = self.repo / "process" / RUN / "survey" / "process-map.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(process_map, ensure_ascii=False), encoding="utf-8")

    def approve_and_defer(self) -> None:
        """Approve the map and keep the only hypothesis (C-000005) as an open question."""
        self.cli(SURVEY, "approve-map", "--run", RUN, "--option", "1", "--answer", "1")
        self.cli(SURVEY, "defer", "--run", RUN, "--claims", "C-000005",
                 "--reason", "El plazo no cambia el recorrido; queda como pregunta abierta.")

    def fill_draft(self) -> None:
        draft = self.repo / "process" / RUN / "survey" / "draft"
        none = "No se identifican en las fuentes."
        guide = (draft / "guia-funcional.md").read_text(encoding="utf-8")
        replacements = {
            "Qué problema resuelve": "Los socios toman prestadas herramientas del taller. [C-000001]",
            "Actores y responsabilidades": "- Encargado del mostrador: aprueba solicitudes frágiles (deducido). [C-000003]",
            "Recorrido general y puntos de decisión": "1. Solicitud ([ficha](node_md/01-tool-lending.md)).\n"
                                                      "2. Devolución ([ficha](node_md/02-returns.md)).",
            "Magnitudes y alcance de lo observado": "Las fuentes no aportan volúmenes.",
            "Limitaciones de las fuentes": "Un documento solo describe un bloque de parámetros técnico.",
        }
        for title, body in replacements.items():
            guide = replace_todo(guide, title, body)
        (draft / "guia-funcional.md").write_text(guide, encoding="utf-8")
        sheet1 = (draft / "node_md/01-tool-lending.md").read_text(encoding="utf-8")
        for title, body in {
            "Propósito y alcance": "Solicitud y aprobación de préstamos. [C-000001]",
            "Actores": "Encargado del mostrador (deducido). [C-000003]",
            "Recorrido": "1. El socio solicita.\n2. Si es frágil, el encargado aprueba.",
            "Reglas de negocio": "| Regla | Condición | Resultado | Ref |\n|---|---|---|---|\n"
                                 "| Aprobación | Herramienta frágil | Requiere encargado | [C-000002] |",
            "Excepciones y recuperación": none, "Datos y estados": none, "Integraciones": none,
            "Tareas programadas": none, "Preguntas abiertas": none,
        }.items():
            sheet1 = replace_todo(sheet1, title, body)
        (draft / "node_md/01-tool-lending.md").write_text(sheet1, encoding="utf-8")
        sheet2 = (draft / "node_md/02-returns.md").read_text(encoding="utf-8")
        for title, body in {
            "Propósito y alcance": "Recepción de herramientas.",
            "Actores": none, "Recorrido": "1. El socio devuelve.",
            "Reglas de negocio": "- Una devolución tardía bloquea nuevas solicitudes. [C-000004]",
            "Excepciones y recuperación": none, "Datos y estados": none, "Integraciones": none,
            "Tareas programadas": none,
            "Preguntas abiertas": "- **PA-001** — ¿Cuál es el plazo de devolución? Hipótesis: semanal. "
                                  "Impacto: define el retraso. [C-000005]",
        }.items():
            sheet2 = replace_todo(sheet2, title, body)
        (draft / "node_md/02-returns.md").write_text(sheet2, encoding="utf-8")
        glossary = replace_todo((draft / "node_md/90-glossary.md").read_text(encoding="utf-8"), "Términos",
                                "| Término | Definición | Ref |\n|---|---|---|\n| Socio | Persona que pide prestado. | |")
        (draft / "node_md/90-glossary.md").write_text(glossary, encoding="utf-8")
        questions = replace_todo((draft / "node_md/99-open-questions.md").read_text(encoding="utf-8"),
                                 "Preguntas abiertas",
                                 "### Devoluciones\n\n- **PA-001** — ¿Cuál es el plazo de devolución?")
        (draft / "node_md/99-open-questions.md").write_text(questions, encoding="utf-8")

    def evaluation(self, **overrides) -> dict:
        import levantia_common as lc
        criteria = lc.read_json(SKILLS / "_shared" / "criteria.json")["criteria"]
        items = []
        for criterion in criteria:
            items.append({"id": criterion["id"], "status": "MET", "justification": "Cubierto.",
                          "evidence": ["guia-funcional.md#Qué problema resuelve"], "gaps": []})
        for item in items:
            if item["id"] in overrides:
                item.update(overrides[item["id"]])
        return {"summary": "Levantamiento pequeño pero coherente.", "criteria": items,
                "requests": ["Plazos y volúmenes de préstamo del taller."]}


def replace_todo(text: str, title: str, body: str) -> str:
    lines = text.splitlines()
    index = lines.index(f"## {title}")
    end = next(n for n in range(index + 1, len(lines)) if lines[n].startswith("## ") or n == len(lines) - 1)
    segment = [line for line in lines[index + 1:end] if not line.startswith("<!-- TODO")]
    return "\n".join(lines[:index + 1] + ["", body] + [l for l in segment if l.strip()] + [""] + lines[end:]) + "\n"
