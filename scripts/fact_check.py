#!/usr/bin/env python3
"""
Lightweight fact-check assistant.

The script ensures that the generated Markdown article contains a `## 参考リンク`
section derived from trusted research sources and flags any unknown outbound links.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Dict, Iterable, List, Tuple

REFERENCE_HEADING = "## 参考リンク"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify draft Markdown against research sources.")
    parser.add_argument("--draft", required=True, help="Path to the generated Markdown article.")
    parser.add_argument(
        "--research",
        required=True,
        help="Path to Tavily research JSON produced by run_tavily.py.",
    )
    parser.add_argument(
        "--brief",
        help="Optional path to the structured research brief JSON from Claude.",
    )
    parser.add_argument("--out", required=True, help="Destination path for the updated Markdown.")
    parser.add_argument(
        "--max-links",
        type=int,
        default=5,
        help="Maximum number of references to include in the reference list.",
    )
    return parser.parse_args()


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as fp:
        return json.load(fp)


def gather_research_links(research: dict) -> List[Tuple[str, str]]:
    links: List[Tuple[str, str]] = []
    sources = research.get("results") or research.get("sources") or []
    for item in sources:
        url = item.get("url") or item.get("link")
        title = item.get("title") or item.get("name") or item.get("url")
        if not url:
            continue
        links.append((title.strip(), url.strip()))
    return links


def traverse_urls(obj) -> Iterable[Tuple[str, str]]:
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, str) and value.startswith("http"):
                yield (key, value)
            else:
                yield from traverse_urls(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from traverse_urls(item)


def merge_links(primary: List[Tuple[str, str]], secondary: Iterable[Tuple[str, str]]) -> List[Tuple[str, str]]:
    seen: Dict[str, str] = {}
    ordered: List[Tuple[str, str]] = []
    for title, url in primary:
        if url in seen:
            continue
        seen[url] = title
        ordered.append((title, url))
    for title, url in secondary:
        if not url.startswith("http"):
            continue
        if url in seen:
            continue
        seen[url] = title
        ordered.append((title or url, url))
    return ordered


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as fp:
        return fp.read()


def write_text(path: str, content: str) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    if directory and not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(content)


def extract_markdown_links(text: str) -> List[str]:
    pattern = re.compile(r"\[[^\]]*\]\((https?://[^)]+)\)")
    return pattern.findall(text)


def rebuild_reference_section(text: str, references: List[Tuple[str, str]]) -> str:
    normalized = [line.rstrip() for line in text.splitlines()]
    try:
        heading_index = normalized.index(REFERENCE_HEADING)
    except ValueError:
        heading_index = None

    reference_lines = [REFERENCE_HEADING]
    for title, url in references:
        reference_lines.append(f"- [{title}]({url})")
    reference_block = "\n".join(reference_lines)

    if heading_index is None:
        if normalized and normalized[-1]:
            return text.rstrip() + "\n\n" + reference_block + "\n"
        return text.rstrip() + "\n" + reference_block + "\n"

    # remove existing section
    next_heading = None
    for idx in range(heading_index + 1, len(normalized)):
        line = normalized[idx]
        if line.startswith("## ") and line != REFERENCE_HEADING:
            next_heading = idx
            break
    if next_heading is None:
        prefix = "\n".join(normalized[:heading_index])
        if prefix:
            prefix += "\n"
        return prefix + reference_block + "\n"
    prefix = "\n".join(normalized[:heading_index])
    suffix = "\n".join(normalized[next_heading:])
    combined = []
    if prefix:
        combined.append(prefix)
    combined.append(reference_block)
    if suffix:
        combined.append(suffix)
    return "\n".join(combined) + "\n"


def main() -> None:
    args = parse_args()

    draft = read_text(args.draft)
    research_data = load_json(args.research)

    basis_links = gather_research_links(research_data)

    brief_links: List[Tuple[str, str]] = []
    if args.brief:
        brief_data = load_json(args.brief)
        brief_links = []
        for key, url in traverse_urls(brief_data):
            if not url.startswith("http"):
                continue
            title = key
            if key in {"source", "source_url"} and isinstance(brief_data.get("topic"), str):
                title = brief_data["topic"]
            brief_links.append((title or url, url))

    merged_links = merge_links(basis_links, brief_links)
    references = merged_links[: args.max_links]

    # warn about unknown links
    allowed_urls = {url for _, url in merged_links}
    inline_urls = extract_markdown_links(draft)
    unknown = sorted(set(inline_urls) - allowed_urls)
    if unknown:
        print(
            "Warning: draft contains URLs not present in research data:",
            ", ".join(unknown),
            file=sys.stderr,
        )

    updated = rebuild_reference_section(draft, references)
    write_text(args.out, updated)
    print(f"Fact-check complete: wrote {args.out} (references={len(references)})")


if __name__ == "__main__":
    main()
