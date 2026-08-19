#!/usr/bin/env python3
"""Download all module items (files + pages) from the FTMBA Orientation bCourses course.

Walks module pages (Files index API is locked for students). Saves originals to raw/
and a manifest.json mapping each item to its module, type, and local path.
"""
import json
import os
import re
import sys

import requests

COURSE_ID = 1555941
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw")

# token: repo-local .env first, else Yitzy's original in the sibling mba-podcast repo
_candidates = [
    os.path.join(ROOT, ".env"),
    os.path.join(os.path.dirname(ROOT), "mba-podcast", ".env"),
]
ENV_PATH = next((p for p in _candidates if os.path.exists(p)), None)
if ENV_PATH is None:
    sys.exit("No .env found. Copy .env.example to .env and add your bCourses token.")
env = {}
with open(ENV_PATH) as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k] = v

BASE = env["CANVAS_BASE_URL"].rstrip("/")
S = requests.Session()
S.headers["Authorization"] = f"Bearer {env['CANVAS_TOKEN']}"


def slug(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_")


def get_all(url, **params):
    out = []
    params.setdefault("per_page", 100)
    while url:
        r = S.get(url, params=params)
        r.raise_for_status()
        out.extend(r.json())
        url = r.links.get("next", {}).get("url")
        params = {}
    return out


def main():
    os.makedirs(RAW, exist_ok=True)
    modules = get_all(f"{BASE}/api/v1/courses/{COURSE_ID}/modules", include=["items"])
    manifest = []
    for m in modules:
        for item in m.get("items", []):
            entry = {
                "module": m["name"].strip(),
                "type": item["type"],
                "title": item["title"].strip(),
                "bcourses_url": item.get("html_url"),
            }
            if item["type"] == "File":
                r = S.get(item["url"])  # file metadata endpoint
                r.raise_for_status()
                meta = r.json()
                fname = slug(meta["display_name"])
                path = os.path.join(RAW, fname)
                if not os.path.exists(path):
                    fr = S.get(meta["url"], stream=True)  # actual download URL
                    fr.raise_for_status()
                    with open(path, "wb") as f:
                        for chunk in fr.iter_content(1 << 16):
                            f.write(chunk)
                entry["file"] = fname
                entry["size"] = meta.get("size")
                print(f"file: {fname} ({meta.get('size', 0) // 1024} KB)")
            elif item["type"] == "Page":
                r = S.get(f"{BASE}/api/v1/courses/{COURSE_ID}/pages/{item['page_url']}")
                r.raise_for_status()
                page = r.json()
                fname = slug(item["title"]) + ".html"
                with open(os.path.join(RAW, fname), "w") as f:
                    f.write(page.get("body") or "")
                entry["file"] = fname
                print(f"page: {fname}")
            manifest.append(entry)
    with open(os.path.join(RAW, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n{len(manifest)} items saved to raw/")


if __name__ == "__main__":
    main()
