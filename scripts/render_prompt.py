#!/usr/bin/env python3
"""Simple template renderer for prompt files.

Supported placeholders:
  {{topic}}
  {{angle}}
"""

from __future__ import annotations

import argparse
import os
from typing import Dict


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render a prompt template with variables.")
    parser.add_argument("--template", required=True, help="Path to the template file.")
    parser.add_argument("--out", required=True, help="Destination path for the rendered file.")
    parser.add_argument("--topic", required=True, help="Topic string to inject.")
    parser.add_argument("--angle", required=True, help="Angle string to inject.")
    return parser.parse_args()


def render(content: str, variables: Dict[str, str]) -> str:
    rendered = content
    for key, value in variables.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", value)
    return rendered


def main() -> None:
    args = parse_args()
    with open(args.template, "r", encoding="utf-8") as fp:
        template = fp.read()
    output = render(
        template,
        {
            "topic": args.topic,
            "angle": args.angle,
        },
    )
    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fp:
        fp.write(output)


if __name__ == "__main__":
    main()
