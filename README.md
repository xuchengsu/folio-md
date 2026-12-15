# Folio MD

A small, dependency-light Python CLI that turns a folder of Markdown notes into a searchable static HTML archive. The generated site works locally or on any static file host; no account, server, or build service is required.

## What it does

- Finds `.md` and `.markdown` files recursively.
- Builds a home page with browser-side full-text search and tag filtering.
- Creates a separate page for each note, with headings, lists, tables, fenced code, and links rendered from Markdown.
- Keeps the complete original Markdown—including front matter—in a collapsible source section on each note page.
- Sanitizes rendered HTML and restricts link/image protocols to `http`, `https`, and `mailto`.
- Copies a small stylesheet and search script into the output, so the archive has no runtime dependencies.

## Quick start

Requires Python 3.10 or later.

```bash
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\\Scripts\\activate
python -m pip install -e .
folio-md build examples/notes --output site --title "Field Notes"
```

Open `site/index.html` in a browser. To build from a different folder, replace `examples/notes` with its path. The output folder is created when needed; generated files with matching names are overwritten, while unrelated files in that folder are left alone.

You can also run the CLI without installing its command entry point:

```bash
PYTHONPATH=src python -m folio_md.cli build examples/notes -o site --title "Field Notes"
```

## Note format

Front matter is optional. The supported fields are `title`, `date`, `description`, and `tags`:

```markdown
---
title: A useful note
date: 2026-12-01
description: A short preview shown on the archive page.
tags: [python, notes]
---

# The note itself

Write ordinary Markdown here. Tags can also be written as `tags: python, notes`.
```

Without a title, Folio MD uses the filename. Files in nested folders get distinct archive URLs. Notes without a description use a short excerpt from the first prose paragraph.

## Development

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

The examples in `examples/notes/` are the runnable sample collection. The test suite covers front matter, nested and colliding filenames, safe HTML rendering, source preservation, and generated assets.

## Current boundaries

Folio MD is intentionally a small archive builder rather than a full publishing system. It does not copy local attachments or rewrite relative links, and it does not delete old generated pages when a note is removed. Use a dedicated output folder for each archive build. All generation happens on the machine running the command.

## License

MIT. See [LICENSE](LICENSE).
