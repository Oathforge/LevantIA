"""Extraction contract on synthetic sources: inventory, batching, ingestion and drift."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared" / "tests"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from pipeline_fixture import EXTRACT, RUN, PipelineCase  # noqa: E402
import extract  # noqa: E402


class BatchPlanningTests(unittest.TestCase):
    def test_small_document_is_one_unit(self):
        units = extract.plan_units("a.md", "# T\n\ntext\n", 4000)
        self.assertEqual(units, [{"path": "a.md", "start": 1, "end": 3, "bytes": 10}])

    def test_large_document_is_cut_at_headings_within_budget(self):
        body = "".join(f"## Section {n}\n" + ("word " * 300 + "\n") for n in range(10))
        units = extract.plan_units("big.md", body, 4000)
        self.assertGreater(len(units), 1)
        self.assertTrue(all(unit["bytes"] <= 4000 for unit in units))
        lines = body.splitlines()
        for unit in units:
            self.assertTrue(lines[unit["start"] - 1].startswith("## "))
        self.assertEqual(units[0]["start"], 1)
        self.assertEqual(units[-1]["end"], len(lines))

    def test_section_larger_than_budget_is_split_by_lines(self):
        body = "# Only\n" + "".join("line %d with some words\n" % n for n in range(2000))
        units = extract.plan_units("flat.md", body, 4000)
        self.assertTrue(all(unit["bytes"] <= 4000 for unit in units))
        self.assertEqual(sum(unit["end"] - unit["start"] + 1 for unit in units), len(body.splitlines()))

    def test_batches_pack_units(self):
        units = [{"path": f"{n}.md", "start": 1, "end": 1, "bytes": 1500} for n in range(5)]
        batches = extract.plan_batches(units, 4000)
        self.assertEqual([len(batch["units"]) for batch in batches], [2, 2, 1])
        self.assertEqual(batches[0]["id"], "B0001")


class ExtractCliTests(PipelineCase):
    def test_init_inventories_text_and_skips_binaries(self):
        result = self.cli(EXTRACT, "init", "--source", "source/lending-docs", "--run", RUN, "--lang", "es")
        self.assertEqual(result["documents"], 2)
        self.assertEqual(result["skipped"][0]["path"], "source/lending-docs/diagram.png")
        again = self.cli(EXTRACT, "init", "--source", "source/lending-docs", "--run", RUN)
        self.assertEqual(again["status"], "ALREADY_INITIALISED")

    def test_source_outside_source_root_is_refused(self):
        (self.repo / "elsewhere").mkdir()
        (self.repo / "elsewhere" / "a.md").write_text("# A\n", encoding="utf-8")
        self.cli(EXTRACT, "init", "--source", "elsewhere", "--lang", "es", expect=1)

    def test_invalid_claims_are_reported_and_not_stored(self):
        self.cli(EXTRACT, "init", "--source", "source/lending-docs", "--run", RUN, "--lang", "es")
        ov = "source/lending-docs/overview.md"
        self.draft("B0001", [
            {"kind": "rule", "subject": "X", "confidence": "declared", "statement": "s",
             "sources": [{"path": ov, "lines": "999"}]},
            {"kind": "rule", "subject": "X", "confidence": "derived", "statement": "s",
             "sources": [{"path": ov, "lines": "2"}]},
            {"kind": "magic", "subject": "X", "confidence": "declared", "statement": "s",
             "sources": [{"path": ov, "lines": "2"}]},
        ])
        result = self.cli(EXTRACT, "ingest", "--run", RUN, "--batch", "B0001", expect=1)
        self.assertEqual(result["errorCount"], 3)
        self.assertFalse((self.repo / "process" / RUN / "claims" / "B0001.jsonl").exists())

    def test_empty_batch_needs_a_reason(self):
        self.cli(EXTRACT, "init", "--source", "source/lending-docs", "--run", RUN, "--lang", "es")
        self.draft("B0001", [])
        self.cli(EXTRACT, "ingest", "--run", RUN, "--batch", "B0001", expect=1)
        result = self.cli(EXTRACT, "ingest", "--run", RUN, "--batch", "B0001",
                          "--empty-reason", "Solo contiene un índice.")
        self.assertEqual(result["claims"], 0)

    def test_replace_retires_previous_ids(self):
        self.extract_all()
        self.draft("B0001", [{"kind": "rule", "subject": "Devoluciones", "confidence": "declared",
                              "statement": "s", "sources": [{"path": "source/lending-docs/overview.md",
                                                             "lines": "11"}]}])
        self.cli(EXTRACT, "ingest", "--run", RUN, "--batch", "B0001", expect=1)
        result = self.cli(EXTRACT, "ingest", "--run", RUN, "--batch", "B0001", "--replace")
        self.assertEqual(result["firstId"], "C-000007")
        state = json.loads((self.repo / "process" / RUN / "state.json").read_text(encoding="utf-8"))
        self.assertIn("C-000001", state["extraction"]["retired"])

    def test_changed_source_is_detected(self):
        self.cli(EXTRACT, "init", "--source", "source/lending-docs", "--run", RUN, "--lang", "es")
        (self.repo / "source/lending-docs/overview.md").write_text("# Changed\n", encoding="utf-8")
        output = self.cli(EXTRACT, "show", "--run", RUN, "--batch", "B0001", expect=1)
        self.assertIn("SOURCE_CHANGED", output)
        output = self.cli(EXTRACT, "init", "--source", "source/lending-docs", "--run", RUN, "--lang", "es", expect=1)
        self.assertIn("SOURCE_CHANGED", output)

    def test_digest_groups_subjects(self):
        self.extract_all()
        output = self.cli(EXTRACT, "digest", "--run", RUN)
        self.assertIn("Préstamo de herramientas | 3 |", output)


if __name__ == "__main__":
    unittest.main()
