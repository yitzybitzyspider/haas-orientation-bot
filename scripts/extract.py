#!/usr/bin/env python3
"""Extract slide-level text + hyperlinks from downloaded orientation material.

Produces knowledge/<NN>_<name>.md with one section per slide/page (citable),
and links.json listing every external URL with the exact slide it appears on.
"""
import json
import os
import re

import fitz  # PyMuPDF
from bs4 import BeautifulSoup
from pptx import Presentation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw")
KNOW = os.path.join(ROOT, "knowledge")

SKIP_LINK_PREFIXES = ("mailto:", "tel:", "#", "ppt/", "../")


def clean(text):
    text = re.sub(r"[ \t\xa0]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def is_external(url):
    return url and url.startswith("http")


BARE_URL_RE = re.compile(
    r"(?:https?://|www\.)[^\s)\"'\]]+|\b[a-z0-9.-]+\.(?:edu|gov|org|com)/[^\s)\"'\]]+"
)


def bare_urls(text, already):
    """URLs mentioned as plain text on a slide (not embedded hyperlinks)."""
    found = []
    for m in BARE_URL_RE.findall(text):
        url = m.rstrip(".,;:")
        if not url.startswith("http"):
            url = "https://" + url
        if url not in already and "bcourses.berkeley.edu" not in url:
            found.append(("(mentioned in slide text)", url))
    return found


def pptx_slide_parts(slide):
    texts, links = [], []

    def walk_shapes(shapes):
        for sh in shapes:
            if sh.shape_type == 6 and hasattr(sh, "shapes"):  # group
                walk_shapes(sh.shapes)
                continue
            if sh.has_text_frame:
                for para in sh.text_frame.paragraphs:
                    line = ""
                    for run in para.runs:
                        line += run.text
                        addr = run.hyperlink.address if run.hyperlink else None
                        if addr:
                            links.append((run.text.strip() or addr, addr))
                    if line.strip():
                        texts.append(line.strip())
            if getattr(sh, "has_table", False) and sh.has_table:
                for row in sh.table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        texts.append(" | ".join(cells))
            try:
                addr = sh.click_action.hyperlink.address
                if addr:
                    links.append((getattr(sh, "name", "shape"), addr))
            except (KeyError, AttributeError):
                pass

    walk_shapes(slide.shapes)
    notes = ""
    if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
        notes = slide.notes_slide.notes_text_frame.text.strip()
    return texts, notes, links


def extract_pptx(path):
    prs = Presentation(path)
    units = []
    for n, slide in enumerate(prs.slides, 1):
        texts, notes, links = pptx_slide_parts(slide)
        units.append({"n": n, "text": clean("\n".join(texts)), "notes": clean(notes), "links": links})
    return units


def extract_pdf(path):
    doc = fitz.open(path)
    units = []
    for n, page in enumerate(doc, 1):
        links = []
        for lk in page.get_links():
            uri = lk.get("uri")
            if uri and not uri.startswith(SKIP_LINK_PREFIXES):
                links.append((uri, uri))
        units.append({"n": n, "text": clean(page.get_text()), "notes": "", "links": links})
    doc.close()
    return units


def extract_html(path):
    with open(path) as f:
        soup = BeautifulSoup(f.read(), "html.parser")
    links = []
    for a in soup.find_all("a", href=True):
        if not a["href"].startswith(SKIP_LINK_PREFIXES):
            links.append((a.get_text(strip=True) or a["href"], a["href"]))
    videos = [
        (ifr.get("title") or "embedded video", ifr["src"])
        for ifr in soup.find_all("iframe", src=True)
    ]
    return [{"n": 1, "text": clean(soup.get_text("\n")), "notes": "", "links": links, "videos": videos}]


def main():
    os.makedirs(KNOW, exist_ok=True)
    manifest = json.load(open(os.path.join(RAW, "manifest.json")))
    all_links = []
    for idx, entry in enumerate(manifest, 1):
        fname = entry.get("file")
        if not fname:
            continue
        path = os.path.join(RAW, fname)
        ext = os.path.splitext(fname)[1].lower()
        if ext == ".pptx":
            units, unit_word = extract_pptx(path), "Slide"
        elif ext == ".pdf":
            units, unit_word = extract_pdf(path), "Slide"  # decks exported as PDF
        elif ext == ".html":
            units, unit_word = extract_html(path), "Page"
        else:
            continue

        title = entry["title"]
        out = [
            f"# {title}",
            f"- Module: {entry['module']}",
            f"- bCourses: {entry['bcourses_url']}",
            f"- Source file: {fname} ({len(units)} {unit_word.lower()}s)",
            "",
        ]
        empty = 0
        for u in units:
            u["links"] = list(u["links"]) + bare_urls(
                u["text"] + "\n" + u["notes"], {url for _, url in u["links"]}
            )
            has_content = u["text"] or u["notes"] or u["links"] or u.get("videos")
            if len(units) > 1:
                out.append(f"## {unit_word} {u['n']}")
            if not has_content:
                out.append("(no extractable text — image-only slide)")
                empty += 1
            if u["text"]:
                out.append(u["text"])
            if u["notes"]:
                out.append(f"**Speaker notes:** {u['notes']}")
            for label, url in u["links"]:
                out.append(f"- Link: [{label}]({url})")
                if is_external(url):
                    all_links.append({"url": url, "label": label, "source": title, "unit": f"{unit_word.lower()} {u['n']}"})
            for label, url in u.get("videos", []):
                out.append(f"- Embedded video (not yet transcribed): {label}")
            out.append("")
        stem = f"{idx:02d}_{os.path.splitext(fname)[0]}"[:60]
        with open(os.path.join(KNOW, stem + ".md"), "w") as f:
            f.write("\n".join(out))
        note = f", {empty} image-only" if empty else ""
        print(f"{stem}.md: {len(units)} {unit_word.lower()}s{note}, {sum(len(u['links']) for u in units)} links")

    # dedupe links by URL, keeping every citation location
    by_url = {}
    for lk in all_links:
        by_url.setdefault(lk["url"], {"url": lk["url"], "label": lk["label"], "cited_by": []})
        by_url[lk["url"]]["cited_by"].append(f"{lk['source']} — {lk['unit']}")
    with open(os.path.join(ROOT, "links.json"), "w") as f:
        json.dump(list(by_url.values()), f, indent=2)
    print(f"\n{len(by_url)} unique external links -> links.json")


if __name__ == "__main__":
    main()
