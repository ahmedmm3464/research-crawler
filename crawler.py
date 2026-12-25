"""
Research Crawler — Fetches open-access academic papers from:
1. OpenAlex (https://api.openalex.org/works)
2. arXiv (https://export.arxiv.org/api/query)
3. Europe PMC (https://www.ebi.ac.uk/europepmc/webservices/rest/search)

Zero external dependencies (Python standard library only).
"""

from __future__ import annotations

import concurrent.futures
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

USER_AGENT = "OpenResearchCrawler/1.0 (mailto:research-crawler@example.com)"
DEFAULT_TIMEOUT = 18

# Simple TTL in-memory cache
_CACHE: Dict[str, Tuple[float, Any]] = {}
_CACHE_LOCK = threading.Lock()
CACHE_TTL_SECONDS = 300  # 5 minutes

GENERAL_DOMAINS: Dict[str, Dict[str, str]] = {
    "all": {
        "label_ar": "الكل (CV + Fractional DL/ML/Opt)",
        "label_en": "CV & Fractional DL/ML/Optimization",
        "query": "computer vision fractional-order deep learning optimization machine learning",
    },
    "cv": {
        "label_ar": "Computer Vision (CV)",
        "label_en": "Computer Vision",
        "query": "computer vision object detection segmentation vision transformer",
    },
    "fractional_opt": {
        "label_ar": "Fractional Optimization",
        "label_en": "Fractional-Order Optimization",
        "query": "fractional gradient descent fractional-order optimization Adam SGD convergence",
    },
    "fractional_dl": {
        "label_ar": "Fractional Deep Learning",
        "label_en": "Fractional Deep Learning",
        "query": "fractional-order neural network fractional backpropagation deep learning",
    },
    "fractional_ml": {
        "label_ar": "Fractional Machine Learning",
        "label_en": "Fractional Machine Learning",
        "query": "fractional calculus machine learning kernel SVM reinforcement learning",
    },
    "cv_fractional": {
        "label_ar": "CV + Fractional DL",
        "label_en": "Fractional Deep Learning in Computer Vision",
        "query": "fractional-order CNN fractional derivative deep learning image segmentation classification",
    },
}


def _cache_get(key: str) -> Optional[Any]:
    with _CACHE_LOCK:
        item = _CACHE.get(key)
        if not item:
            return None
        ts, val = item
        if time.time() - ts > CACHE_TTL_SECONDS:
            del _CACHE[key]
            return None
        return val


def _cache_set(key: str, val: Any) -> None:
    with _CACHE_LOCK:
        if len(_CACHE) > 120:
            oldest_key = min(_CACHE, key=lambda k: _CACHE[k][0])
            del _CACHE[oldest_key]
        _CACHE[key] = (time.time(), val)


def _http_get_text(url: str, timeout: int = DEFAULT_TIMEOUT) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, application/atom+xml, text/xml;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _reconstruct_openalex_abstract(inverted_index: Optional[Dict[str, List[int]]]) -> str:
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    pos_map: Dict[int, str] = {}
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int):
                pos_map[pos] = word
    if not pos_map:
        return ""
    max_pos = max(pos_map.keys())
    words = [pos_map.get(i, "") for i in range(max_pos + 1)]
    text = " ".join(w for w in words if w)
    return re.sub(r"\s+", " ", text).strip()


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def _clean_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_openalex(
    query: str,
    limit: int = 15,
    year_from: Optional[int] = None,
    year_to: Optional[int] = None,
    oa_only: bool = True,
    sort: str = "relevance",
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    filters: List[str] = []
    if oa_only:
        filters.append("is_oa:true")
    if year_from:
        filters.append(f"from_publication_date:{int(year_from)}-01-01")
    if year_to:
        filters.append(f"to_publication_date:{int(year_to)}-12-31")
    filters.append("has_abstract:true")

    sort_map = {
        "relevance": "relevance_score:desc",
        "recent": "publication_date:desc",
        "cited": "cited_by_count:desc",
    }
    params: Dict[str, Any] = {
        "search": query,
        "per-page": max(1, min(limit, 50)),
        "sort": sort_map.get(sort, "relevance_score:desc"),
        "select": (
            "id,doi,title,publication_year,publication_date,cited_by_count,"
            "open_access,primary_location,authorships,concepts,abstract_inverted_index"
        ),
    }
    if filters:
        params["filter"] = ",".join(filters)

    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
    try:
        raw = _http_get_text(url)
        data = json.loads(raw)
    except Exception as exc:
        return [], f"OpenAlex error: {exc}"

    papers: List[Dict[str, Any]] = []
    for item in data.get("results", []) or []:
        title = _clean_text(item.get("title") or "")
        if not title:
            continue
        abstract = _reconstruct_openalex_abstract(item.get("abstract_inverted_index"))
        oa_info = item.get("open_access") or {}
        primary = item.get("primary_location") or {}
        source_info = primary.get("source") or {}

        pdf_url = oa_info.get("oa_url") or primary.get("pdf_url") or ""
        landing_url = primary.get("landing_page_url") or item.get("doi") or item.get("id") or ""
        if pdf_url and not pdf_url.startswith("http"):
            pdf_url = ""

        authors = []
        for auth in (item.get("authorships") or [])[:6]:
            name = (auth.get("author") or {}).get("display_name")
            if name:
                authors.append(name)

        concepts = [
            c.get("display_name")
            for c in (item.get("concepts") or [])[:6]
            if c.get("display_name")
        ]

        doi = item.get("doi") or ""
        if doi.startswith("https://doi.org/"):
            doi_short = doi.replace("https://doi.org/", "")
        else:
            doi_short = doi

        papers.append(
            {
                "id": item.get("id") or _normalize_title(title),
                "title": title,
                "abstract": abstract,
                "authors": authors,
                "year": item.get("publication_year"),
                "date": item.get("publication_date") or "",
                "citations": item.get("cited_by_count") or 0,
                "is_open_access": bool(oa_info.get("is_oa", oa_only)),
                "oa_status": oa_info.get("oa_status") or ("open" if oa_only else "unknown"),
                "pdf_url": pdf_url,
                "url": landing_url or pdf_url,
                "doi": doi_short,
                "venue": source_info.get("display_name") or "OpenAlex",
                "topics": concepts,
                "source": "OpenAlex",
            }
        )
    return papers, None


def fetch_arxiv(
    query: str,
    limit: int = 12,
    year_from: Optional[int] = None,
    year_to: Optional[int] = None,
    sort: str = "relevance",
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    # Keep search query clean for arXiv Lucene syntax
    clean_q = re.sub(r"[^\w\s\-]", " ", query).strip()
    if not clean_q:
        return [], None
    tokens = [t for t in clean_q.split() if len(t) > 1][:8]
    search_expr = " AND ".join(f'all:"{t}"' if " " in t else f"all:{t}" for t in tokens[:4])
    if len(tokens) > 4:
        search_expr = f"all:{' '.join(tokens[:6])}"

    sort_by = "submittedDate" if sort == "recent" else "relevance"
    params = {
        "search_query": search_expr,
        "start": 0,
        "max_results": max(1, min(limit * 2 if (year_from or year_to) else limit, 40)),
        "sortBy": sort_by,
        "sortOrder": "descending",
    }
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(params)
    try:
        raw = _http_get_text(url)
        root = ET.fromstring(raw)
    except Exception as exc:
        return [], f"arXiv error: {exc}"

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    papers: List[Dict[str, Any]] = []
    for entry in root.findall("atom:entry", ns):
        title_el = entry.find("atom:title", ns)
        summary_el = entry.find("atom:summary", ns)
        id_el = entry.find("atom:id", ns)
        pub_el = entry.find("atom:published", ns)

        title = _clean_text(title_el.text if title_el is not None and title_el.text else "")
        abstract = _clean_text(summary_el.text if summary_el is not None and summary_el.text else "")
        if not title:
            continue

        pub_date = (pub_el.text or "")[:10] if pub_el is not None else ""
        year = int(pub_date[:4]) if pub_date[:4].isdigit() else None
        if year_from and year and year < year_from:
            continue
        if year_to and year and year > year_to:
            continue

        entry_id = (id_el.text or "").strip() if id_el is not None else ""
        pdf_url = ""
        landing_url = entry_id
        for link in entry.findall("atom:link", ns):
            href = link.attrib.get("href", "")
            ltype = link.attrib.get("type", "")
            ltitle = link.attrib.get("title", "")
            if ltitle == "pdf" or ltype == "application/pdf":
                pdf_url = href
            elif link.attrib.get("rel") == "alternate" and href:
                landing_url = href
        if not pdf_url and "/abs/" in entry_id:
            pdf_url = entry_id.replace("/abs/", "/pdf/") + ".pdf"

        authors = []
        for auth in entry.findall("atom:author", ns)[:6]:
            name_el = auth.find("atom:name", ns)
            if name_el is not None and name_el.text:
                authors.append(name_el.text.strip())

        cats = []
        for cat in entry.findall("atom:category", ns)[:5]:
            term = cat.attrib.get("term", "")
            if term:
                cats.append(term)

        papers.append(
            {
                "id": entry_id or _normalize_title(title),
                "title": title,
                "abstract": abstract,
                "authors": authors,
                "year": year,
                "date": pub_date,
                "citations": None,
                "is_open_access": True,
                "oa_status": "green",
                "pdf_url": pdf_url,
                "url": landing_url or pdf_url,
                "doi": "",
                "venue": "arXiv Preprint",
                "topics": cats,
                "source": "arXiv",
            }
        )
        if len(papers) >= limit:
            break
    return papers, None


def fetch_europepmc(
    query: str,
    limit: int = 12,
    year_from: Optional[int] = None,
    year_to: Optional[int] = None,
    oa_only: bool = True,
    sort: str = "relevance",
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    q_parts = [f"({query})"]
    if oa_only:
        q_parts.append("OPEN_ACCESS:y")
    if year_from or year_to:
        y1 = year_from or 1900
        y2 = year_to or 2030
        q_parts.append(f"PUB_YEAR:[{y1} TO {y2}]")

    params: Dict[str, Any] = {
        "query": " AND ".join(q_parts),
        "format": "json",
        "pageSize": max(1, min(limit, 30)),
        "resultType": "core",
    }
    if sort == "recent":
        params["sort"] = "P_PDATE_D desc"
    elif sort == "cited":
        params["sort"] = "CITED desc"

    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(params)
    try:
        raw = _http_get_text(url)
        data = json.loads(raw)
    except Exception as exc:
        return [], f"Europe PMC error: {exc}"

    results = ((data.get("resultList") or {}).get("result")) or []
    papers: List[Dict[str, Any]] = []
    for item in results:
        title = _clean_text(item.get("title") or "")
        abstract = _clean_text(item.get("abstractText") or "")
        if not title:
            continue

        year_str = str(item.get("pubYear") or "")
        year = int(year_str) if year_str.isdigit() else None
        pmcid = item.get("pmcid") or ""
        doi = item.get("doi") or ""
        pdf_url = ""
        landing_url = ""
        if pmcid:
            landing_url = f"https://europepmc.org/article/PMC/{pmcid}"
            pdf_url = f"https://europepmc.org/backend/ptpmcrender.fcgi?accid={pmcid}&blobtype=pdf"
        elif doi:
            landing_url = f"https://doi.org/{doi}"
        elif item.get("pmid"):
            landing_url = f"https://europepmc.org/article/MED/{item['pmid']}"

        author_str = item.get("authorString") or ""
        authors = [a.strip() for a in author_str.split(",") if a.strip()][:6]

        keywords = []
        kw_list = ((item.get("keywordList") or {}).get("keyword")) or []
        if isinstance(kw_list, list):
            keywords = [str(k).strip() for k in kw_list[:6] if str(k).strip()]

        papers.append(
            {
                "id": item.get("id") or pmcid or doi or _normalize_title(title),
                "title": title,
                "abstract": abstract,
                "authors": authors,
                "year": year,
                "date": item.get("firstPublicationDate") or (str(year) if year else ""),
                "citations": item.get("citedByCount") if item.get("citedByCount") is not None else 0,
                "is_open_access": item.get("isOpenAccess") == "Y" or oa_only,
                "oa_status": "open" if item.get("isOpenAccess") == "Y" else "unknown",
                "pdf_url": pdf_url,
                "url": landing_url or pdf_url,
                "doi": doi,
                "venue": item.get("journalTitle") or "Europe PMC",
                "topics": keywords,
                "source": "Europe PMC",
            }
        )
    return papers, None


def deduplicate_papers(papers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen_titles: set[str] = set()
    seen_dois: set[str] = set()
    unique: List[Dict[str, Any]] = []

    # Prefer papers with abstract and pdf_url
    def _quality(p: Dict[str, Any]) -> Tuple[int, int, int]:
        return (
            1 if p.get("abstract") else 0,
            1 if p.get("pdf_url") else 0,
            p.get("citations") or 0,
        )

    for p in sorted(papers, key=_quality, reverse=True):
        nt = _normalize_title(p.get("title") or "")
        doi = (p.get("doi") or "").lower().strip()
        if doi and doi in seen_dois:
            continue
        if nt and nt in seen_titles:
            continue
        if doi:
            seen_dois.add(doi)
        if nt:
            seen_titles.add(nt)
        unique.append(p)
    return unique


def crawl_papers(
    query: str,
    sources: Optional[List[str]] = None,
    limit_per_source: int = 12,
    year_from: Optional[int] = None,
    year_to: Optional[int] = None,
    oa_only: bool = True,
    sort: str = "relevance",
    use_cache: bool = True,
) -> Dict[str, Any]:
    active_sources = [s.lower() for s in (sources or ["openalex", "arxiv", "europepmc"])]
    cache_key = json.dumps(
        {
            "q": query.strip().lower(),
            "s": sorted(active_sources),
            "l": limit_per_source,
            "yf": year_from,
            "yt": year_to,
            "oa": oa_only,
            "sort": sort,
        },
        sort_keys=True,
    )
    if use_cache:
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

    all_papers: List[Dict[str, Any]] = []
    errors: List[str] = []
    source_counts: Dict[str, int] = {}

    tasks = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        if "openalex" in active_sources:
            tasks[
                executor.submit(
                    fetch_openalex, query, limit_per_source, year_from, year_to, oa_only, sort
                )
            ] = "OpenAlex"
        if "arxiv" in active_sources:
            tasks[
                executor.submit(fetch_arxiv, query, limit_per_source, year_from, year_to, sort)
            ] = "arXiv"
        if "europepmc" in active_sources:
            tasks[
                executor.submit(
                    fetch_europepmc, query, limit_per_source, year_from, year_to, oa_only, sort
                )
            ] = "Europe PMC"

        for future in concurrent.futures.as_completed(tasks):
            src_name = tasks[future]
            try:
                papers, err = future.result()
                source_counts[src_name] = len(papers)
                all_papers.extend(papers)
                if err:
                    errors.append(err)
            except Exception as exc:
                source_counts[src_name] = 0
                errors.append(f"{src_name} failed: {exc}")

    deduped = deduplicate_papers(all_papers)

    if sort == "recent":
        deduped.sort(key=lambda p: (p.get("year") or 0, p.get("date") or ""), reverse=True)
    elif sort == "cited":
        deduped.sort(key=lambda p: (p.get("citations") or -1), reverse=True)

    result = {
        "query": query,
        "papers": deduped,
        "source_counts": source_counts,
        "errors": errors,
        "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    if use_cache and deduped:
        _cache_set(cache_key, result)
    return result


def discover_general(
    domain: str = "all",
    year_from: int = 2023,
    limit_per_source: int = 10,
    sort: str = "recent",
) -> Dict[str, Any]:
    domain_key = domain if domain in GENERAL_DOMAINS else "all"
    meta = GENERAL_DOMAINS[domain_key]

    if domain_key == "all":
        # Fetch a balanced sample focused on CV and Fractional DL / ML / Optimization
        sub_queries = [
            "computer vision deep learning open challenge future work",
            "fractional gradient descent fractional-order optimization neural network",
            "fractional-order deep learning machine learning limitation future research",
        ]
        combined: List[Dict[str, Any]] = []
        errors: List[str] = []
        source_counts: Dict[str, int] = {"OpenAlex": 0, "arXiv": 0, "Europe PMC": 0}
        per_sub = max(4, limit_per_source // 2 + 2)
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            futs = [
                executor.submit(
                    crawl_papers,
                    q,
                    ["openalex", "arxiv", "europepmc"],
                    per_sub,
                    year_from,
                    None,
                    True,
                    sort,
                )
                for q in sub_queries
            ]
            for f in concurrent.futures.as_completed(futs):
                res = f.result()
                combined.extend(res["papers"])
                errors.extend(res["errors"])
                for k, v in res["source_counts"].items():
                    source_counts[k] = source_counts.get(k, 0) + v
        deduped = deduplicate_papers(combined)
        if sort == "recent":
            deduped.sort(key=lambda p: (p.get("year") or 0, p.get("date") or ""), reverse=True)
        elif sort == "cited":
            deduped.sort(key=lambda p: (p.get("citations") or -1), reverse=True)
        return {
            "query": meta["label_en"],
            "domain": domain_key,
            "papers": deduped,
            "source_counts": source_counts,
            "errors": errors,
            "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

    res = crawl_papers(
        query=meta["query"],
        sources=["openalex", "arxiv", "europepmc"],
        limit_per_source=limit_per_source,
        year_from=year_from,
        year_to=None,
        oa_only=True,
        sort=sort,
    )
    res["domain"] = domain_key
    res["query"] = meta["label_en"]
    return res
