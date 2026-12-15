---
title: A tiny Python check
date: 2026-12-06
description: A short example note with a fenced code block.
tags: [python, tools]
---

# A tiny Python check

A small command-line tool is easier to maintain when its interface stays predictable.

```python
from pathlib import Path

notes = list(Path("notes").glob("*.md"))
print(f"Found {len(notes)} notes")
```

Keep the useful command close to the explanation so it is easy to find with search.
