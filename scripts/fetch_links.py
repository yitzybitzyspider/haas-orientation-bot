#!/usr/bin/env python3
"""Fetch the content behind every external link cited on a slide.

Each fetched link becomes linked/<NN>_<slug>.md, headed by the URL and the exact
slides that cite it. bCourses links use the Canvas token; public pages use plain
HTTP. Videos (YouTube/Kaltura) are recorded but not transcribed in this pass.
"""
import io
import json
import os
import re
from urllib.parse import urlparse

import fitz
import requests
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINKED = os.path.join(ROOT, "linked")
MAX_CHARS = 20000

_candidates = [
    os.path.join(ROOT, ".env"),
    os.path.join(os.path.dirname(ROOT), "mba-podcast", ".env"),
]
ENV_PATH = next(p for p in _candidates if os.path.exists(p))
env = dict(
    line.strip().split("=", 1)
    for line in open(ENV_PATH)
    if "=" in line and not line.startswith("#")
)

canvas = requests.Session()
canvas.headers["Authorization"] = f"Bearer {env['CANVAS_TOKEN']}"
web = requests.Session()
web.headers["User-Agent"] = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

VIDEO_HOSTS = ("youtube.com", "youtu.be", "kaltura.com")
SKIP_HOSTS = ("forms.gle", "docs.google.com/forms", "mx.technolutions.net")


def slug(text):
    return re.sub(r"[^A-Za-z0-9-]+", "-", text).strip("-").lower()[:50] or "link"


def html_to_text(content):
    soup = BeautifulSoup(content, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    title = soup.title.get_text(strip=True) if soup.title else ""
    main = soup.find("main") or soup.find(id="content") or soup.body or soup
    text = re.sub(r"\n{3,}", "\n\n", main.get_text("\n")).strip()
    return title, text


def pdf_to_text(data):
    doc = fitz.open(stream=data, filetype="pdf")
    text = "\n\n".join(f"[page {i}]\n{p.get_text().strip()}" for i, p in enumerate(doc, 1))
    doc.close()
    return text


def pptx_to_text(data):
    from pptx import Presentation
    prs = Presentation(io.BytesIO(data))
    parts = []
    for n, slide in enumerate(prs.slides, 1):
        texts = [sh.text_frame.text.strip() for sh in slide.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
        if texts:
            parts.append(f"[slide {n}]\n" + "\n".join(texts))
    return "\n\n".join(parts)


def docx_to_text(data):
    import docx
    d = docx.Document(io.BytesIO(data))
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for t in d.tables:
        for row in t.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def xlsx_to_text(data):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    parts = []
    for ws in wb.worksheets:
        parts.append(f"[sheet: {ws.title}]")
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) for c in row if c is not None and str(c).strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def google_rewrite(url):
    """Public Google Docs/Sheets/Drive links -> direct export URLs."""
    m = re.search(r"docs\.google\.com/document/d/([\w-]+)", url)
    if m:
        return f"https://docs.google.com/document/d/{m.group(1)}/export?format=txt"
    m = re.search(r"docs\.google\.com/spreadsheets/d/([\w-]+)", url)
    if m:
        return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv"
    m = re.search(r"drive\.google\.com/file/d/([\w-]+)", url)
    if m:
        return f"https://drive.google.com/uc?export=download&id={m.group(1)}"
    return url


def fetch(url):
    """Return (status, title, text). status: ok|video|skipped|error:<why>"""
    url = google_rewrite(url)
    host_path = urlparse(url).netloc + urlparse(url).path
    if any(h in url for h in VIDEO_HOSTS):
        return "video", "", ""
    if any(h in host_path or h in url for h in SKIP_HOSTS):
        return "skipped", "", ""
    sess = canvas if "bcourses.berkeley.edu" in url else web
    try:
        r = sess.get(url, timeout=20, allow_redirects=True)
        if r.status_code != 200:
            return f"error:http {r.status_code}", "", ""
        ctype = r.headers.get("content-type", "")
        if "pdf" in ctype:
            return "ok", os.path.basename(urlparse(url).path), pdf_to_text(r.content)
        if "presentationml" in ctype:
            return "ok", "", pptx_to_text(r.content)
        if "wordprocessingml" in ctype:
            return "ok", "", docx_to_text(r.content)
        if "spreadsheetml" in ctype:
            return "ok", "", xlsx_to_text(r.content)
        if "text/plain" in ctype or "text/csv" in ctype:
            return "ok", "", r.text
        if "html" in ctype:
            title, text = html_to_text(r.text)
            if "bcourses.berkeley.edu/login" in r.url:
                return "error:auth wall", "", ""
            return "ok", title, text
        return f"error:unhandled type {ctype.split(';')[0]}", "", ""
    except requests.RequestException as e:
        return f"error:{type(e).__name__}", "", ""


def main():
    os.makedirs(LINKED, exist_ok=True)
    links = json.load(open(os.path.join(ROOT, "links.json")))

    # merge in QR-code destinations (scripts/decode_qr.py output)
    qr_path = os.path.join(ROOT, "qr_codes.json")
    if os.path.exists(qr_path):
        manifest = json.load(open(os.path.join(ROOT, "raw", "manifest.json")))
        title_by_file = {e.get("file"): e["title"] for e in manifest}
        have = {l["url"] for l in links}
        by_url = {}
        for fname, hits in json.load(open(qr_path)).items():
            for n, url in hits:
                url = url if url.startswith("http") else "https://" + url
                if url in have:
                    continue
                cite = f"{title_by_file.get(fname, fname)} — slide {n} (QR code)"
                by_url.setdefault(url, {"url": url, "label": "(QR code on slide)", "cited_by": []})
                by_url[url]["cited_by"].append(cite)
        links += list(by_url.values())
        print(f"merged {len(by_url)} QR-code destinations")

    # manually curated second-hop links (referenced by pages the slides link to)
    extra_path = os.path.join(ROOT, "extra_links.json")
    if os.path.exists(extra_path):
        have = {l["url"] for l in links}
        extra = [e for e in json.load(open(extra_path)) if e["url"] not in have]
        links += extra
        print(f"merged {len(extra)} extra second-hop links")
    # incremental: reuse results from the previous run unless the file vanished
    prev_path = os.path.join(LINKED, "_index.json")
    prev = {}
    if os.path.exists(prev_path):
        for e in json.load(open(prev_path)):
            ok_file = e.get("file") and os.path.exists(os.path.join(LINKED, e["file"]))
            if e["status"] != "ok" or ok_file:
                prev[e["url"]] = e

    index = []
    for i, lk in enumerate(links, 1):
        url = lk["url"]
        cached = prev.get(url)
        if cached is not None:
            index.append({**cached, "cited_by": lk["cited_by"]})
            continue
        # bCourses file links: hit the API for a direct download instead of the web UI
        m = re.search(r"bcourses\.berkeley\.edu/courses/(\d+)/files/(\d+)", url)
        if m:
            r = canvas.get(f"https://bcourses.berkeley.edu/api/v1/courses/{m.group(1)}/files/{m.group(2)}")
            if r.status_code == 200:
                meta = r.json()
                url = meta["url"]
                lk.setdefault("label", meta["display_name"])
        status, title, text = fetch(url)
        entry = {**lk, "status": status}
        if status == "ok" and text.strip():
            fname = f"{i:03d}_{slug(lk['label'] or title)}.md"
            with open(os.path.join(LINKED, fname), "w") as f:
                f.write(
                    f"# Linked source: {title or lk['label']}\n"
                    f"- URL: {lk['url']}\n"
                    f"- Cited by: {'; '.join(lk['cited_by'])}\n\n"
                    + text[:MAX_CHARS]
                    + ("\n\n[truncated]" if len(text) > MAX_CHARS else "")
                )
            entry["file"] = fname
        print(f"[{status}] {lk['url'][:90]}")
        index.append(entry)
    with open(os.path.join(ROOT, "linked", "_index.json"), "w") as f:
        json.dump(index, f, indent=2)
    ok = sum(1 for e in index if e["status"] == "ok")
    vid = sum(1 for e in index if e["status"] == "video")
    err = sum(1 for e in index if e["status"].startswith("error"))
    print(f"\n{ok} fetched, {vid} videos deferred, {err} errors, of {len(index)} links")


if __name__ == "__main__":
    main()
