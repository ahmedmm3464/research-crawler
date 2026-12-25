"""
CLI runner for the Open Research & Gap Crawler.

Examples:
  python cli.py --discover --domain ai --limit 10 --export md
  python cli.py "federated learning privacy" --year-from 2022 --limit 12 --export json
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import crawler
import gap_analyzer
from server import _build_csv_report, _build_markdown_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Open Research & Gap Crawler CLI")
    parser.add_argument("query", nargs="?", default="", help="Topic to search for")
    parser.add_argument("--discover", action="store_true", help="Browse general open-access papers and gaps")
    parser.add_argument("--domain", default="all", choices=list(crawler.GENERAL_DOMAINS.keys()))
    parser.add_argument("--sources", default="openalex,arxiv,europepmc", help="Comma-separated sources")
    parser.add_argument("--limit", type=int, default=10, help="Papers per source")
    parser.add_argument("--year-from", type=int, default=None)
    parser.add_argument("--year-to", type=int, default=None)
    parser.add_argument("--sort", default="relevance", choices=["relevance", "recent", "cited"])
    parser.add_argument("--export", choices=["md", "json", "csv", "csv_gaps"], default=None)
    parser.add_argument("--out", default=None, help="Output file path when exporting")
    args = parser.parse_args()

    if args.discover or not args.query.strip():
        raw = crawler.discover_general(
            domain=args.domain,
            year_from=args.year_from or 2023,
            limit_per_source=args.limit,
            sort=args.sort if args.sort != "relevance" else "recent",
        )
    else:
        sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
        raw = crawler.crawl_papers(
            query=args.query.strip(),
            sources=sources,
            limit_per_source=args.limit,
            year_from=args.year_from,
            year_to=args.year_to,
            oa_only=True,
            sort=args.sort,
        )

    analysis = gap_analyzer.analyze_corpus(raw["papers"], query=raw["query"])
    payload = {**raw, **analysis}
    stats = payload["stats"]

    print(f"\n=== {payload['query']} ===")
    print(f"Papers: {stats['total_papers']} | PDFs: {stats['papers_with_pdf']} | Extracted Gaps: {stats['total_gaps']}")
    if payload["errors"]:
        print("Warnings:", "; ".join(payload["errors"]))

    print("\n--- Top Research Gaps ---")
    for idx, g in enumerate(payload["gaps"][:10], 1):
        print(f"{idx}. [{g['category_label_en']}] ({g['confidence']}%) {g['sentence']}")
        print(f"   -> {g['paper_title']} ({g.get('paper_year') or 'n.d.'}, {g['paper_source']})")

    if args.export:
        ext_map = {"md": "md", "json": "json", "csv": "csv", "csv_gaps": "csv"}
        out_path = args.out or f"research_report.{ext_map[args.export]}"
        if args.export == "md":
            content = _build_markdown_report(payload)
        elif args.export == "json":
            content = json.dumps(payload, ensure_ascii=False, indent=2)
        elif args.export == "csv_gaps":
            content = _build_csv_report(payload, "gaps")
        else:
            content = _build_csv_report(payload, "papers")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"\nSaved export to: {os.path.abspath(out_path)}")


if __name__ == "__main__":
    sys.exit(main())
