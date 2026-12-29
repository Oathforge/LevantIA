"""End-to-end pipeline on a synthetic corpus: extraction, map, draft, coverage and publication."""
import json
import unittest

from pipeline_fixture import COVERAGE, EXTRACT, RUN, SURVEY, PipelineCase


class PipelineTests(PipelineCase):
    def test_full_pipeline_publishes_functional_doc(self):
        self.extract_all()
        self.write_map()
        self.assertEqual(self.cli(SURVEY, "map-check", "--run", RUN)["status"], "VALID")
        self.cli(SURVEY, "scaffold", "--run", RUN, expect=1)  # not approved yet
        self.cli(SURVEY, "approve-map", "--run", RUN, "--option", "1", "--answer", "1, vale")
        self.assertIn("without a decision", self.cli(EXTRACT, "status", "--run", RUN)["next"])
        self.cli(SURVEY, "defer", "--run", RUN, "--claims", "C-000005", "--reason", "No cambia el recorrido.")
        self.cli(SURVEY, "scaffold", "--run", RUN)
        self.assertEqual(self.cli(SURVEY, "check", "--run", RUN, expect=1)["status"], "ERRORS")
        self.fill_draft()
        self.cli(SURVEY, "trace", "--run", RUN)
        result = self.cli(SURVEY, "check", "--run", RUN)
        self.assertEqual(result["status"], "OK", result)
        self.cli(COVERAGE, "metrics", "--run", RUN)
        evaluation = self.evaluation(C12={"status": "PARTIAL", "gaps": ["Sin volúmenes."]})
        path = self.repo / "process" / RUN / "coverage" / "evaluation.json"
        path.write_text(json.dumps(evaluation, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(self.cli(COVERAGE, "check-evaluation", "--run", RUN)["verdict"], "FIT_WITH_RESERVATIONS")
        self.cli(SURVEY, "publish", "--run", RUN, expect=1)  # report missing
        self.cli(COVERAGE, "report", "--run", RUN)
        published = self.cli(SURVEY, "publish", "--run", RUN)
        self.assertEqual(published["status"], "PUBLISHED")
        out = self.repo / "output" / RUN
        self.assertTrue((out / "functional_doc/guia-funcional.md").is_file())
        self.assertTrue((out / "functional_doc/node_md/01-tool-lending.md").is_file())
        self.assertTrue((out / "traceability/coverage-report.md").is_file())
        self.assertTrue((out / "traceability/decisions.json").is_file())
        closing = (out / "traceability/closing-report.md").read_text(encoding="utf-8")
        self.assertIn("**Veredicto de cobertura:** APTO CON RESERVAS", closing)
        self.assertIn("| 01 Préstamo de herramientas | 2 | 1 | 0 | 0 |", closing)
        self.assertIn("| D-001 | C-000005 | No cambia el recorrido. |", closing)
        self.assertIn("- [C-000003] El encargado del mostrador decide", closing)
        self.assertIn("- Plazos y volúmenes de préstamo del taller.", closing)
        self.assertIn("- **PA-001** — ¿Cuál es el plazo de devolución?", closing)
        sheet = (out / "functional_doc/node_md/02-returns.md").read_text(encoding="utf-8")
        self.assertIn("| C-000004 | declarado | `overview.md` L11 |", sheet)
        status = self.cli(EXTRACT, "status", "--run", RUN)
        self.assertEqual(status["next"], "published: nothing pending")

    def test_hypothesis_outside_open_questions_is_rejected(self):
        self.extract_all()
        self.write_map()
        self.approve_and_defer()
        self.cli(SURVEY, "scaffold", "--run", RUN)
        self.fill_draft()
        sheet = self.repo / "process" / RUN / "survey/draft/node_md/02-returns.md"
        text = sheet.read_text(encoding="utf-8").replace("1. El socio devuelve.",
                                                         "1. El socio devuelve en una semana. [C-000005]")
        sheet.write_text(text, encoding="utf-8")
        self.cli(SURVEY, "trace", "--run", RUN)
        result = self.cli(SURVEY, "check", "--run", RUN, expect=1)
        self.assertTrue(any("hypothesis C-000005" in error for error in result["errors"]), result)

    def test_derived_claim_needs_mark_and_uncited_claims_fail(self):
        self.extract_all()
        self.write_map()
        self.approve_and_defer()
        self.cli(SURVEY, "scaffold", "--run", RUN)
        self.fill_draft()
        sheet = self.repo / "process" / RUN / "survey/draft/node_md/01-tool-lending.md"
        text = sheet.read_text(encoding="utf-8").replace("Encargado del mostrador (deducido). [C-000003]",
                                                         "Encargado del mostrador.")
        sheet.write_text(text, encoding="utf-8")
        guide = self.repo / "process" / RUN / "survey/draft/guia-funcional.md"
        guide.write_text(guide.read_text(encoding="utf-8").replace(
            "aprueba solicitudes frágiles (deducido). [C-000003]", "aprueba solicitudes frágiles. [C-000003]"),
            encoding="utf-8")
        self.cli(SURVEY, "trace", "--run", RUN)
        result = self.cli(SURVEY, "check", "--run", RUN, expect=1)
        self.assertTrue(any("needs the mark (deducido)" in error for error in result["errors"]), result)

    def test_unmapped_subject_blocks_the_map(self):
        self.extract_all()
        self.write_map()
        path = self.repo / "process" / RUN / "survey" / "process-map.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["processes"] = data["processes"][:1]
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        result = self.cli(SURVEY, "map-check", "--run", RUN, expect=1)
        self.assertTrue(any("unmapped subject 'Devoluciones'" in error for error in result["errors"]), result)

    def test_evaluation_guards(self):
        self.extract_all()
        self.write_map()
        self.approve_and_defer()
        self.cli(SURVEY, "scaffold", "--run", RUN)
        self.fill_draft()
        self.cli(SURVEY, "trace", "--run", RUN)
        self.cli(SURVEY, "check", "--run", RUN)
        self.cli(COVERAGE, "metrics", "--run", RUN)
        evaluation = self.evaluation(C04={"status": "NOT_APPLICABLE"},
                                     C05={"status": "MET", "evidence": ["guia-funcional.md#No existe"]})
        path = self.repo / "process" / RUN / "coverage" / "evaluation.json"
        path.write_text(json.dumps(evaluation, ensure_ascii=False), encoding="utf-8")
        result = self.cli(COVERAGE, "check-evaluation", "--run", RUN, expect=1)
        errors = " ".join(result["errors"])
        self.assertIn("C04 is mandatory", errors)
        self.assertIn("C05: evidence", errors)
        self.assertIn("C12 cannot be MET", errors)

    def test_unresolved_uncertainty_blocks_the_check(self):
        self.extract_all()
        self.write_map()
        self.cli(SURVEY, "approve-map", "--run", RUN, "--option", "1", "--answer", "1")
        pending = self.cli(SURVEY, "decisions", "--run", RUN)
        self.assertEqual(pending["pendingClaims"], 1)
        self.assertEqual(pending["pending"][0]["process"], "P02")
        self.cli(SURVEY, "scaffold", "--run", RUN)
        self.fill_draft()
        self.cli(SURVEY, "trace", "--run", RUN)
        result = self.cli(SURVEY, "check", "--run", RUN, expect=1)
        self.assertTrue(any("C-000005 (P02) is an unresolved uncertainty" in e for e in result["errors"]), result)

    def test_user_answer_becomes_confirmed_claim(self):
        self.extract_all()
        self.write_map()
        self.cli(SURVEY, "approve-map", "--run", RUN, "--option", "1", "--answer", "1")
        decide = ["decide", "--run", RUN, "--claims", "C-000005", "--question", "¿Cuál es el plazo de devolución?",
                  "--proposal-1", "Plazo semanal.", "--proposal-2", "Plazo quincenal.", "--recommended", "1"]
        self.cli(SURVEY, *decide, "--option", "3", "--answer", "3", expect=1)  # option 3 without text
        self.cli(SURVEY, *decide, "--option", "1", "--answer", "1", expect=1)  # options 1-3 need --statement
        result = self.cli(SURVEY, *decide, "--option", "3", "--answer", "Son 10 días naturales.",
                          "--statement", "El plazo de devolución es de 10 días naturales.")
        self.assertEqual(result["resultClaim"], "C-000007")
        self.cli(SURVEY, *decide, "--option", "1", "--answer", "1", "--statement", "x", expect=1)  # already settled
        self.cli(SURVEY, "scaffold", "--run", RUN)
        self.fill_draft()
        sheet = self.repo / "process" / RUN / "survey/draft/node_md/02-returns.md"
        text = sheet.read_text(encoding="utf-8")
        text = text.replace("1. El socio devuelve.", "1. El socio devuelve en 10 días. [C-000007]")
        sheet.write_text(text, encoding="utf-8")
        self.cli(SURVEY, "trace", "--run", RUN)
        errors = " ".join(self.cli(SURVEY, "check", "--run", RUN, expect=1)["errors"])
        self.assertIn("C-000005 was settled by D-001: cite C-000007 instead", errors)
        self.assertIn("confirmed claim C-000007 needs the mark (confirmado)", errors)
        text = text.replace("en 10 días. [C-000007]", "en 10 días (confirmado). [C-000007]")
        text = text.replace("- **PA-001** — ¿Cuál es el plazo de devolución? Hipótesis: semanal. "
                            "Impacto: define el retraso. [C-000005]", "No se identifican en las fuentes.")
        sheet.write_text(text, encoding="utf-8")
        questions = self.repo / "process" / RUN / "survey/draft/node_md/99-open-questions.md"
        questions.write_text(questions.read_text(encoding="utf-8").replace(
            "### Devoluciones\n\n- **PA-001** — ¿Cuál es el plazo de devolución?", "No se identifican en las fuentes."),
            encoding="utf-8")
        self.cli(SURVEY, "trace", "--run", RUN)
        result = self.cli(SURVEY, "check", "--run", RUN)
        self.assertEqual(result["status"], "OK", result)
        self.assertIn("| C-000007 | confirmado | Decisión D-001 (respuesta del usuario) |", sheet.read_text(encoding="utf-8"))

    def test_extracted_claims_cannot_be_confirmed(self):
        self.cli(EXTRACT, "init", "--source", "source/lending-docs", "--run", RUN, "--lang", "es")
        self.draft("B0001", [{"kind": "rule", "subject": "X", "confidence": "confirmed", "statement": "Y",
                              "sources": [{"path": "source/lending-docs/overview.md", "lines": "3"}]}])
        result = self.cli(EXTRACT, "ingest", "--run", RUN, "--batch", "B0001", expect=1)
        self.assertIn("only by survey.py decide", " ".join(result["errors"]))


if __name__ == "__main__":
    unittest.main()
