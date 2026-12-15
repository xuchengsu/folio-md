"""Core functions for building a static archive from Markdown notes."""

from __future__ import annotations

import csv
import hashlib
import html
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

import bleach
import markdown


_ALLOWED_TAGS = set(bleach.sanitizer.ALLOWED_TAGS) | {
    "p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre",
    "hr", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td",
    "del", "img",
}
_ALLOWED_ATTRIBUTES = {
    "a": ["href", "title"],
    "img": ["src", "alt", "title"],
    "code": ["class"],
    "pre": ["class"],
    "th": ["align"],
    "td": ["align"],
}
_ALLOWED_PROTOCOLS = {"http", "https", "mailto"}
_FRONTMATTER_FIELDS = {"title", "date", "tags", "description"}


@dataclass(frozen=True)
class Note:
    """A Markdown note and the metadata used to render it."""

    source_path: Path
    slug: str
    title: str
    date: str
    tags: tuple[str, ...]
    description: str
    body: str
    source_text: str
    rendered_html: str

    @property
    def search_text(self) -> str:
        return " ".join((self.title, self.date, " ".join(self.tags), self.description, self.body))


def _parse_scalar(value: str, *, allow_list: bool = False) -> str | list[str]:
    value = value.strip()
    if allow_list and value.startswith("[") and value.endswith("]"):
        try:
            return [item.strip().strip("\"'") for item in next(csv.reader([value[1:-1]], skipinitialspace=True)) if item.strip()]
        except (csv.Error, StopIteration):
            return []
    if allow_list and "," in value:
        try:
            return [item.strip().strip("\"'") for item in next(csv.reader([value], skipinitialspace=True)) if item.strip()]
        except (csv.Error, StopIteration):
            pass
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_frontmatter(source_text: str) -> tuple[dict[str, str | list[str]], str]:
    """Parse a small, dependency-free YAML-like front matter subset.

    Supported keys are title, date, tags and description. Unknown keys and
    malformed lines are ignored; the original source is retained separately.
    """
    lines = source_text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return {}, source_text

    closing_index = None
    for index in range(1, len(lines)):
        if lines[index].strip() in {"---", "..."}:
            closing_index = index
            break
    if closing_index is None:
        return {}, source_text

    metadata: dict[str, str | list[str]] = {}
    for line in lines[1:closing_index]:
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        if key in _FRONTMATTER_FIELDS:
            metadata[key] = _parse_scalar(value, allow_list=key == "tags")
    return metadata, "".join(lines[closing_index + 1 :])


def _slugify(relative_path: Path) -> str:
    raw = "-".join(relative_path.with_suffix("").parts)
    normalized = unicodedata.normalize("NFKC", raw).casefold()
    pieces: list[str] = []
    separator = False
    for character in normalized:
        if character.isalnum():
            pieces.append(character)
            separator = False
        elif not separator and pieces:
            pieces.append("-")
            separator = True
    slug = "".join(pieces).strip("-")
    return slug or "note"


def _render_markdown(body: str) -> str:
    rendered = markdown.markdown(
        body,
        extensions=["fenced_code", "tables", "sane_lists"],
        output_format="html",
    )
    return bleach.clean(
        rendered,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        protocols=_ALLOWED_PROTOCOLS,
        strip=True,
        strip_comments=True,
    )


def _plain_excerpt(text: str, limit: int = 220) -> str:
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        if paragraph and not paragraph.startswith(("#", "```", ">", "- ", "* ")):
            plain = re.sub(r"[`*_~]", "", paragraph)
            plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", plain)
            return plain[: limit - 1].rstrip() + ("…" if len(plain) > limit else "")
    return ""


def load_notes(source_dir: Path) -> list[Note]:
    """Load Markdown files recursively in a stable order."""
    source_dir = source_dir.expanduser().resolve()
    if not source_dir.is_dir():
        raise ValueError(f"Input folder does not exist or is not a folder: {source_dir}")

    paths = sorted(
        (path for path in source_dir.rglob("*") if path.is_file() and path.suffix.lower() in {".md", ".markdown"}),
        key=lambda path: path.relative_to(source_dir).as_posix().casefold(),
    )
    if not paths:
        raise ValueError(f"No .md or .markdown files found in: {source_dir}")

    notes: list[Note] = []
    used_slugs: set[str] = set()
    for path in paths:
        relative = path.relative_to(source_dir)
        source_text = path.read_text(encoding="utf-8")
        metadata, body = parse_frontmatter(source_text)
        title_value = metadata.get("title")
        title = str(title_value).strip() if isinstance(title_value, str) else ""
        if not title:
            title = path.stem.replace("_", " ").replace("-", " ").strip() or "Untitled note"
        date_value = metadata.get("date")
        date = str(date_value).strip() if isinstance(date_value, str) else ""
        description_value = metadata.get("description")
        description = str(description_value).strip() if isinstance(description_value, str) else ""
        tags_value = metadata.get("tags", [])
        raw_tags = tags_value if isinstance(tags_value, list) else [tags_value]
        tags = tuple(dict.fromkeys(tag.strip() for tag in raw_tags if tag.strip()))

        slug = _slugify(relative)
        if slug in used_slugs:
            suffix = hashlib.sha256(relative.as_posix().encode("utf-8")).hexdigest()[:8]
            slug = f"{slug}-{suffix}"
            while slug in used_slugs:
                suffix = hashlib.sha256((relative.as_posix() + suffix).encode("utf-8")).hexdigest()[:8]
                slug = f"{_slugify(relative)}-{suffix}"
        used_slugs.add(slug)
        notes.append(
            Note(
                source_path=relative,
                slug=slug,
                title=title,
                date=date,
                tags=tags,
                description=description,
                body=body,
                source_text=source_text,
                rendered_html=_render_markdown(body),
            )
        )
    return notes


def _tag_button(tag: str, *, note_page: bool = False) -> str:
    escaped = html.escape(tag, quote=True)
    href = f"../index.html?tag={quote(tag, safe='')}" if note_page else "#"
    return (
        f'<a class="tag-filter" href="{href}" data-tag="{escaped}" '
        f'aria-label="Filter by tag: {escaped}">{html.escape(tag)}</a>'
    )


def render_index(notes: list[Note], title: str) -> str:
    cards: list[str] = []
    for note in notes:
        filename = f"notes/{quote(note.slug, safe='-')}.html"
        summary = note.description or _plain_excerpt(note.body) or "Open this note to read the full text."
        tags = " ".join(_tag_button(tag) for tag in note.tags)
        search_data = html.escape(note.search_text, quote=True)
        tags_json = html.escape(json.dumps(note.tags, ensure_ascii=False), quote=True)
        date_html = f'<time>{html.escape(note.date)}</time>' if note.date else ""
        cards.append(
            f'<article class="note-card" data-search="{search_data}" data-tags="{tags_json}">'
            f'<h2><a href="{filename}">{html.escape(note.title)}</a></h2>'
            f'{date_html}<p class="summary">{html.escape(summary)}</p>'
            f'<div class="tags">{tags}</div></article>'
        )
    cards_html = "\n".join(cards)
    count_label = f"{len(notes)} note" + ("s" if len(notes) != 1 else "")
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="A searchable archive of Markdown notes.">
  <title>{html.escape(title)} · Folio MD</title>
  <link rel="stylesheet" href="assets/styles.css">
  <script src="assets/search.js" defer></script>
</head>
<body>
  <header class="site-header">
    <p class="eyebrow">Markdown archive</p>
    <h1>{html.escape(title)}</h1>
    <p class="subhead">A quiet, searchable home for your notes.</p>
  </header>
  <main class="container">
    <section class="tools" aria-label="Search and filters">
      <label for="search">Search notes</label>
      <input id="search" type="search" placeholder="Search titles, notes, and tags…" autocomplete="off">
      <div class="filter-row"><span id="note-count">{count_label}</span><button id="clear-tag" class="clear-tag" type="button" hidden>Clear tag filter</button></div>
      <p id="empty-state" class="empty-state" hidden>No notes match this search.</p>
    </section>
    <section id="note-list" class="note-list" aria-label="Notes">
      {cards_html}
    </section>
    <noscript><p>JavaScript is needed for in-page search and tag filtering. All notes remain available below.</p></noscript>
  </main>
  <footer class="site-footer">Built locally with <a href="https://github.com/">Folio MD</a>.</footer>
</body>
</html>
"""


def render_note(note: Note, archive_title: str) -> str:
    title = html.escape(note.title)
    display_date = f'<p class="note-date"><time>{html.escape(note.date)}</time></p>' if note.date else ""
    tags = " ".join(_tag_button(tag, note_page=True) for tag in note.tags)
    source = html.escape(note.source_text)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} · {html.escape(archive_title)}</title>
  <link rel="stylesheet" href="../assets/styles.css">
</head>
<body>
  <header class="note-header container">
    <a class="back-link" href="../index.html">← All notes</a>
    <p class="eyebrow">{html.escape(archive_title)}</p>
    <h1>{title}</h1>
    {display_date}
    <div class="tags">{tags}</div>
  </header>
  <main class="container note-content">
    <article>{note.rendered_html}</article>
    <details class="source-details">
      <summary>View original Markdown</summary>
      <pre><code>{source}</code></pre>
    </details>
  </main>
  <footer class="site-footer"><a href="../index.html">Back to the archive</a></footer>
</body>
</html>
"""


def build_archive(source_dir: Path, output_dir: Path, title: str = "My Notes") -> int:
    """Generate an archive and return the number of notes written."""
    source_dir = source_dir.expanduser().resolve()
    output_dir = output_dir.expanduser().resolve()
    if source_dir == output_dir:
        raise ValueError("Output folder must be different from the input folder.")

    notes = load_notes(source_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    notes_dir = output_dir / "notes"
    assets_dir = output_dir / "assets"
    notes_dir.mkdir(exist_ok=True)
    assets_dir.mkdir(exist_ok=True)

    (output_dir / "index.html").write_text(render_index(notes, title), encoding="utf-8")
    for note in notes:
        (notes_dir / f"{note.slug}.html").write_text(render_note(note, title), encoding="utf-8")

    package_dir = Path(__file__).parent
    for asset_name in ("styles.css", "search.js"):
        (assets_dir / asset_name).write_bytes((package_dir / "assets" / asset_name).read_bytes())
    return len(notes)
