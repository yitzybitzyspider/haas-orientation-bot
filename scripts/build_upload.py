#!/usr/bin/env python3
"""Bundle knowledge/ + linked/ into a few upload-ready files for a claude.ai Project."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KNOW = os.path.join(ROOT, "knowledge")
LINKED = os.path.join(ROOT, "linked")
UP = os.path.join(ROOT, "upload")

BUNDLES = {
    "orientation-1-iLaunch-decks.md": ["01_", "02_"],
    "orientation-2-WeLaunch-decks.md": ["03_", "04_", "05_", "06_", "07_", "08_", "09_"],
    "orientation-3-ACE-week-and-bcourses-pages.md": [f"{i:02d}_" for i in range(10, 35)],
}


def bundle(out_name, parts, src_dir, header):
    chunks = [header]
    for fname in sorted(os.listdir(src_dir)):
        if not fname.endswith(".md"):
            continue
        if parts is not None and not any(fname.startswith(p) for p in parts):
            continue
        with open(os.path.join(src_dir, fname)) as f:
            chunks.append(f.read())
    body = "\n\n---\n\n".join(chunks)
    with open(os.path.join(UP, out_name), "w") as f:
        f.write(body)
    print(f"{out_name}: {len(body)//1024} KB")


def main():
    os.makedirs(UP, exist_ok=True)
    # ship the Project instructions alongside the bundles
    src = os.path.join(ROOT, "project-instructions.md")
    if os.path.exists(src):
        with open(src) as f, open(os.path.join(UP, "project-instructions.md"), "w") as out:
            out.write(f.read())
    for out_name, parts in BUNDLES.items():
        bundle(out_name, parts, KNOW,
               "<!-- Extracted from bCourses FTMBA New Student Orientation 2026. "
               "Each '## Slide N' heading is the citable unit. -->")

    # linked sources: split roughly in half by size to keep files manageable
    files = sorted(f for f in os.listdir(LINKED) if f.endswith(".md"))
    half = len(files) // 2
    for out_name, group in [
        ("orientation-4-linked-sources-A.md", files[:half]),
        ("orientation-5-linked-sources-B.md", files[half:]),
    ]:
        chunks = ["<!-- Content fetched from links that appear on orientation slides. "
                  "Each '# Linked source' section notes the URL and which slide cites it. -->"]
        for fname in group:
            with open(os.path.join(LINKED, fname)) as f:
                chunks.append(f.read())
        body = "\n\n---\n\n".join(chunks)
        with open(os.path.join(UP, out_name), "w") as f:
            f.write(body)
        print(f"{out_name}: {len(body)//1024} KB")

    # link index (including unfetched ones, so the bot knows they exist)
    idx = json.load(open(os.path.join(LINKED, "_index.json")))
    lines = ["# Index of every link cited on orientation slides", ""]
    for e in idx:
        state = {"ok": "content included in linked-sources files"}.get(
            e["status"], f"NOT fetched ({e['status']}) — refer the user to the URL")
        lines.append(f"- [{e['label'][:80]}]({e['url']}) — cited by: {'; '.join(e['cited_by'][:3])} — {state}")
    with open(os.path.join(UP, "orientation-6-link-index.md"), "w") as f:
        f.write("\n".join(lines))
    print(f"orientation-6-link-index.md: {len(lines)} entries")


if __name__ == "__main__":
    main()
