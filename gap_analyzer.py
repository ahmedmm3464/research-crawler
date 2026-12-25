"""
Research Gap Analyzer — Extracts explicit research gaps, open challenges,
data/empirical gaps, methodological limitations, and future work directions
from open-access paper abstracts, plus cross-paper macro gap synthesis.
"""

from __future__ import annotations

import collections
import re
from typing import Any, Dict, List, Tuple

# Weighted regex patterns per gap category
GAP_PATTERNS: Dict[str, Dict[str, Any]] = {
    "open_challenge": {
        "label_en": "Open Challenge",
        "label_ar": "تحدي مفتوح / غير مستكشف",
        "patterns": [
            (r"\bresearch gap(s)?\b", 4.0, "research gap"),
            (r"\bgap(s)? in (the )?(literature|knowledge|understanding|research)\b", 4.0, "gap in literature"),
            (r"\bopen (question|challenge|problem|issue)(s)?\b", 3.5, "open challenge"),
            (r"\bremains? (unexplored|unclear|unknown|unsolved|unresolved|understudied|elusive|challenging|an open)\b", 3.5, "remains unexplored/unclear"),
            (r"\blittle is known\b", 3.5, "little is known"),
            (r"\bpoorly understood\b", 3.2, "poorly understood"),
            (r"\brarely (studied|explored|investigated|addressed)\b", 3.2, "rarely studied"),
            (r"\bunder-?studied\b|\bunder-?explored\b", 3.2, "understudied/underexplored"),
            (r"\bnot yet (been )?(fully )?(understood|explored|investigated|addressed|resolved|established)\b", 3.0, "not yet addressed"),
            (r"\byet to be (fully )?(explored|understood|investigated|established|determined)\b", 3.0, "yet to be explored"),
            (r"\black of consensus\b", 2.8, "lack of consensus"),
            (r"\bstill lacking\b", 2.6, "still lacking"),
            (r"\bfew studies\b", 2.5, "few studies"),
            (r"\bno comprehensive\b|\blimited understanding\b", 2.6, "limited understanding"),
            (r"\bunanswered\b", 2.8, "unanswered"),
            (r"\bhowever,\b.{0,80}\b(unknown|unclear|limited|lack|rarely|few|challenging)\b", 2.5, "contrastive gap"),
        ],
    },
    "data_gap": {
        "label_en": "Data / Empirical Gap",
        "label_ar": "فجوة بيانات / تحقق عملي",
        "patterns": [
            (r"\black of (large-?scale |labeled |annotated |real-?world |standardized |quality |available )?(data|datasets?|benchmarks?|empirical evidence|evaluation|validation)\b", 3.8, "lack of data/benchmark"),
            (r"\blimited (data|datasets?|sample size|empirical evidence|generalizability|external validation)\b", 3.4, "limited data/sample"),
            (r"\bscarce (data|evidence|resources?|datasets?)\b", 3.4, "scarce data"),
            (r"\bsmall sample( size)?\b", 2.8, "small sample"),
            (r"\breal-?world (data|validation|evaluation|deployment|settings?)\b", 2.4, "real-world validation"),
            (r"\bcross-?(cultural|lingual|domain|population|institutional)\b", 2.5, "cross-domain/population"),
            (r"\bdiverse populations?\b|\bunderrepresented\b", 2.8, "underrepresented populations"),
            (r"\bimbalanced (data|datasets?|classes?)\b|\bdata scarcity\b", 2.8, "data scarcity/imbalance"),
            (r"\bgeneraliz(e|ation|ability) (to|across|remains|is limited)\b", 2.6, "generalization gap"),
            (r"\binsufficient (data|evidence|sample|validation)\b", 3.0, "insufficient evidence"),
            (r"\bmissing data\b|\bno standard benchmark\b", 2.8, "missing data/benchmark"),
        ],
    },
    "limitation": {
        "label_en": "Methodological Limitation",
        "label_ar": "قيود منهجية وتقنية",
        "patterns": [
            (r"\blimitation(s)? (of|include|remain|is|are)\b|\bkey limitation\b|\bmajor limitation\b", 3.5, "explicit limitation"),
            (r"\blimited to\b", 2.6, "limited to"),
            (r"\bfails? to\b|\bstruggles? to\b|\bunable to\b", 2.8, "fails/struggles to"),
            (r"\bbottleneck(s)?\b", 2.6, "bottleneck"),
            (r"\bcomputational (cost|complexity|burden|overhead)\b", 2.5, "computational cost"),
            (r"\bscalability (issue|challenge|limitation|remains)\b|\bhard to scale\b", 2.7, "scalability limitation"),
            (r"\bshortcoming(s)?\b|\bdrawback(s)?\b|\bweakness(es)?\b", 2.8, "shortcoming/drawback"),
            (r"\bdoes not (fully )?(account for|capture|address|consider)\b", 3.0, "does not account for"),
            (r"\bcannot (adequately |fully )?(handle|capture|explain|predict|address)\b", 2.8, "cannot handle"),
            (r"\bsuffer(s)? from\b", 2.4, "suffers from"),
            (r"\btrade-?off(s)?\b", 2.0, "trade-off"),
            (r"\bbias(es)?\b.{0,50}\b(remain|issue|concern|limit|affect|exist)\b", 2.6, "bias limitation"),
        ],
    },
    "future_work": {
        "label_en": "Future Direction",
        "label_ar": "اتجاه بحثي مستقبلي",
        "patterns": [
            (r"\bfuture (work|research|studies|investigations?|directions?)\b", 3.6, "future work/research"),
            (r"\bfurther (research|investigation|study|studies|work|validation|exploration)\b", 3.2, "further research"),
            (r"\bremains? to be (investigated|explored|seen|determined|evaluated|validated|tested)\b", 3.4, "remains to be investigated"),
            (r"\bwarrants? further\b", 3.3, "warrants further study"),
            (r"\bpromising (avenue|direction)(s)?\b", 2.8, "promising direction"),
            (r"\bneeds? to be (addressed|investigated|explored|developed|validated|improved)\b", 3.0, "needs to be addressed"),
            (r"\bshould (investigate|explore|examine|address|focus on|evaluate)\b", 2.7, "should investigate"),
            (r"\bnext step(s)?\b", 2.3, "next steps"),
            (r"\bcall(s)? for (further|more|future|new)\b", 2.9, "calls for more research"),
            (r"\bpaves? the way\b|\bopens? (new )?(avenues|opportunities)\b", 2.4, "opens new avenues"),
        ],
    },
}

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have",
    "has", "had", "not", "but", "can", "into", "their", "they", "them", "these", "those",
    "which", "when", "where", "while", "also", "more", "most", "such", "than", "then",
    "both", "between", "through", "using", "used", "use", "based", "paper", "study",
    "studies", "results", "show", "shows", "shown", "proposed", "propose", "method",
    "methods", "approach", "approaches", "model", "models", "data", "analysis", "research",
    "work", "high", "low", "new", "two", "one", "three", "may", "will", "would", "could",
    "should", "our", "its", "over", "under", "about", "across", "within", "without",
    "however", "therefore", "thus", "moreover", "furthermore", "including", "important",
    "significant", "significantly", "different", "well", "many", "some", "all", "each",
    "other", "into", "onto", "upon", "being", "been", "only", "very", "often", "even",
    "well", "performance", "system", "systems", "framework", "novel", "recent", "existing",
    "current", "present", "provide", "provides", "demonstrate", "demonstrates", "evaluate",
    "evaluated", "evaluation", "experiment", "experiments", "experimental", "task", "tasks",
    "problem", "problems", "time", "large", "small", "first", "second", "finding", "findings",
}


def split_sentences(text: str) -> List[str]:
    if not text:
        return []
    # Protect common abbreviations
    protected = text
    for abbr in ("et al.", "e.g.", "i.e.", "vs.", "Fig.", "Dr.", "Prof.", "Eq."):
        protected = protected.replace(abbr, abbr.replace(".", "<DOT>"))
    raw = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", protected)
    sentences = []
    for s in raw:
        s = s.replace("<DOT>", ".").strip()
        if 35 <= len(s) <= 650:
            sentences.append(s)
    return sentences


def extract_gaps_from_paper(paper: Dict[str, Any]) -> List[Dict[str, Any]]:
    abstract = paper.get("abstract") or ""
    if not abstract:
        return []

    sentences = split_sentences(abstract)
    extracted: List[Dict[str, Any]] = []
    seen_sentences: set[str] = set()

    for sent in sentences:
        sent_low = sent.lower()
        best_cat = None
        best_score = 0.0
        matched_triggers: List[str] = []

        for cat_key, meta in GAP_PATTERNS.items():
            cat_score = 0.0
            cat_triggers: List[str] = []
            for pattern, weight, label in meta["patterns"]:
                if re.search(pattern, sent_low, flags=re.IGNORECASE):
                    cat_score += weight
                    if label not in cat_triggers:
                        cat_triggers.append(label)
            if cat_score > best_score:
                best_score = cat_score
                best_cat = cat_key
                matched_triggers = cat_triggers

        if best_cat and best_score >= 2.4:
            norm = re.sub(r"\s+", " ", sent_low).strip()
            if norm in seen_sentences:
                continue
            seen_sentences.add(norm)
            confidence = min(99, int(round(min(best_score / 7.5, 1.0) * 60 + 38)))
            extracted.append(
                {
                    "sentence": sent,
                    "category": best_cat,
                    "category_label_en": GAP_PATTERNS[best_cat]["label_en"],
                    "category_label_ar": GAP_PATTERNS[best_cat]["label_ar"],
                    "score": round(best_score, 2),
                    "confidence": confidence,
                    "triggers": matched_triggers[:4],
                    "paper_id": paper.get("id"),
                    "paper_title": paper.get("title"),
                    "paper_year": paper.get("year"),
                    "paper_url": paper.get("url"),
                    "paper_pdf_url": paper.get("pdf_url"),
                    "paper_source": paper.get("source"),
                    "paper_citations": paper.get("citations"),
                    "topics": (paper.get("topics") or [])[:4],
                }
            )

    # Keep highest-scoring gaps per paper first
    extracted.sort(key=lambda g: g["score"], reverse=True)
    return extracted[:5]


def _extract_keywords(papers: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    topic_counter: collections.Counter[str] = collections.Counter()
    word_counter: collections.Counter[str] = collections.Counter()

    for p in papers:
        seen_topics = set()
        for t in p.get("topics") or []:
            tl = t.strip()
            if len(tl) > 2 and tl.lower() not in seen_topics:
                seen_topics.add(tl.lower())
                topic_counter[tl] += 1

        text = f"{p.get('title', '')} {p.get('abstract', '')}".lower()
        words = re.findall(r"\b[a-z][a-z\-]{3,22}\b", text)
        for w in set(words):
            if w not in STOPWORDS and not w.endswith(("tionally",)):
                word_counter[w] += 1

    # Dominant topics/terms
    dominant = [
        {"term": term, "count": count}
        for term, count in topic_counter.most_common(12)
    ]
    if len(dominant) < 6:
        for w, c in word_counter.most_common(12):
            if all(d["term"].lower() != w.lower() for d in dominant):
                dominant.append({"term": w, "count": c})
            if len(dominant) >= 12:
                break

    # Under-explored subtopics (appear in 1-2 papers when enough papers exist, preferring multi-word topics)
    under_explored: List[Dict[str, Any]] = []
    if len(papers) >= 5:
        for term, count in topic_counter.items():
            if count <= 2 and len(term) > 3 and not re.match(r"^[a-z]{2,3}\.[A-Z]{2}$", term):
                under_explored.append({"term": term, "count": count})
        under_explored.sort(key=lambda x: (x["count"], -len(x["term"])))
        under_explored = under_explored[:12]

    return dominant, under_explored


def _build_suggested_questions(
    query: str,
    gaps: List[Dict[str, Any]],
    under_explored: List[Dict[str, Any]],
    category_counts: Dict[str, int],
) -> List[Dict[str, str]]:
    suggestions: List[Dict[str, str]] = []
    topic_label = query if query else "this domain"

    if category_counts.get("data_gap", 0) > 0:
        suggestions.append(
            {
                "type": "Data & Benchmark Gap",
                "question": f"How can standardized, real-world open benchmarks be created to evaluate {topic_label} across diverse scenarios?",
            }
        )
    if category_counts.get("limitation", 0) > 0:
        suggestions.append(
            {
                "type": "Methodological Gap",
                "question": f"Which architectural or methodological trade-offs currently limit scalability and reliability in {topic_label}?",
            }
        )
    if category_counts.get("open_challenge", 0) > 0:
        suggestions.append(
            {
                "type": "Open Challenge",
                "question": f"What foundational open questions in {topic_label} remain unresolved despite recent open-access publications?",
            }
        )
    if len(under_explored) >= 2:
        t1 = under_explored[0]["term"]
        t2 = under_explored[1]["term"]
        suggestions.append(
            {
                "type": "Cross-Topic Opportunity",
                "question": f"How does integrating '{t1}' with '{t2}' open new research directions in {topic_label}?",
            }
        )
    if len(gaps) > 0 and gaps[0].get("topics"):
        top_t = gaps[0]["topics"][0]
        suggestions.append(
            {
                "type": "High-Priority Follow-up",
                "question": f"Based on the highest-confidence extracted gap around '{top_t}', what controlled experiments could close it?",
            }
        )
    return suggestions[:5]


def analyze_corpus(papers: List[Dict[str, Any]], query: str = "") -> Dict[str, Any]:
    all_gaps: List[Dict[str, Any]] = []
    papers_with_gaps = 0
    with_pdf = 0
    year_counts: collections.Counter[int] = collections.Counter()
    category_counts: Dict[str, int] = {k: 0 for k in GAP_PATTERNS.keys()}

    enriched_papers: List[Dict[str, Any]] = []
    for p in papers:
        p_gaps = extract_gaps_from_paper(p)
        if p_gaps:
            papers_with_gaps += 1
        if p.get("pdf_url"):
            with_pdf += 1
        if p.get("year"):
            year_counts[int(p["year"])] += 1
        for g in p_gaps:
            category_counts[g["category"]] = category_counts.get(g["category"], 0) + 1
            all_gaps.append(g)

        p_copy = dict(p)
        p_copy["gaps"] = p_gaps
        p_copy["gap_count"] = len(p_gaps)
        enriched_papers.append(p_copy)

    all_gaps.sort(key=lambda g: (g["score"], g.get("paper_year") or 0), reverse=True)

    dominant_topics, under_explored_topics = _extract_keywords(enriched_papers)

    year_distribution = [
        {"year": y, "count": year_counts[y]} for y in sorted(year_counts.keys())
    ]

    # Temporal gap check
    temporal_insight = ""
    if year_distribution:
        recent_count = sum(x["count"] for x in year_distribution if x["year"] >= 2024)
        total_dated = sum(x["count"] for x in year_distribution)
        oldest = year_distribution[0]["year"]
        newest = year_distribution[-1]["year"]
        ratio = (recent_count / total_dated) if total_dated else 0
        if ratio < 0.35:
            temporal_insight = (
                f"Temporal gap detected: Only {recent_count} of {total_dated} dated papers "
                f"are from 2024 or later (range: {oldest}–{newest}). This topic may be due for fresh replication and updated open-access studies."
            )
        else:
            temporal_insight = (
                f"Active research wave: {recent_count} of {total_dated} dated papers "
                f"are from 2024+ (range: {oldest}–{newest}), with {len(all_gaps)} explicit gaps still highlighted by authors."
            )

    suggested_questions = _build_suggested_questions(
        query, all_gaps, under_explored_topics, category_counts
    )

    category_meta = [
        {
            "key": k,
            "label_en": meta["label_en"],
            "label_ar": meta["label_ar"],
            "count": category_counts.get(k, 0),
        }
        for k, meta in GAP_PATTERNS.items()
    ]

    return {
        "papers": enriched_papers,
        "gaps": all_gaps,
        "stats": {
            "total_papers": len(enriched_papers),
            "papers_with_gaps": papers_with_gaps,
            "papers_with_pdf": with_pdf,
            "total_gaps": len(all_gaps),
            "open_challenges": category_counts.get("open_challenge", 0),
            "data_gaps": category_counts.get("data_gap", 0),
            "limitations": category_counts.get("limitation", 0),
            "future_work": category_counts.get("future_work", 0),
        },
        "insights": {
            "categories": category_meta,
            "dominant_topics": dominant_topics,
            "under_explored_topics": under_explored_topics,
            "year_distribution": year_distribution,
            "temporal_insight": temporal_insight,
            "suggested_questions": suggested_questions,
        },
    }
