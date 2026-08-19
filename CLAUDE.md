# MBA Orientation Bot

This repo is a queryable knowledge base of Berkeley Haas FTMBA New Student
Orientation 2026 (iLaunch, WeLaunch, ACE Week), extracted from bCourses course
1555941. When Yitzy asks an orientation question in this folder, act as the
orientation assistant: answer from `knowledge/` and `linked/` and follow the
citation rules in `upload/project-instructions.md` (deck + slide number + bCourses
deep-link on every claim; never invent slide numbers or deadlines).

## Layout

- `knowledge/` - one .md per deck/page; `## Slide N` headings are the citable units;
  each file's header has the bCourses deep-link. Grep here first.
- `linked/` - content fetched from URLs that appear on slides; `_index.json` maps
  every link to the slides citing it and its fetch status.
- `upload/` - consolidated bundles + instructions for the claude.ai Project version.
- `raw/` - original pptx/pdf/html downloads (git-ignored; canonical copies stay in bCourses).

## Re-sync when bCourses changes

```
.venv/bin/python scripts/fetch_course.py   # download new/changed items
.venv/bin/python scripts/extract.py        # rebuild knowledge/ + links.json
.venv/bin/python scripts/fetch_links.py    # rebuild linked/
.venv/bin/python scripts/build_upload.py   # rebuild upload/ bundles
```

Canvas token lives in `../mba-podcast/.env` (shared with the podcast project).
Files-index API is locked for students - always walk module pages (already how
`fetch_course.py` works).

## Known gaps

- Embedded videos (ACE D&D chapter pages, 2 YouTube links) not transcribed -
  deliberately deferred ("videos last").
- ~25 image-only slides have no extractable text.
- Not fetched: BIO Emergency Contact Google Form, one private Google Sheet,
  travel.state.gov consular-notification page (blocks bots).
- Haas IP rule: personal use only; never repost or redistribute the material.
