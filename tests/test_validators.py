"""Regression tests for the midPoint skills: validators, linters, lookup scripts and skill files.

Run: python3 -m unittest discover -s tests -v       (stdlib only)
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
FIX = ROOT / "tests" / "fixtures"
VALIDATE = SKILLS / "mp-schema" / "scripts" / "validate_object.py"
LOOKUP = SKILLS / "mp-schema" / "scripts" / "schema_lookup.py"
LINT = SKILLS / "mp-query-rest" / "scripts" / "lint_query.py"
CONN = SKILLS / "mp-resources" / "scripts" / "check_connector_config.py"
VERSIONS = ("4.8", "4.10")


def run(*args: str | Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, timeout=120)


class ValidateObject(unittest.TestCase):
    def test_bundled_assets_are_valid_in_both_versions(self):
        # files named *-4.8.xml / *-4.10.xml target one version; the others must pass on both
        for f in sorted(SKILLS.glob("*/assets/*.xml")):
            m = re.search(r"-(4\.\d+)\.xml$", f.name)
            for v in ([m.group(1)] if m else VERSIONS):
                with self.subTest(file=f.relative_to(ROOT).as_posix(), version=v):
                    r = run(VALIDATE, f, "--version", v)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_typo_gets_did_you_mean(self):
        r = run(VALIDATE, FIX / "bad" / "unknown-element.xml", "--version", "4.10")
        self.assertEqual(r.returncode, 1)
        self.assertIn("did you mean <inducement>", r.stdout)

    def test_invalid_enum_value(self):
        r = run(VALIDATE, FIX / "bad" / "bad-enum.xml")
        self.assertEqual(r.returncode, 1)
        self.assertIn("'orphan' is not a valid SynchronizationSituationType", r.stdout)

    def test_element_newer_than_version(self):
        r48 = run(VALIDATE, FIX / "bad" / "too-new-for-48.xml", "--version", "4.8")
        self.assertEqual(r48.returncode, 1)
        self.assertIn("it exists in 4.10", r48.stdout)
        r410 = run(VALIDATE, FIX / "bad" / "too-new-for-48.xml", "--version", "4.10")
        self.assertNotIn("associationType> is not allowed", r410.stdout)

    def test_deprecation_depends_on_version(self):
        f = FIX / "bad" / "deprecated-unlink.xml"
        self.assertNotIn("deprecated since", run(VALIDATE, f, "--version", "4.8").stdout)
        r = run(VALIDATE, f, "--version", "4.10")
        self.assertEqual(r.returncode, 0, "deprecation is a warning, not an error")
        self.assertIn("deprecated since 4.9", r.stdout)


class SchemaLookup(unittest.TestCase):
    def test_inherited_elements_and_flags(self):
        r = run(LOOKUP, "type", "MappingType", "--version", "4.10")
        self.assertEqual(r.returncode, 0)
        for item in ("strength", "expression", "from EvenMoreAbstractMappingType"):
            self.assertIn(item, r.stdout)

    def test_enum_and_group(self):
        self.assertIn("strong, normal, weak", run(LOOKUP, "enum", "MappingStrengthType").stdout)
        self.assertIn("<script>", run(LOOKUP, "group", "expressionEvaluator").stdout)

    def test_diff_between_versions(self):
        r = run(LOOKUP, "diff", "SchemaHandlingType")
        self.assertIn("associationType", r.stdout)

    def test_unknown_type_fails(self):
        self.assertEqual(run(LOOKUP, "type", "NoSuchType").returncode, 1)


class LintQuery(unittest.TestCase):
    def test_official_sample_queries_pass(self):
        lines = [l for l in (FIX / "samples-queries.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertGreater(len(lines), 100)
        for q in lines:
            with self.subTest(query=q[:80]):
                r = run(LINT, q)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_common_mistakes_are_errors(self):
        cases = {
            'givenName == "John"': "'='",
            'name = "a" && name = "b"': "and",
            'name LIKE "j%"': "LIKE",
            'inOid ("1", "2")': ".",
            'name = "jack" and (givenName = "J"': "",
            'name startswith "j"': "",
        }
        for q, hint in cases.items():
            with self.subTest(query=q):
                r = run(LINT, q)
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertIn(hint, r.stdout)


class ConnectorConfig(unittest.TestCase):
    def test_assets_pass(self):
        r = run(CONN, *sorted(SKILLS.glob("mp-resources/assets/*.xml")))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_typos_missing_required_and_secrets(self):
        r = run(CONN, FIX / "bad" / "connector-typo.xml")
        self.assertEqual(r.returncode, 1)
        self.assertIn("'baseDN' is not a property of LdapConnector", r.stdout)
        self.assertIn("(it exists in CsvConnector)", r.stdout)
        self.assertIn("required property 'host' is missing", r.stdout)
        self.assertIn("'bindPassword' is a secret", r.stdout)


class Snippets(unittest.TestCase):
    def test_marked_xml_snippets_validate(self):
        r = run(ROOT / "tests" / "check_snippets.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class SkillFiles(unittest.TestCase):
    def test_frontmatter(self):
        dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir())
        self.assertGreaterEqual(len(dirs), 9)
        for d in dirs:
            with self.subTest(skill=d.name):
                text = (d / "SKILL.md").read_text(encoding="utf-8")
                m = re.match(r"^---\nname: (.+)\ndescription: (.+?)\n---\n", text, re.S)
                self.assertIsNotNone(m, "frontmatter with name and description")
                self.assertEqual(m.group(1).strip(), d.name)
                self.assertLessEqual(len(m.group(2)), 1024)
                self.assertNotIn("<", m.group(2))

    def test_relative_paths_in_skills_exist(self):
        pat = re.compile(r"`((?:\.\./)?(?:mp-[\w-]+/)?(?:references|assets|scripts)/[\w./<>-]+?)`")
        for skill in SKILLS.glob("*/SKILL.md"):
            for ref in pat.findall(skill.read_text(encoding="utf-8")):
                if "<" in ref or "*" in ref:
                    continue
                base = SKILLS if ref.startswith("mp-") else skill.parent
                target = (base / ref).resolve()
                with self.subTest(skill=skill.parent.name, ref=ref):
                    self.assertTrue(target.exists(), f"{ref} referenced but missing")

    def test_generated_files_carry_banner(self):
        for f in list(SKILLS.glob("*/references/**/*.md")):
            text = f.read_text(encoding="utf-8")[:400]
            if "GENERATED" in text:
                self.assertRegex(text, r"GENERATED by tools/build_\w+\.py")

    def test_json_data_parses(self):
        for f in list(SKILLS.glob("*/scripts/*.json")) + list(ROOT.glob(".claude-plugin/*.json")):
            with self.subTest(file=f.name):
                json.loads(f.read_text(encoding="utf-8"))

    def test_no_copied_documentation_paragraphs(self):
        # docs.evolveum.com is CC BY-NC-ND: hand-written files must not contain long verbatim runs from docs/
        docs = Path("/tmp/mpsrc/midpoint-4.10/docs")
        if not docs.exists():
            self.skipTest("run tools/refresh.sh first to have the docs checkout")
        sentences = set()
        for adoc in docs.rglob("*.adoc"):
            for s in re.split(r"(?<=[.!?])\s+", adoc.read_text(encoding="utf-8", errors="replace")):
                s = " ".join(s.split())
                if len(s) > 90 and not s.startswith(("<", "|", "*", "-", "`", "[", "=")):
                    sentences.add(s)
        for f in SKILLS.rglob("*.md"):
            if "GENERATED" in f.read_text(encoding="utf-8")[:300]:
                continue
            text = " ".join(f.read_text(encoding="utf-8").split())
            hits = [s for s in sentences if s in text]
            with self.subTest(file=f.relative_to(ROOT).as_posix()):
                self.assertEqual(hits, [], "verbatim sentences from the CC BY-NC-ND docs")


if __name__ == "__main__":
    unittest.main()
