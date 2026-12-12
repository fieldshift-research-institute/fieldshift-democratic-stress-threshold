"""The proof-first page, module card and source files follow the publication decision."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from fsri_engine import policy
from fsri_engine import water_staircase_proof as proof
from fsri_engine.build import BuildBlocked, Builder


class WaterStaircaseProofFirstTest(unittest.TestCase):
    def test_preview_includes_both_languages_and_lean_sources(self):
        with tempfile.TemporaryDirectory() as out:
            builder = Builder("preview", out=out)
            builder.build()
            self.assertIn("Återhämtning efter kollaps?", builder.files[f"{proof.BASE}_sv.html"].decode())
            self.assertIn("Recovery after collapse?", builder.files[f"{proof.BASE}.html"].decode())
            for index in ("laboratory/index.html", "laboratory/index_sv.html"):
                self.assertIn(f'id="{proof.ANCHOR}"', builder.files[index].decode())
                self.assertNotIn("fsri-lab-water-staircase-proof-first", builder.files[index].decode())
            for name in proof.FILES:
                self.assertEqual(builder.files[f"{proof.BASE}/{name}"], (proof.DIRECTORY / name).read_bytes())

    def test_production_excludes_the_unapproved_module_and_its_files(self):
        with tempfile.TemporaryDirectory() as out:
            builder = Builder("production", out=out)
            builder.reg.get(proof.TOOL)["publication_status"] = "OWNER_REVIEW"
            builder.approvals.pop(proof.TOOL, None)
            builder.build()
            self.assertFalse(any(path.startswith(proof.BASE) for path in builder.files))
            for path, data in builder.files.items():
                if path.endswith(".html"):
                    self.assertNotIn(proof.BASE.encode(), data, path)

    def test_production_renders_the_exact_approved_module(self):
        with tempfile.TemporaryDirectory() as out:
            builder = Builder("production", out=out)
            entry = builder.reg.get(proof.TOOL)
            entry["publication_status"] = "APPROVED_FOR_PUBLICATION"
            # An in-memory test witness. No approval file or owner record is written.
            builder.approvals[proof.TOOL] = [{
                "entry_id": proof.TOOL,
                "kind": "OWNER_DECISION",
                "content_sha256": policy.content_hash(entry),
                "reference": "TEST-FIXTURE",
                "approved_by": "Test Owner",
            }]
            builder.build()
            for page in (f"{proof.BASE}.html", f"{proof.BASE}_sv.html"):
                self.assertIn(page, builder.files)
                self.assertNotIn(b'class="preview-banner"', builder.files[page])
            for name in proof.FILES:
                self.assertIn(f"{proof.BASE}/{name}", builder.files)

    def test_changed_module_inputs_block_the_build(self):
        with tempfile.TemporaryDirectory() as out:
            builder = Builder("preview", out=out)
            builder.reg.get(proof.TOOL)["page_content_sha256"] = "0" * 64
            with self.assertRaisesRegex(BuildBlocked, "module inputs do not match"):
                builder.build()
