import io
import zipfile
import pytest
from khtn.library.extraction import extract, ExtractionError


def docx(xml):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("word/document.xml", xml)
    return out.getvalue()


def test_docx_stable_heading_and_paragraph_anchors():
    raw = docx("""<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>
    <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Chapter: Density</w:t></w:r></w:p>
    <w:p><w:r><w:t>Density is mass divided by volume.</w:t></w:r></w:p></w:body></w:document>""")
    result = extract(raw, "docx")
    assert result["page_count"] is None
    assert result["passages"][1]["location"] == {
        "paragraph": 2,
        "section": "Chapter: Density",
        "start": 0,
        "end": 34,
    }


def test_empty_malformed_and_unsafe_inputs_rejected():
    for raw, extension, code in [
        (b"", "txt", "EMPTY_DOCUMENT"),
        (b"\xff", "txt", "TEXT_ENCODING_UTF8_REQUIRED"),
        (b"not zip", "docx", "MALFORMED_DOCX"),
        (docx("<!DOCTYPE foo []><x/>"), "docx", "DOCX_UNSAFE_XML"),
    ]:
        with pytest.raises(ExtractionError, match=code):
            extract(raw, extension)


def test_sandbox_cannot_read_host_files_or_open_network():
    import os
    import shutil
    import subprocess
    import sys

    if shutil.which("bwrap") is None:
        pytest.skip("bubblewrap not installed")
    probe = subprocess.run(
        [
            "bwrap", "--unshare-all", "--die-with-parent",
            "--ro-bind", "/usr", "/usr",
            "--ro-bind", "/lib", "/lib",
            "--ro-bind", "/lib64", "/lib64",
            "--proc", "/proc",
            "--dev", "/dev",
            "--tmpfs", "/tmp",
            "/usr/bin/true",
        ],
        capture_output=True, timeout=30,
    )
    if probe.returncode != 0:
        detail = probe.stderr.decode(errors="replace").strip() or f"exit {probe.returncode}"
        pytest.skip(f"namespaced sandbox unavailable on this host: {detail}")

    code = """import pathlib,socket
assert not pathlib.Path('/home/ubuntu/.codex/AGENTS.md').exists()
s=socket.socket()
try:s.connect(('1.1.1.1',443))
except OSError:pass
else:raise AssertionError('network available')
"""
    p = subprocess.run(
        [
            "bwrap",
            "--unshare-all",
            "--die-with-parent",
            "--ro-bind",
            "/usr",
            "/usr",
            "--ro-bind",
            "/lib",
            "/lib",
            "--ro-bind",
            "/lib64",
            "/lib64",
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--tmpfs",
            "/tmp",
            os.path.realpath(sys.executable),
            "-I",
            "-c",
            code,
        ],
        capture_output=True,
        timeout=10,
    )
    assert p.returncode == 0, p.stderr.decode()
