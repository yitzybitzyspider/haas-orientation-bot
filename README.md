# Haas FTMBA Orientation Bot

Turn the FTMBA New Student Orientation bCourses course into a personal AI
assistant that answers questions **with slide-level citations** - "(WeLaunch
Day 1, slide 47)" - and links back to the original material on bCourses.

It extracts every orientation deck and page, follows every link that appears on
slides (including **QR codes**, which it decodes), pulls the Haas registration/
tech pages one hop beyond, and bundles everything into files you drop into a
[claude.ai](https://claude.ai) Project.

**Important:** this repo contains only the pipeline - no course content. You
pull the content yourself with your own bCourses access, and your copy is for
your personal use only. Do not share the generated files or your Project with
others (Haas IP policy: course materials must not be reposted); share this repo
instead and let people build their own.

## Setup (~10 minutes)

You need: Python 3.9+, and a claude.ai account for the chatbot itself.

**1. Get a bCourses access token** (this is personal - never share it):
bCourses → Account → Settings → scroll to **Approved Integrations** →
**+ New Access Token** → purpose "orientation bot", no expiry (or your choice)
→ copy the token string.

**2. Configure:**

```bash
git clone <this-repo-url> && cd mba-orientation-bot
cp .env.example .env   # then paste your token into .env
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

**3. Build the knowledge base** (runs in a few minutes):

```bash
.venv/bin/python scripts/fetch_course.py   # download decks + pages from bCourses
.venv/bin/python scripts/extract.py        # slide-level text + all links
.venv/bin/python scripts/decode_qr.py      # decode QR codes on slides
.venv/bin/python scripts/fetch_links.py    # fetch content behind every link
.venv/bin/python scripts/build_upload.py   # bundle into upload/ files
```

**4. Create the chatbot:** on claude.ai, make a new **Project** (e.g. "Haas
Orientation"), upload the six `orientation-*.md` files from `upload/`, and paste
`upload/project-instructions.md` into the Project's custom instructions. Done -
ask it anything from orientation, on web or phone.

**Re-sync** whenever new material is posted: rerun the five scripts (they're
incremental) and re-upload the changed bundles.

## What it covers / known gaps

Covers: both iLaunch decks (slide text + speaker notes), all WeLaunch PDFs, ACE
Week pages, non-module pages (live-session materials, simulation links), ~150
linked sources cited on slides, 31 QR-code destinations, and the Haas
registration/enrollment, OLR, tech-solutions, and international-student pages.

Gaps: embedded videos aren't transcribed; ~25 slides are image-only; OLR's
interior is behind CalNet login; Google Forms are links, not content.

## Optional: local dev chat UI

`ui/` has a small local chat page (`python3 ui/server.py`, then open
localhost:8765). It's a demo harness that needs an attending Claude Code
session or your own backend - the claude.ai Project above is the primary way
to use the bot.
