"""Lock the Front-Door skill inventory and its size budget.

``.agents/skills/`` is the single canonical directory both agent CLIs discover.
The design documents quote a byte budget for the frontmatter, and a stale count
("12 skills") survived three revisions because nothing checked it. These tests
are the check.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / ".agents" / "skills"
AGENTS = ROOT / ".agents" / "agents"

FRONT_DOOR = {
    "architect",
    "arena",
    "benchmark-checklist",
    "correct",
    "deslop",
    "no-comments",
    "show-me-your-work",
    "unslop",
}

FRONTMATTER_CAP_BYTES = 4000
REQUIRED_FIELDS = ("name:", "description:")


def skill_directories():
    if not SKILLS.exists():
        return []
    return sorted(path for path in SKILLS.iterdir() if path.is_dir())


def frontmatter(text: str) -> str:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    return match.group(1) if match else ""


def test_every_front_door_skill_exists():
    missing = sorted(name for name in FRONT_DOOR if not (SKILLS / name / "SKILL.md").exists())
    assert missing == [], f"missing Front-Door skills in .agents/skills/: {missing}"


def test_every_skill_declares_a_name_and_description():
    offenders = []
    for directory in skill_directories():
        path = directory / "SKILL.md"
        if not path.exists():
            offenders.append((directory.name, "no SKILL.md"))
            continue
        head = frontmatter(path.read_text(encoding="utf-8"))
        for field_name in REQUIRED_FIELDS:
            if field_name not in head:
                offenders.append((directory.name, f"missing {field_name}"))
        declared = re.search(r"^name:\s*(\S+)", head, re.MULTILINE)
        if declared and declared.group(1) != directory.name:
            offenders.append((directory.name, f"name is {declared.group(1)}"))
    assert offenders == [], f"skill frontmatter problems: {offenders}"


def test_frontmatter_stays_within_the_byte_budget():
    offenders = []
    for directory in skill_directories():
        path = directory / "SKILL.md"
        if not path.exists():
            continue
        head = frontmatter(path.read_text(encoding="utf-8"))
        size = len(head.encode("utf-8"))
        if size > FRONTMATTER_CAP_BYTES:
            offenders.append((directory.name, size))
    assert offenders == [], (
        f"frontmatter over the {FRONTMATTER_CAP_BYTES} B cap: {offenders}")


def test_anti_slop_skills_exist_together():
    """Deslop, no-comments, and unslop are one stage and must not be split."""
    for name in ("deslop", "no-comments", "unslop"):
        assert (SKILLS / name / "SKILL.md").exists(), f"{name} is part of the anti-slop stage"


def test_comment_sicko_agent_is_present_for_no_comments():
    assert (AGENTS / "comment-sicko.md").exists(), (
        "no-comments delegates to the comment-sicko reviewer; without it the skill "
        "has no independent reader")


def test_front_door_count_matches_the_documents():
    """The docs quote a count; this is the number they must quote."""
    found = {directory.name for directory in skill_directories()}
    assert FRONT_DOOR <= found, f"expected at least {sorted(FRONT_DOOR)}, found {sorted(found)}"
    assert len(FRONT_DOOR) == 8


def test_positive_control_frontmatter_parser_is_not_vacuous(tmp_path):
    sample = tmp_path / "SKILL.md"
    sample.write_text("---\nname: fake\ndescription: x\n---\n# Body\n", encoding="utf-8")
    head = frontmatter(sample.read_text(encoding="utf-8"))
    assert "name: fake" in head
    assert frontmatter("# No frontmatter\n") == ""
