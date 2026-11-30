"""Deterministic printable worksheet and teacher key rendering.

The student and key views are generated from the same validated content
snapshot.  They are intentionally plain HTML with print CSS so the artifact
can be inspected without a browser extension or a remote rendering service.
"""
from html import escape

from khtn.domain.content import validate_content
from khtn.governance.acceptance import digest


def _template(content, template_id):
    validate_content(content)
    for template in content["templates"]:
        if template["id"] == template_id:
            return template
    raise ValueError(f"unknown template: {template_id}")


def render_worksheet(content, template_id, *, include_key=False):
    """Return deterministic, self-contained HTML for one template.

    ``include_key=False`` is the learner sheet.  Answer keys and scoring
    criteria are emitted only when the caller explicitly requests the teacher
    key, making accidental answer leakage straightforward to test.
    """
    template = _template(content, template_id)
    content_hash = digest(content)
    heading = "Phiếu học tập" if not include_key else "Đáp án và tiêu chí giáo viên"
    subtitle = f"{template['concept_id']} · {template['id']} · {template['estimated_minutes']} phút"
    answer_css = '.answer { background:#f1f3fa; padding:7px 10px; } .criterion { color:#596176; font-size:11px; }' if include_key else ''
    rows = [*template["items"], template["follow_up"]]
    rendered = []
    for number, item in enumerate(rows, 1):
        body = [f"<li><p><strong>Câu {number}.</strong> {escape(item['prompt'])}</p>"]
        if include_key:
            body.append(
                f"<p class=\"answer\"><strong>Đáp án:</strong> {escape(item['answer_key'])}</p>"
                f"<p class=\"criterion\"><strong>Tiêu chí:</strong> {escape(item['criterion'])} · "
                f"{escape(item['task_family'])} · {escape(item['rubric_version'])}</p>"
            )
        else:
            body.append('<p class="response-line" aria-label="Chỗ ghi câu trả lời">__________________________________________________</p>')
        body.append("</li>")
        rendered.append("".join(body))
    worked = ""
    if include_key and template.get("worked_example"):
        worked = f"<section><h2>Ví dụ đã làm</h2><p>{escape(template['worked_example'])}</p></section>"
    return f'''<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(heading)} · {escape(template['concept_id'])}</title>
<meta name="mvc-content-id" content="{escape(content['id'])}"><meta name="mvc-content-sha256" content="{content_hash}">
<meta name="mvc-template-id" content="{escape(template['id'])}">
<style>
@page {{ size: A4; margin: 16mm; }}
* {{ box-sizing: border-box; }} body {{ font-family: "Noto Sans", Arial, sans-serif; color:#202536; line-height:1.55; margin:0; }}
header {{ border-bottom:2px solid #30395b; margin-bottom:18px; padding-bottom:10px; }}
h1 {{ font-size:22px; margin:0 0 4px; }} h2 {{ font-size:15px; margin:18px 0 6px; }}
.subtitle {{ color:#5f6679; font-size:12px; }} ol {{ padding-left:25px; margin-top:12px; }} li {{ break-inside:avoid; margin:0 0 16px; }}
{answer_css}
.response-line {{ color:#70788d; letter-spacing:1px; white-space:nowrap; overflow:hidden; }}
.footer {{ border-top:1px solid #d9dce6; color:#697187; font-size:10px; margin-top:22px; padding-top:7px; }}
@media print {{ .no-print {{ display:none; }} }}
</style></head><body>
<header><h1>{escape(heading)}</h1><div class="subtitle">{escape(subtitle)}</div></header>
{worked}<section><h2>{'Câu hỏi và đáp án' if include_key else 'Câu hỏi'}</h2><ol>{''.join(rendered)}</ol></section>
<div class="footer">Nội dung {escape(content['id'])} · bản băm {content_hash} · {'bản giáo viên' if include_key else 'bản học sinh'}</div>
</body></html>'''


def render_pair(content, template_id):
    """Return ``(student_html, teacher_key_html, content_hash)``."""
    return (render_worksheet(content, template_id, include_key=False),
            render_worksheet(content, template_id, include_key=True), digest(content))
