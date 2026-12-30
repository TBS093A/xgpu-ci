#!/usr/bin/env python3
"""Deterministic Conventional Commits CHANGELOG.md generator for TBS093A/xgpu-* repositories.

Generates a Keep-a-Changelog formatted CHANGELOG.md directly from git semver tags (vX.Y.Z)
and commit subjects, with zero external service tokens or runtime dependencies.

Usage:
  python3 changelog.py generate [--repo .] [--output CHANGELOG.md] [--max-releases 25]
"""
from __future__ import annotations

import argparse
import collections
import pathlib
import re
import subprocess
import sys

_TAG_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
_CONV_RE = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[^)]+)\))?(?P<breaking>!)?:\s*(?P<desc>.+)$")

_SECTIONS = (
    ("breaking", "Breaking Changes"),
    ("feat", "Added"),
    ("fix", "Fixed"),
    ("perf", "Performance"),
    ("refactor", "Changed"),
    ("security", "Security"),
    ("other", "Other"),
)


def parse_semver(tag: str) -> tuple[int, int, int] | None:
    m = _TAG_RE.match(tag.strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def classify_commit(subject: str) -> tuple[str, str]:
    """Return ``(section_key, formatted_line)`` for a single commit subject."""
    clean = subject.strip()
    m = _CONV_RE.match(clean)
    if not m:
        return "other", clean
    ctype = m.group("type")
    scope = m.group("scope")
    breaking = bool(m.group("breaking"))
    desc = m.group("desc").strip()
    prefix = f"**{scope}:** " if scope else ""
    line = f"{prefix}{desc}"
    if breaking:
        return "breaking", line
    if ctype == "feat":
        return "feat", line
    if ctype == "fix":
        return "fix", line
    if ctype == "perf":
        return "perf", line
    if ctype == "refactor":
        return "refactor", line
    if scope and "security" in scope.lower():
        return "security", line
    return "other", line


def render_changelog(releases: list[tuple[str, str, list[str]]], *, title: str = "Changelog") -> str:
    """Render Keep-a-Changelog Markdown from ``[(version_label, iso_date, [subjects])]``."""
    out = [
        f"# {title}",
        "",
        "All notable changes to this project are documented in this file.",
        "",
        "The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),",
        "and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).",
        "",
    ]
    for version, date_str, subjects in releases:
        header = f"## [{version}] - {date_str}" if date_str else f"## [{version}]"
        out.append(header)
        out.append("")
        grouped: dict[str, list[str]] = collections.defaultdict(list)
        for subj in subjects:
            if not subj.strip():
                continue
            key, line = classify_commit(subj)
            grouped[key].append(line)
        if not grouped:
            out.append("- Maintenance release.")
            out.append("")
            continue
        for key, heading in _SECTIONS:
            entries = grouped.get(key)
            if not entries:
                continue
            out.append(f"### {heading}")
            for entry in entries:
                out.append(f"- {entry}")
            out.append("")
    return "\n".join(out).rstrip() + "\n"


def _git(repo: pathlib.Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout


def collect_releases(repo: pathlib.Path, *, max_releases: int = 25) -> list[tuple[str, str, list[str]]]:
    raw_tags = _git(repo, "tag", "--list", "--format=%(refname:short)\t%(creatordate:short)").splitlines()
    parsed = []
    for line in raw_tags:
        parts = line.split("\t", 1)
        tag = parts[0].strip()
        date_str = parts[1].strip() if len(parts) > 1 else ""
        sv = parse_semver(tag)
        if sv is not None:
            parsed.append((sv, tag, date_str))
    parsed.sort(key=lambda item: item[0], reverse=True)

    releases: list[tuple[str, str, list[str]]] = []
    if parsed:
        newest_tag = parsed[0][1]
        unreleased = [s for s in _git(repo, "log", f"{newest_tag}..HEAD", "--format=%s").splitlines() if s.strip()]
        if unreleased:
            releases.append(("Unreleased", "", unreleased))
    else:
        all_commits = [s for s in _git(repo, "log", "--format=%s").splitlines() if s.strip()]
        if all_commits:
            releases.append(("Unreleased", "", all_commits))
        return releases

    limited = parsed[:max_releases]
    for idx, (_sv, tag, date_str) in enumerate(limited):
        prev_tag = parsed[idx + 1][1] if idx + 1 < len(parsed) else None
        rev_range = f"{prev_tag}..{tag}" if prev_tag else tag
        subjects = [s for s in _git(repo, "log", rev_range, "--format=%s").splitlines() if s.strip()]
        releases.append((tag, date_str, subjects))
    return releases


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate CHANGELOG.md from git tags and Conventional Commits")
    sub = parser.add_subparsers(dest="cmd", required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("--repo", default=".")
    gen.add_argument("--output", default="CHANGELOG.md")
    gen.add_argument("--max-releases", type=int, default=25)
    args = parser.parse_args(argv)

    repo = pathlib.Path(args.repo).resolve()
    releases = collect_releases(repo, max_releases=args.max_releases)
    md = render_changelog(releases)
    out_path = pathlib.Path(args.output)
    if not out_path.is_absolute():
        out_path = repo / out_path
    out_path.write_text(md, encoding="utf-8")
    print(f"Wrote {out_path} ({len(releases)} section(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
