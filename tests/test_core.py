from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from folio_md.core import build_archive, load_notes, parse_frontmatter


class FrontmatterTests(unittest.TestCase):
    def test_parses_supported_fields_and_keeps_body(self) -> None:
        source = '---\ntitle: "A note"\ndate: 2026-12-01\ntags: [python, "cli tools"]\ndescription: short preview\n---\n\nBody text.\n'
        metadata, body = parse_frontmatter(source)
        self.assertEqual(metadata["title"], "A note")
        self.assertEqual(metadata["date"], "2026-12-01")
        self.assertEqual(metadata["tags"], ["python", "cli tools"])
        self.assertEqual(metadata["description"], "short preview")
        self.assertEqual(body, "\nBody text.\n")

    def test_without_or_unclosed_frontmatter_is_unchanged(self) -> None:
        for source in ("# Title\ntext\n", "---\ntitle: unfinished\n"):
            metadata, body = parse_frontmatter(source)
            self.assertEqual(metadata, {})
            self.assertEqual(body, source)


class ArchiveBuildTests(unittest.TestCase):
    def test_builds_pages_search_assets_and_preserves_original_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "notes"
            (source / "nested").mkdir(parents=True)
            note_text = (
                '---\ntitle: "Hello, archive"\ntags: [python, journal]\n---\n'
                '# Hello\n\nA **bold** paragraph with a [link](https://example.com).\n'
                '\n<script>alert(1)</script>\n'
            )
            (source / "nested" / "hello.md").write_text(note_text, encoding="utf-8")
            output = root / "site"

            count = build_archive(source, output, "Test Archive")

            self.assertEqual(count, 1)
            index = (output / "index.html").read_text(encoding="utf-8")
            note_page = next((output / "notes").glob("*.html")).read_text(encoding="utf-8")
            self.assertIn("Test Archive", index)
            self.assertIn("data-search=", index)
            self.assertIn("python", index)
            self.assertIn("<h1>Hello</h1>", note_page)
            self.assertIn("<strong>bold</strong>", note_page)
            self.assertNotIn("<script>", note_page.lower())
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", note_page)
            self.assertIn("View original Markdown", note_page)
            self.assertIn("title: &quot;Hello, archive&quot;", note_page)
            self.assertTrue((output / "assets" / "styles.css").is_file())
            self.assertTrue((output / "assets" / "search.js").is_file())

    def test_nested_colliding_names_get_distinct_pages(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "notes"
            (source / "one").mkdir(parents=True)
            (source / "two").mkdir()
            (source / "one" / "same.md").write_text("# One", encoding="utf-8")
            (source / "two" / "same.md").write_text("# Two", encoding="utf-8")
            notes = load_notes(source)
            self.assertEqual(len(notes), 2)
            self.assertEqual(len({note.slug for note in notes}), 2)
            build_archive(source, root / "site")
            self.assertEqual(len(list((root / "site" / "notes").glob("*.html"))), 2)

    def test_rejects_same_source_and_output_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            (source / "a.md").write_text("# A", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "different"):
                build_archive(source, source)

    def test_reports_empty_input_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "No .md"):
                load_notes(Path(temporary))


if __name__ == "__main__":
    unittest.main()
