#!/usr/bin/env python3
"""Render a validated MVC worksheet and separate teacher key."""
import argparse
import hashlib
import json
from pathlib import Path

from khtn.domain.content import validate_content
from khtn.rendering.worksheet import render_pair


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--template", required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    content_bytes = args.content.read_bytes()
    content = validate_content(json.loads(content_bytes))
    student, key, content_hash = render_pair(content, args.template)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.template
    student_path = args.out_dir / f"{stem}-student.html"
    key_path = args.out_dir / f"{stem}-teacher-key.html"
    student_path.write_text(student, encoding="utf-8", newline="\n")
    key_path.write_text(key, encoding="utf-8", newline="\n")
    manifest = {
        "content_id": content["id"], "content_sha256": content_hash,
        "template_id": args.template, "student_artifact": student_path.name,
        "teacher_key_artifact": key_path.name,
        "student_sha256": hashlib.sha256(student.encode()).hexdigest(),
        "teacher_key_sha256": hashlib.sha256(key.encode()).hexdigest(),
        "student_contains_answers": False,
        "mvc_acceptance": "UNMET",
    }
    (args.out_dir / f"{stem}-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
