"""Bounded parser subprocess. Reads stdin, writes JSON; never evaluates document instructions."""

import io
import json
import os
import re
import resource
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree

EXTRACTION_VERSION = "anchored-extraction-v1"
MAX_EXPANDED = 50 * 1024 * 1024
MAX_TEXT = 2_000_000


class ExtractionError(ValueError):
    pass


def _poppler_command(name):
    """Prefer the host Poppler binary over an injected PATH shim.

    The desktop runtime may prepend a bundled binary built for a newer glibc;
    using the host executable keeps direct and sandboxed extraction consistent
    while retaining a PATH fallback for other deployments.
    """
    for candidate in (f"/usr/bin/{name}", f"/bin/{name}"):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return name


def extract(raw, extension):
    pages = None
    fragments = []
    if extension == "txt":
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ExtractionError("TEXT_ENCODING_UTF8_REQUIRED") from exc
        if "\x00" in text:
            raise ExtractionError("INVALID_TEXT")
        fragments = [(part, {"paragraph": n}) for n, part in enumerate(re.split(r"\n\s*\n", text), 1)]
    elif extension == "docx":
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                entries = archive.infolist()
                if len(entries) > 2000 or sum(i.file_size for i in entries) > MAX_EXPANDED:
                    raise ExtractionError("DOCX_EXPANSION_LIMIT")
                if any(i.flag_bits & 1 for i in entries) or any("vbaProject" in i.filename for i in entries):
                    raise ExtractionError("DOCX_ACTIVE_OR_ENCRYPTED_CONTENT")
                xml = archive.read("word/document.xml")
                if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
                    raise ExtractionError("DOCX_UNSAFE_XML")
                root = ElementTree.fromstring(xml)
                ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                section = ""
                for n, p in enumerate(root.findall(".//w:p", ns), 1):
                    text = "".join(t.text or "" for t in p.findall(".//w:t", ns))
                    style = p.find("./w:pPr/w:pStyle", ns)
                    if style is not None and "heading" in str(style.attrib).lower():
                        section = text[:200]
                    fragments.append((text, {"paragraph": n, "section": section}))
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as exc:
            raise ExtractionError("MALFORMED_DOCX") from exc
    elif extension == "pdf":
        with tempfile.TemporaryDirectory(prefix="khtn-extract-") as tmp:
            file = Path(tmp) / "input.pdf"
            file.write_bytes(raw)
            info = subprocess.run([_poppler_command("pdfinfo"), str(file)], capture_output=True, timeout=10)
            if info.returncode:
                raise ExtractionError("MALFORMED_OR_ENCRYPTED_PDF")
            match = re.search(rb"Pages:\s+(\d+)", info.stdout)
            pages = int(match[1]) if match else 0
            if not 1 <= pages <= 500:
                raise ExtractionError("PDF_PAGE_LIMIT")
            if re.search(rb"Encrypted:\s+yes", info.stdout):
                raise ExtractionError("ENCRYPTED_PDF")
            output = Path(tmp) / "text.txt"
            parsed = subprocess.run(
                [_poppler_command("pdftotext"), "-layout", "-enc", "UTF-8", str(file), str(output)],
                capture_output=True,
                timeout=35,
            )
            if parsed.returncode or not output.exists():
                raise ExtractionError("PDF_EXTRACTION_FAILED")
            if output.stat().st_size > MAX_TEXT:
                raise ExtractionError("EXTRACTED_TEXT_LIMIT")
            parts = output.read_text().split("\f")
            # Empty pages cannot be silently skipped: mixed scans also require OCR.
            for n in range(pages):
                text = parts[n] if n < len(parts) else ""
                if len(text.strip()) < 10:
                    raise ExtractionError("OCR_REQUIRED")
                fragments.append((text, {"pdf_page": n + 1, "printed_page": None}))
    else:
        raise ExtractionError("UNSUPPORTED_FILE_TYPE")
    if sum(len(t) for t, _ in fragments) > MAX_TEXT:
        raise ExtractionError("EXTRACTED_TEXT_LIMIT")
    passages = []
    for text, location in fragments:
        text = text.strip()
        if not text:
            continue
        # Stable offsets refer to normalized extracted fragment; no invented page numbers.
        for offset in range(0, len(text), 2000):
            part = text[offset : offset + 2000]
            passages.append(
                {"text": part, "location": {**location, "start": offset, "end": offset + len(part)}}
            )
    if not passages or sum(len(p["text"]) for p in passages) < 10:
        raise ExtractionError("EMPTY_DOCUMENT")
    return {"passages": passages, "page_count": pages, "extraction_version": EXTRACTION_VERSION}


def main():
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (40, 40))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_EXPANDED, MAX_EXPANDED))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    try:
        raw = sys.stdin.buffer.read(25 * 1024 * 1024 + 1)
        if len(raw) > 25 * 1024 * 1024:
            raise ExtractionError("FILE_TOO_LARGE")
        print(json.dumps(extract(raw, sys.argv[1]), ensure_ascii=False))
    except Exception as exc:
        print(
            json.dumps({"error_code": str(exc) if isinstance(exc, ExtractionError) else "EXTRACTION_FAILED"})
        )
        sys.exit(2)


if __name__ == "__main__":
    main()
