"""Validate a SKILL.md against the agentskills.io conventions.

Standard library only, so it runs wherever the pai-pan script runs.

    python3 scripts/validate_skill.py            # validate this skill
    python3 scripts/validate_skill.py --check    # alias; exits 1 when invalid
    python3 scripts/validate_skill.py --json     # machine-readable report
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)
LEGAL_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
REQUIRED_SECTIONS = ("Overview", "Quick Reference")


def parse_frontmatter(text: str) -> tuple[str, dict[str, str], str]:
    match = FRONTMATTER.match(text)
    if not match:
        return "", {}, text
    raw = match.group(1)
    fields: dict[str, str] = {}
    key = None
    for line in raw.splitlines():
        if re.match(r"^[a-z][a-z0-9_-]*:", line):
            key, _, value = line.partition(":")
            key = key.strip()
            fields[key] = value.strip()
        elif key and line.strip():
            fields[key] += " " + line.strip()
    return raw, fields, text[match.end():]


def validate(skill_dir: Path = SKILL_DIR) -> dict:
    findings: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return {"ok": False, "skill": skill_dir.name, "findings": ["SKILL.md missing"]}

    text = skill_md.read_text(encoding="utf-8")
    raw_fm, fields, body = parse_frontmatter(text)

    if not raw_fm:
        findings.append("frontmatter missing (need --- name/description ---)")
    if len(raw_fm) > 1024:
        findings.append(f"frontmatter is {len(raw_fm)} chars; spec maximum is 1024")

    name = fields.get("name", "")
    description = fields.get("description", "")
    if not name:
        findings.append("frontmatter.name missing")
    elif not LEGAL_NAME.match(name):
        findings.append(f"name {name!r} must be lowercase a-z, 0-9 and hyphens only")
    elif name != skill_dir.name:
        findings.append(f"name {name!r} does not match directory {skill_dir.name!r}")

    if not description:
        findings.append("frontmatter.description missing")
    else:
        if not re.match(r"(use when|helps users)", description, re.I):
            findings.append("description should open with a triggering phrase ('Use when ...')")
        if len(description) > 500:
            findings.append(f"description is {len(description)} chars; keep triggers under 500")

    headings = [h.strip() for h in re.findall(r"^##\s+(.+)$", body, re.M)]
    for section in REQUIRED_SECTIONS:
        if not any(h.startswith(section) for h in headings):
            findings.append(f"body is missing the '{section}' section")

    for match in re.finditer(r"`([\w./-]+\.(?:md|py|json))`", body):
        target = match.group(1)
        if "/" in target and not (skill_dir / target).exists():
            findings.append(f"referenced file does not exist: {target}")

    return {
        "ok": not findings,
        "skill": skill_dir.name,
        "name": name,
        "description_chars": len(description),
        "frontmatter_chars": len(raw_fm),
        "body_chars": len(body),
        "sections": headings,
        "findings": findings,
    }


def main(argv: list[str]) -> int:
    report = validate()
    if "--json" in argv:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        status = "OK" if report["ok"] else "FAIL"
        print(f"[{status}] {report.get('skill')} "
              f"(description {report.get('description_chars')} chars, "
              f"body {report.get('body_chars')} chars)")
        for finding in report["findings"]:
            print(f"  - {finding}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
