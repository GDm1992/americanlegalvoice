"""Notify IndexNow when public canonical site URLs change."""
import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

HOST = "americanlegalvoice.com"
KEY = "82e26ab9ef7aab6e148e12c2a01a7ff1"
KEY_URL = f"https://{HOST}/{KEY}.txt"
ENDPOINT = "https://api.indexnow.org/indexnow"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def git(*args):
    return subprocess.check_output(["git", *args], text=True)


def sitemap(xml):
    return {
        u for element in ET.fromstring(xml).findall("s:url/s:loc", NS)
        if (u := (element.text or "").strip())
        and urllib.parse.urlsplit(u).scheme == "https"
        and urllib.parse.urlsplit(u).netloc == HOST
        and not urllib.parse.urlsplit(u).query
        and not urllib.parse.urlsplit(u).fragment
    }


def file_for_url(u):
    path = urllib.parse.urlsplit(u).path.lstrip("/")
    return path + "index.html" if not path or path.endswith("/") else path


def select_urls():
    current = sitemap(Path("sitemap.xml").read_text(encoding="utf-8"))
    before = os.environ.get("BEFORE_SHA", "")
    after = os.environ["AFTER_SHA"]
    if os.environ["EVENT_NAME"] == "workflow_dispatch" or not before or set(before) == {"0"}:
        return current
    if subprocess.run(["git", "cat-file", "-e", before], capture_output=True).returncode:
        raise RuntimeError("Previous revision unavailable; use manual submission if needed.")
    changed = set(git("diff", "--name-only", before, after).splitlines())
    # The initial setup publishes the verification key and submits the existing sitemap once.
    if f"{KEY}.txt" in changed:
        return current
    previous = sitemap(git("show", f"{before}:sitemap.xml"))
    return (current - previous) | (previous - current) | {
        u for u in current if file_for_url(u) in changed
    }


def wait_for_pages():
    if os.environ["EVENT_NAME"] == "workflow_dispatch":
        return
    repo = os.environ["GITHUB_REPOSITORY"]
    sha = os.environ["AFTER_SHA"]
    query = urllib.parse.urlencode({"head_sha": sha, "per_page": 100})
    url = f"https://api.github.com/repos/{repo}/actions/runs?{query}"
    for _ in range(30):
        req = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "ALV-IndexNow",
        })
        with urllib.request.urlopen(req, timeout=20) as res:
            runs = json.load(res)["workflow_runs"]
        pages = [r for r in runs if r["name"] == "pages build and deployment" and r["head_sha"] == sha]
        if any(r["conclusion"] == "success" for r in pages):
            print("GitHub Pages deployment succeeded.")
            return
        if pages and all(r["status"] == "completed" for r in pages):
            raise RuntimeError("Pages deployment did not succeed; skipping submission.")
        time.sleep(15)
    raise RuntimeError("Pages deployment not confirmed; use manual submission after publication.")


def wait_for_key():
    for _ in range(12):
        try:
            req = urllib.request.Request(KEY_URL, headers={"User-Agent": "ALV-IndexNow", "Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=15) as res:
                if res.status == 200 and res.read().decode("utf-8").strip() == KEY:
                    print("Public verification key confirmed.")
                    return
        except (OSError, UnicodeError):
            pass
        time.sleep(10)
    raise RuntimeError("Public verification key is not accessible; no URLs submitted.")


def main():
    urls = sorted(select_urls())
    if not urls:
        print("No canonical HTML pages changed. Nothing to submit.")
        return
    wait_for_pages()
    wait_for_key()
    for offset in range(0, len(urls), 10000):
        batch = urls[offset:offset + 10000]
        payload = json.dumps({"host": HOST, "key": KEY, "keyLocation": KEY_URL, "urlList": batch}).encode("utf-8")
        req = urllib.request.Request(ENDPOINT, data=payload, method="POST", headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "ALV-IndexNow",
        })
        with urllib.request.urlopen(req, timeout=30) as res:
            if res.status not in (200, 202):
                raise RuntimeError(f"Unexpected IndexNow response HTTP {res.status}")
            print(f"IndexNow HTTP {res.status}: {len(batch)} URLs received"
                  + (" (key validation pending)." if res.status == 202 else "."))


if __name__ == "__main__":
    main()
