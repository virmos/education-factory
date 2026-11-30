"""Acquire a small, provenance-first bundle from Vietnam's VOER OER site.

The site publishes a CC BY 3.0 default notice, but individual exceptions and
subject quality still require review.  This command records raw HTML and
extracted text hashes; it does not mark the material as acceptance-eligible or
invent curriculum alignment.
"""

import argparse
import hashlib
import html
import json
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


LICENSE_PHRASE = re.compile(r"creative\s+commons\s+attribution\s+3\.0", re.I)
DEFAULT_URLS = [
    "https://www.voer.edu.vn/m/phuong-phap-khoa-hoc/a76a4812",
    "https://www.voer.edu.vn/m/phoi-hop-nhieu-cach-bieu-dien-tri-thuc/36da88e9",
    "https://www.voer.edu.vn/m/khong-khi/1f970f6d",
    "https://www.voer.edu.vn/m/doi-don-vi-ap-suat-bar-psi-kpa-mpa-kgcm2/0fab262e",
    "https://www.voer.edu.vn/m/mon-khoa-hoc/907d4933",
    "https://www.voer.edu.vn/m/ong-to-cua-nganh-vi-sinh-vat-hoc/7a0f69a0",
]


class _ContentParser(HTMLParser):
    """Extract title and visible text inside VOER's rich-content block."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.content_parts = []
        self._title_depth = 0
        self._content_depth = 0
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set((attrs.get("class") or "").split())
        if tag == "h1" and "text-white" in classes:
            self._title_depth = 1
        elif self._title_depth:
            self._title_depth += 1
        if "rich-content" in classes:
            self._content_depth = 1
        elif self._content_depth:
            self._content_depth += 1
        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1

    def handle_endtag(self, tag):
        if self._title_depth:
            self._title_depth -= 1
        if self._content_depth:
            self._content_depth -= 1
        if tag in {"script", "style", "noscript"} and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if self._skip_depth:
            return
        value = " ".join(data.split())
        if not value:
            return
        if self._title_depth:
            self.title_parts.append(value)
        if self._content_depth:
            self.content_parts.append(value)


def _slug(url):
    return re.sub(r"[^a-z0-9]+", "-", url.casefold()).strip("-")[-100:]


def _fetch(url, attempts=3):
    error = None
    for attempt in range(attempts):
        try:
            request = Request(url, headers={"User-Agent": "khtn-evidence-assistant/voer-intake"})
            with urlopen(request, timeout=30) as response:
                body = response.read()
                charset = response.headers.get_content_charset() or "utf-8"
                return response.status, response.headers.get_content_type(), body.decode(charset, "replace")
        except (HTTPError, URLError, TimeoutError) as exc:
            error = exc
            if attempt + 1 < attempts:
                time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {error}")


def acquire(args):
    urls = args.url or DEFAULT_URLS
    retrieved_at = datetime.now(timezone.utc).isoformat()
    args.cache.mkdir(parents=True, exist_ok=True)
    pages = []
    errors = []
    for url in urls:
        try:
            status, content_type, source = _fetch(url)
        except RuntimeError as exc:
            errors.append({"url": url, "error": str(exc)})
            continue
        parser = _ContentParser()
        parser.feed(source)
        title = " ".join(parser.title_parts).strip() or url.rsplit("/", 1)[-1]
        text = " ".join(parser.content_parts).strip()
        if status != 200 or "html" not in content_type or not text:
            errors.append({"url": url, "error": "unexpected VOER response"})
            continue
        license_found = bool(LICENSE_PHRASE.search(source))
        if not license_found:
            errors.append({"url": url, "error": "VOER CC BY notice missing"})
            continue
        slug = _slug(url)
        html_path = args.cache / f"{slug}.html"
        text_path = args.cache / f"{slug}.txt"
        html_path.write_text(source, encoding="utf-8")
        text_path.write_text(html.unescape(text) + "\n", encoding="utf-8")
        pages.append(
            {
                "id": f"voer-{hashlib.sha256(url.encode()).hexdigest()[:16]}",
                "publisher": "Vietnam Open Educational Resources (VOER)",
                "title": title,
                "url": url,
                "retrieved_at_utc": retrieved_at,
                "license": "CC BY 3.0 site default; page exceptions require review",
                "license_url": "https://creativecommons.org/licenses/by/3.0/",
                "license_notice_found": license_found,
                "training_status": "CANDIDATE_PENDING_PAGE_EXCEPTION_AND_SUBJECT_REVIEW",
                "redistribution_status": "PENDING_LEGAL_REVIEW",
                "http_status": status,
                "content_type": content_type,
                "html_path": str(html_path),
                "text_path": str(text_path),
                "html_sha256": hashlib.sha256(source.encode()).hexdigest(),
                "text_sha256": hashlib.sha256((html.unescape(text) + "\n").encode()).hexdigest(),
                "text_characters": len(text),
            }
        )
    manifest = {
        "schema_version": 1,
        "id": args.id,
        "created_at_utc": retrieved_at,
        "purpose": "Open-licensed Vietnamese scientific reference candidates for retrieval-prototype review.",
        "pages": pages,
        "errors": errors,
        "limitations": [
            "VOER's default CC BY notice does not prove every page has no exception.",
            "Pages are scientific references, not authentic teacher observations or curriculum approval.",
            "No generated scenario or learner record is included in this bundle.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"id": args.id, "pages": len(pages), "errors": len(errors), "status": "CANDIDATE_PENDING_REVIEW"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", default="voer-oer-candidate-v1-20260906")
    parser.add_argument("--url", action="append")
    acquire(parser.parse_args())
