"""Original deterministic document fixtures; no third-party text or training reuse."""

import io
import zipfile


def text_pdf(pages=1, scanned=False):
    objects = []

    def obj(body):
        objects.append(body.encode() if isinstance(body, str) else body)
        return len(objects)

    obj("<< /Type /Catalog /Pages 2 0 R >>")
    obj("")
    font = obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    kids = []
    for page in range(pages):
        stream = (
            b""
            if scanned
            else f"BT /F1 12 Tf 40 740 Td (Density is mass divided by volume. Original fixture page {page + 1}.) Tj ET".encode()
        )
        content = obj(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
        pid = obj(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 {font} 0 R >> >> /Contents {content} 0 R >>"
        )
        kids.append(pid)
    objects[1] = (
        "<< /Type /Pages /Count " + str(pages) + " /Kids [" + " ".join(f"{i} 0 R" for i in kids) + "] >>"
    ).encode()
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for i, body in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{i} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(output)


def notes_docx():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(
            "word/document.xml",
            """<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Density</w:t></w:r></w:p><w:p><w:r><w:t>Density is mass divided by volume.</w:t></w:r></w:p></w:body></w:document>""",
        )
    return output.getvalue()
