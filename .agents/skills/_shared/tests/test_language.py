"""The language of a run: chosen at init, applied to every generated document."""
import json
import re
import unittest

from pipeline_fixture import COVERAGE, EXTRACT, RUN, SURVEY, PipelineCase, replace_todo

SPANISH_LEFTOVERS = re.compile(r"[áéíóúñ¿]|deducido|confirmado|Trazabilidad|Preguntas|APTO|Ficha|Fuentes")


class LanguageTests(PipelineCase):
    def init(self, *extra: str, expect: int = 0):
        return self.cli(EXTRACT, "init", "--source", "source/lending-docs", "--run", RUN, *extra, expect=expect)

    def test_new_run_requires_a_language_and_keeps_it(self):
        self.assertIn("--lang is required", self.init(expect=1))
        self.assertEqual(self.init("--lang", "en")["language"], "en")
        self.assertEqual(self.init()["language"], "en")
        self.assertIn("keeps it", self.init("--lang", "es", expect=1))
        self.assertEqual(self.cli(EXTRACT, "status", "--run", RUN)["language"], "en")

    def test_run_stored_without_language_is_spanish(self):
        self.init("--lang", "es")
        path = self.repo / "process" / RUN / "state.json"
        state = json.loads(path.read_text(encoding="utf-8"))
        del state["language"]
        path.write_text(json.dumps(state), encoding="utf-8")
        self.assertEqual(self.cli(EXTRACT, "status", "--run", RUN)["language"], "es")
        self.assertIn("Propósito y contexto del sistema", self.cli(COVERAGE, "criteria", "--run", RUN))

    def test_english_run_publishes_english_documents(self):
        self.init("--lang", "en")
        overview = "source/lending-docs/overview.md"
        subject = "Tool lending"
        self.draft("B0001", [
            {"kind": "process", "subject": subject, "confidence": "declared",
             "statement": "Members borrow tools from the workshop.", "sources": [{"path": overview, "lines": "3-4"}]},
            {"kind": "actor", "subject": subject, "confidence": "derived", "basis": "The clerk approves them.",
             "statement": "The desk clerk decides on fragile requests.", "sources": [{"path": overview, "lines": "8"}]},
            {"kind": "metric", "subject": subject, "confidence": "hypothesis", "basis": "No term is given.",
             "statement": "The loan term might be one week.", "sources": []},
            {"kind": "rule", "subject": subject, "confidence": "hypothesis", "basis": "Implied by the block.",
             "statement": "Late members might be fined.", "sources": []},
        ])
        self.cli(EXTRACT, "ingest", "--run", RUN, "--batch", "B0001")
        path = self.repo / "process" / RUN / "survey" / "process-map.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "system": {"name": "Community workshop", "summary": "Tool lending between members."},
            "processes": [{"id": "P01", "slug": "tool-lending", "title": "Tool lending",
                           "purpose": "Request and approve loans.", "subjects": [subject]}],
        }), encoding="utf-8")
        self.cli(SURVEY, "approve-map", "--run", RUN, "--option", "1", "--answer", "1")
        self.cli(SURVEY, "defer", "--run", RUN, "--claims", "C-000003", "--reason", "It does not change the flow.")
        self.cli(SURVEY, "decide", "--run", RUN, "--claims", "C-000004", "--question", "Are late members fined?",
                 "--proposal-1", "No fine.", "--proposal-2", "Fined.", "--recommended", "1", "--option", "2",
                 "--answer", "2", "--statement", "Late members are fined.")
        self.cli(SURVEY, "scaffold", "--run", RUN)

        draft = self.repo / "process" / RUN / "survey" / "draft"
        none = "None identified in the sources."
        question = "- **PA-001** — What is the loan term? Hypothesis: a week. Impact: defines lateness. [C-000003]"
        bodies = {
            "functional-guide.md": {
                "Problem it solves": "Members borrow tools. [C-000001]",
                "Actors and responsibilities": "- Desk clerk (derived). [C-000002]",
                "End-to-end flow and decision points": "1. Request ([sheet](node_md/01-tool-lending.md)).",
                "Magnitudes and observed scope": "The sources give no volumes.",
                "Limitations of the sources": "The documentation is short.",
            },
            "node_md/01-tool-lending.md": {
                "Purpose and scope": "Loans. [C-000001]", "Actors": "Desk clerk (derived). [C-000002]",
                "Flow": "1. The member asks.", "Business rules": "- Late members are fined (confirmed). [C-000005]",
                "Exceptions and recovery": none, "Data and states": none, "Integrations": none,
                "Scheduled tasks": none, "Open questions": question,
            },
            "node_md/90-glossary.md": {"Terms": "| Term | Definition | Ref |\n|---|---|---|\n| Member | Borrower. | |"},
            "node_md/99-open-questions.md": {"Open questions": "- **PA-001** — What is the loan term?"},
        }
        for name, sections in bodies.items():
            text = (draft / name).read_text(encoding="utf-8")
            for title, body in sections.items():
                text = replace_todo(text, title, body)
            (draft / name).write_text(text, encoding="utf-8")

        self.cli(SURVEY, "trace", "--run", RUN)
        result = self.cli(SURVEY, "check", "--run", RUN)
        self.assertEqual(result["status"], "OK", result)
        self.cli(COVERAGE, "metrics", "--run", RUN)
        evaluation = self.evaluation(C12={"status": "PARTIAL", "gaps": ["No volumes."],
                                          "justification": "Missing."})
        for item in evaluation["criteria"]:
            item.update(justification="Covered.", evidence=["functional-guide.md#Problem it solves"])
        evaluation.update(summary="A small but coherent survey.", requests=["Loan terms and volumes."])
        (self.repo / "process" / RUN / "coverage" / "evaluation.json").write_text(json.dumps(evaluation),
                                                                                encoding="utf-8")
        checked = self.cli(COVERAGE, "check-evaluation", "--run", RUN)
        self.assertEqual(checked["verdictLabel"], "FIT WITH RESERVATIONS")
        self.cli(COVERAGE, "report", "--run", RUN)
        self.cli(SURVEY, "publish", "--run", RUN)

        out = self.repo / "output" / RUN
        self.assertTrue((out / "functional_doc/functional-guide.md").is_file())
        self.assertFalse((out / "functional_doc/guia-funcional.md").exists())
        for document in out.rglob("*.md"):
            leftover = SPANISH_LEFTOVERS.search(document.read_text(encoding="utf-8"))
            self.assertIsNone(leftover, f"{document.name}: {leftover}")
        closing = (out / "traceability/closing-report.md").read_text(encoding="utf-8")
        self.assertIn("**Coverage verdict:** FIT WITH RESERVATIONS", closing)
        self.assertIn("Confirmed (C-000005)", closing)
        self.assertIn("## Appendix A. Deductions", closing)


if __name__ == "__main__":
    unittest.main()
