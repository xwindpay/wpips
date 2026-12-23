"""Tests for check_wpips.py. They use made-up files in a temporary folder and never touch the network."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check_wpips as check

DISCUSSION = f"{check.REPO_URL}/discussions/5"


def document(number="?", drop=None, empty=None, **changes):
    title = changes.get("Title", "Test only")
    fields = {
        "WPIP": number,
        "Title": title,
        "Authors": "Test Person (@example)",
        "Status": "Draft",
        "Type": "Interface",
        "Assigned": "?" if number == "?" else "2030-01-31",
        "License": "CC0-1.0",
        "Discussion": DISCUSSION,
    }
    fields.update({k.replace("_", "-"): v for k, v in changes.items()})
    lines = [f"# WPIP-{number}: {title}", "", "```"]
    lines += [f"{k}: {v}" for k, v in fields.items() if v is not None] + ["```", ""]
    for name in check.SECTIONS:
        if name != drop:
            lines += [f"## {name}", "", "<!-- hint -->" if name == empty else "Text.", ""]
    return "\n".join(lines)


class CheckTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.write("README.md", f"# Test\n\n{check.TABLE_START}\n{check.TABLE_END}\n")

    def write(self, name, text):
        (self.root / name).write_text(text, encoding="utf-8", newline="\n")

    def errors(self, **options):
        check.run(self.root, write=True)
        return "\n".join(check.run(self.root, **options)[0].errors)

    def assertProblem(self, text, **options):
        self.assertIn(text, self.errors(**options))

    # Good files

    def test_good_files_pass(self):
        self.write("wpip-draft-my-idea.md", document())
        self.write("wpip-0002.md", document("2"))
        self.assertEqual(self.errors(), "")

    # Numbers

    def test_author_chooses_number(self):
        self.write("wpip-draft-my-idea.md", document("7"))
        self.assertProblem("the author must not choose a number")

    def test_number_differs_from_file_name(self):
        self.write("wpip-0002.md", document("3"))
        self.assertProblem("but the file name says 2")

    def test_bad_file_name(self):
        self.write("wpip-2.md", document("2"))
        self.assertProblem("the file name must be")

    # Header

    def test_each_required_field(self):
        for field in check.REQUIRED:
            with self.subTest(field):
                self.write("wpip-0002.md", document("2", **{field: None}))
                self.assertProblem(f'"{field}" is missing')

    def test_bad_values(self):
        cases = {
            "Status": ("Final", 'status "Final" is not valid'),
            "Type": ("Core", 'type "Core" is not valid'),
            "Assigned": ("2030-02-31", "must be a real date"),
            "License": ("MIT", "the license must be"),
            "Authors": ("Someone", "must be in the form"),
            "Discussion": ("https://example.com/1", "must link to a discussion"),
            "Requires": ("99", "WPIP-99, which does not exist"),
            "Title": ("x" * 61, "The limit is 60"),
        }
        for field, (value, message) in cases.items():
            with self.subTest(field):
                self.write("wpip-0002.md", document("2", **{field: value}))
                self.assertProblem(message)

    def test_consensus_needs_activation(self):
        self.write("wpip-0002.md", document("2", Type="Consensus", Status="Accepted"))
        self.assertProblem('needs "Activation"')
        self.write("wpip-0002.md", document("2", Type="Consensus", Status="Accepted", Activation="block 100"))
        self.assertEqual(self.errors(), "")

    def test_replaced_needs_successor(self):
        self.write("wpip-0002.md", document("2", Status="Replaced"))
        self.assertProblem('needs "Replaced-By"')

    # Sections

    def test_each_section_is_required(self):
        for section in check.SECTIONS:
            with self.subTest(section):
                self.write("wpip-0002.md", document("2", drop=section))
                self.assertProblem(f'section "{section}" is missing')

    def test_section_with_only_a_comment_is_empty(self):
        self.write("wpip-0002.md", document("2", empty="Security Considerations"))
        self.assertProblem('"Security Considerations" is empty')

    # README table

    def test_table_must_match(self):
        self.write("wpip-0002.md", document("2"))
        report, _ = check.run(self.root)
        self.assertIn("table does not match", "\n".join(report.errors))

    # Links

    def test_local_links(self):
        self.write("page.md", "# Page\n\n## A heading, here\n")
        self.write("good.md", "[a](page.md) [b](page.md#a-heading-here) `[c](skip.md)`\n")
        self.assertEqual(self.errors(), "")
        self.write("bad.md", "[a](nothing.md) [b](page.md#nothing) [c](../outside.md)\n")
        found = self.errors()
        self.assertIn("broken link: nothing.md", found)
        self.assertIn("broken link: page.md#nothing", found)
        self.assertIn("link leaves the repository", found)

    def test_web_links(self):
        self.write("page.md", "[a](https://a.example/x) and https://b.example/y.\n")
        answers = {"https://a.example/x": ("broken", "HTTP 404"), "https://b.example/y": ("unsure", "HTTP 503")}
        check.run(self.root, write=True)
        with mock.patch.object(check, "fetch", answers.__getitem__):
            report, _ = check.run(self.root, web=True)
        self.assertEqual(report.errors, ["page.md: broken link: https://a.example/x (HTTP 404)"])
        self.assertEqual(len(report.warnings), 1)

    # Pull requests

    def commit(self):
        for args in (["add", "-A"], ["commit", "-qm", "test", "--allow-empty"]):
            identity = ["-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
            subprocess.run(["git", "-C", str(self.root), *identity, *args], check=True, capture_output=True)
        return check.git(self.root, "rev-parse", "HEAD").strip()

    def test_new_number_needs_label(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        base = self.commit()
        self.write("wpip-0002.md", document("2"))
        check.run(self.root, write=True)
        self.commit()
        self.assertProblem("only an editor can assign a number", base=base)
        self.assertEqual(self.errors(base=base, assigned=True), "")

    def test_numbered_file_cannot_be_deleted(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.write("wpip-0002.md", document("2"))
        check.run(self.root, write=True)
        base = self.commit()
        (self.root / "wpip-0002.md").unlink()
        check.run(self.root, write=True)
        self.commit()
        self.assertProblem("must not be deleted", base=base, assigned=True)


if __name__ == "__main__":
    unittest.main()
