"""
Zero-dependency HTTP server for the Open Research & Gap Crawler Dashboard.
Run: python server.py
Open: http://127.0.0.1:8080
"""

from __future__ import annotations

import csv
import io
import json
import mimetypes
import os
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional

import crawler
import gap_analyzer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")


def _parse_int(val: Optional[str], default: Optional[int] = None) -> Optional[int]:
    if val is None or val == "":
        return default
    try:
        return int(val)
    except ValueError:
        return default


def _build_markdown_report(payload: Dict[str, Any]) -> str:
    query = payload.get("query") or "Open Access Research"
    stats = payload.get("stats") or {}
    gaps = payload.get("gaps") or []
    papers = payload.get("papers") or []
    insights = payload.get("insights") or {}

    lines = [
        f"# Research & Gap Report: {query}",
        "",
        f"- **Generated at:** {payload.get('fetched_at', '')}",
        f"- **Open-access papers:** {stats.get('total_papers', len(papers))}",
        f"- **Papers with free PDF:** {stats.get('papers_with_pdf', 0)}",
        f"- **Extracted research gaps:** {stats.get('total_gaps', len(gaps))}",
        "",
    ]

    if insights.get("temporal_insight"):
        lines.extend(["## Macro Insight", "", insights["temporal_insight"], ""])

    questions = insights.get("suggested_questions") or []
    if questions:
        lines.extend(["## Suggested Research Questions", ""])
        for q in questions:
            lines.append(f"- **{q.get('type', 'Idea')}:** {q.get('question', '')}")
        lines.append("")

    under = insights.get("under_explored_topics") or []
    if under:
        lines.extend(["## Under-Explored Subtopics", ""])
        lines.append(", ".join(f"`{t['term']}` ({t['count']})" for t in under))
        lines.append("")

    if gaps:
        lines.extend(["## Top Extracted Research Gaps", ""])
        for i, g in enumerate(gaps[:30], 1):
            lines.append(
                f"{i}. **[{g.get('category_label_en', g.get('category'))}]** "
                f"(Confidence: {g.get('confidence', 0)}%) — {g.get('sentence', '')}"
            )
            title = g.get("paper_title") or "Untitled"
            url = g.get("paper_pdf_url") or g.get("paper_url") or ""
            yr = g.get("paper_year") or "n.d."
            src = g.get("paper_source") or ""
            if url:
                lines.append(f"   - Source: [{title}]({url}) ({yr}, {src})")
            else:
                lines.append(f"   - Source: {title} ({yr}, {src})")
        lines.append("")

    if papers:
        lines.extend(["## Open-Access Papers", ""])
        for i, p in enumerate(papers, 1):
            title = p.get("title") or "Untitled"
            url = p.get("url") or ""
            pdf = p.get("pdf_url") or ""
            authors = ", ".join((p.get("authors") or [])[:4])
            yr = p.get("year") or "n.d."
            src = p.get("source") or ""
            cites = p.get("citations")
            cite_str = f" | Citations: {cites}" if cites is not None else ""
            lines.append(f"### {i}. {title}")
            lines.append(f"- **Year:** {yr} | **Source:** {src}{cite_str} | **Authors:** {authors or 'N/A'}")
            links = []
            if url:
                links.append(f"[Landing Page]({url})")
            if pdf:
                links.append(f"[PDF]({pdf})")
            if links:
                lines.append("- **Links:** " + " • ".join(links))
            if p.get("abstract"):
                lines.append(f"- **Abstract:** {p['abstract']}")
            lines.append("")

    return "\n".join(lines)


def _build_csv_report(payload: Dict[str, Any], export_type: str = "papers") -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    if export_type == "gaps":
        writer.writerow(
            [
                "Category",
                "Confidence",
                "Gap Sentence",
                "Triggers",
                "Paper Title",
                "Year",
                "Source",
                "Paper URL",
                "PDF URL",
            ]
        )
        for g in payload.get("gaps") or []:
            writer.writerow(
                [
                    g.get("category_label_en", ""),
                    g.get("confidence", ""),
                    g.get("sentence", ""),
                    "; ".join(g.get("triggers") or []),
                    g.get("paper_title", ""),
                    g.get("paper_year", ""),
                    g.get("paper_source", ""),
                    g.get("paper_url", ""),
                    g.get("paper_pdf_url", ""),
                ]
            )
    else:
        writer.writerow(
            [
                "Title",
                "Year",
                "Source",
                "Venue",
                "Authors",
                "Citations",
                "Gap Count",
                "URL",
                "PDF URL",
                "DOI",
                "Abstract",
            ]
        )
        for p in payload.get("papers") or []:
            writer.writerow(
                [
                    p.get("title", ""),
                    p.get("year", ""),
                    p.get("source", ""),
                    p.get("venue", ""),
                    "; ".join(p.get("authors") or []),
                    p.get("citations") if p.get("citations") is not None else "",
                    p.get("gap_count", 0),
                    p.get("url", ""),
                    p.get("pdf_url", ""),
                    p.get("doi", ""),
                    p.get("abstract", ""),
                ]
            )
    return buf.getvalue()


class ResearchHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        print(f"[ResearchCrawler] {self.address_string()} - {format % args}")

    def _send_json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_text(
        self,
        text: str,
        content_type: str = "text/plain; charset=utf-8",
        status: int = 200,
        filename: Optional[str] = None,
    ) -> None:
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        def get_arg(name: str, default: str = "") -> str:
            vals = qs.get(name)
            return vals[0] if vals else default

        if path == "/api/health":
            return self._send_json({"status": "ok", "domains": crawler.GENERAL_DOMAINS})

        if path == "/api/discover":
            domain = get_arg("domain", "all")
            year_from = _parse_int(get_arg("year_from"), 2023) or 2023
            limit = max(3, min(_parse_int(get_arg("limit"), 10) or 10, 25))
            sort = get_arg("sort", "recent")

            raw = crawler.discover_general(
                domain=domain,
                year_from=year_from,
                limit_per_source=limit,
                sort=sort,
            )
            analysis = gap_analyzer.analyze_corpus(raw["papers"], query=raw["query"])
            return self._send_json({**raw, **analysis})

        if path == "/api/search":
            q = get_arg("q", "").strip()
            if not q:
                return self._send_json({"error": "Missing query parameter 'q'."}, status=400)

            sources_raw = get_arg("sources", "openalex,arxiv,europepmc")
            sources = [s.strip().lower() for s in sources_raw.split(",") if s.strip()]
            limit = max(3, min(_parse_int(get_arg("limit"), 12) or 12, 30))
            year_from = _parse_int(get_arg("year_from"), None)
            year_to = _parse_int(get_arg("year_to"), None)
            oa_only = get_arg("oa_only", "true").lower() != "false"
            sort = get_arg("sort", "relevance")

            raw = crawler.crawl_papers(
                query=q,
                sources=sources,
                limit_per_source=limit,
                year_from=year_from,
                year_to=year_to,
                oa_only=oa_only,
                sort=sort,
            )
            analysis = gap_analyzer.analyze_corpus(raw["papers"], query=q)
            return self._send_json({**raw, **analysis})

        # Serve static files
        rel_path = "index.html" if path in ("/", "") else path.lstrip("/")
        safe_path = os.path.normpath(os.path.join(STATIC_DIR, rel_path))
        if not safe_path.startswith(os.path.abspath(STATIC_DIR)) or not os.path.isfile(safe_path):
            return self._send_json({"error": "Not found"}, status=404)

        mime, _ = mimetypes.guess_type(safe_path)
        with open(safe_path, "rb") as f:
            content = f.read()
        self.send_response(200)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}")
        if (mime or "").startswith("text/") or mime == "application/javascript":
            self.send_header("Content-Type", f"{mime}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/api/export":
            return self._send_json({"error": "Not found"}, status=404)

        length = int(self.headers.get("Content-Length") or "0")
        raw_body = self.rfile.read(length).decode("utf-8", errors="replace") if length else "{}"
        try:
            body = json.loads(raw_body)
        except json.JSONDecodeError:
            return self._send_json({"error": "Invalid JSON"}, status=400)

        fmt = (body.get("format") or "md").lower()
        payload = body.get("data") or {}
        if fmt == "json":
            return self._send_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                content_type="application/json; charset=utf-8",
                filename="research_report.json",
            )
        if fmt == "csv_gaps":
            return self._send_text(
                _build_csv_report(payload, "gaps"),
                content_type="text/csv; charset=utf-8",
                filename="research_gaps.csv",
            )
        if fmt == "csv":
            return self._send_text(
                _build_csv_report(payload, "papers"),
                content_type="text/csv; charset=utf-8",
                filename="research_papers.csv",
            )
        return self._send_text(
            _build_markdown_report(payload),
            content_type="text/markdown; charset=utf-8",
            filename="research_report.md",
        )


def run(host: str = "127.0.0.1", port: int = 8080) -> None:
    server = ThreadingHTTPServer((host, port), ResearchHandler)
    print(f"Open Research & Gap Crawler running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.server_close()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    run(port=port)
