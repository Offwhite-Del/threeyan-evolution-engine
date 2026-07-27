import ast
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[2]
PACKAGE = REPOSITORY / "industrial_v50"


class BoundaryTests(unittest.TestCase):
    def test_v50_uses_only_standard_library_and_local_imports(self):
        external: set[str] = set()
        for path in PACKAGE.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    external.update(alias.name.split(".")[0] for alias in node.names if alias.name.split(".")[0] not in sys.stdlib_module_names)
                if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    root = node.module.split(".")[0]
                    if root not in sys.stdlib_module_names and root != "industrial_v50":
                        external.add(root)
        self.assertEqual(external, set())

    def test_v50_does_not_import_or_name_legacy_runtime_paths(self):
        source = "\n".join(path.read_text(encoding="utf-8") for path in PACKAGE.glob("*.py"))
        for token in (
            "evolution_" "v44",
            "进化引擎" "_v49",
            "kg_sqlite" "_v2",
            "feishu" "_watchdog",
            "memory" "_curator",
        ):
            with self.subTest(token=token):
                self.assertNotIn(token, source)

    def test_v50_source_and_example_have_no_credential_literals(self):
        source = "\n".join(
            path.read_text(encoding="utf-8")
            for root in (PACKAGE, REPOSITORY / "examples" / "industrial_v50")
            for path in root.glob("**/*")
            if path.is_file() and path.suffix in {".py", ".json"}
        )
        patterns = (
            r"sk-[A-Za-z0-9_-]{16,}",
            r"Bearer\s+[A-Za-z0-9._-]{16,}",
            r"api_key\s*=\s*['\"][^'\"]{8,}",
        )
        self.assertFalse(any(re.search(pattern, source) for pattern in patterns))

    def test_public_example_is_bound_to_its_synthetic_source_note(self):
        example_root = REPOSITORY / "examples" / "industrial_v50"
        note = example_root / "source_note.txt"
        case = json.loads((example_root / "synthetic_case.json").read_text(encoding="utf-8"))
        self.assertTrue(note.read_text(encoding="utf-8").startswith("All people, devices, protocols, and events in this fixture are fictional."))
        self.assertEqual(case["evidence"][0]["source_ref"], "synthetic://fixture-source/S-001")
        self.assertEqual(case["evidence"][0]["source_sha256"], hashlib.sha256(note.read_bytes()).hexdigest())

    def test_public_candidate_has_no_provider_or_network_adapter(self):
        self.assertFalse((PACKAGE / "provider.py").exists())
        source = "\n".join(path.read_text(encoding="utf-8") for path in PACKAGE.glob("*.py"))
        self.assertNotIn("urllib", source)
        self.assertNotIn("ProviderConfig", source)

    def test_repository_identity_marks_v50_candidate_not_deployed(self):
        readme = (REPOSITORY / "README.md").read_text(encoding="utf-8")
        version = json.loads((REPOSITORY / "VERSION.json").read_text(encoding="utf-8"))
        self.assertIn("V50 Candidate / Canary", readme)
        self.assertNotIn("nohup python3 -u 进化引擎" "_v49.py", readme)
        self.assertNotRegex(readme, r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
        self.assertEqual(version["current_track"], "v50")
        self.assertEqual(version["versions"]["v50"]["status"], "candidate_canary")
        self.assertFalse(version["versions"]["v50"]["deployed"])
        self.assertFalse(version["versions"]["v50"]["stable"])

    def test_ci_has_blocking_v50_job(self):
        workflow = (REPOSITORY / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("  v50:", workflow)
        self.assertIn("python -m unittest discover -s tests/industrial_v50 -t . -v", workflow)
        self.assertIn('python-version: ["3.10", "3.11"]', workflow)
        self.assertNotIn("python -m unittest discover -s tests/industrial_v50 -t . -v || true", workflow)

    def test_repository_declares_cloud_python_310_compatibility(self):
        readme = (REPOSITORY / "README.md").read_text(encoding="utf-8")
        operations = (REPOSITORY / "docs" / "industrial_v50" / "OPERATIONS.md").read_text(encoding="utf-8")
        self.assertIn("Python 3.10 or newer", readme)
        self.assertIn("Python 3.10-or-newer", operations)


if __name__ == "__main__":
    unittest.main()
