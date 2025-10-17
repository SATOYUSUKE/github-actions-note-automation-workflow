#!/usr/bin/env python3
"""
Query the Tavily Search API and store the structured JSON response.
This script avoids external dependencies so it can run inside GitHub Actions.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request


API_URL = "https://api.tavily.com/search"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Call Tavily Search API.")
    parser.add_argument(
        "--query",
        required=True,
        help="Main search query (UTF-8).",
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Destination path for JSON result.",
    )
    parser.add_argument(
        "--max-results",
        type=int,
        default=6,
        help="Maximum number of search results to include.",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help="Optional freshness window in days.",
    )
    return parser.parse_args()


def call_tavily(api_key: str, query: str, max_results: int, days: int | None) -> dict:
    payload: dict[str, object] = {
        "query": query,
        "max_results": max_results,
        "search_depth": "advanced",
    }
    if days:
        payload["time_range"] = f"{days}d"

    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        API_URL,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Tavily-Api-Key {api_key}",
            "User-Agent": "note-automation-workflow/0.1",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
    except urllib.error.HTTPError as exc:
        raise SystemExit(
            f"Tavily API error: HTTP {exc.code} {exc.reason}\n{exc.read().decode()}"
        ) from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"Tavily API network error: {exc.reason}") from exc

    try:
        result = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Failed to decode Tavily response: {exc}") from exc

    result.setdefault("metadata", {})  # annotate run context for downstream steps
    result["metadata"].update(
        {
            "query": query,
            "max_results": max_results,
            "freshness_days": days,
        }
    )
    return result


def ensure_parent_dir(path: str) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    if directory and not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)


def main() -> None:
    args = parse_args()
    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        raise SystemExit("TAVILY_API_KEY environment variable is not set.")

    result = call_tavily(api_key, args.query, args.max_results, args.days)

    ensure_parent_dir(args.out)
    with open(args.out, "w", encoding="utf-8") as fp:
        json.dump(result, fp, ensure_ascii=False, indent=2)
        fp.write("\n")

    # Emit a short summary for the workflow logs
    sources = result.get("results") or result.get("sources") or []
    print(f"Saved Tavily research to {args.out} (items={len(sources)})")


if __name__ == "__main__":
    main()
