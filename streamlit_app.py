"""
Streamlit Web App for the Open Research & Gap Crawler (CV & Fractional focus).
Deploy directly on Streamlit Community Cloud with main file: streamlit_app.py
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import streamlit as st

import crawler
import gap_analyzer
from server import _build_csv_report, _build_markdown_report

st.set_page_config(
    page_title="Open Research & Gap Crawler | CV & Fractional",
    page_icon="◎",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle RTL-friendly polish while keeping English paper abstracts LTR
st.markdown(
    """
    <style>
      .rtl-block { direction: rtl; text-align: right; }
      .gap-card {
        border: 1px solid rgba(148, 163, 184, 0.25);
        border-radius: 12px;
        padding: 14px 16px;
        margin-bottom: 12px;
        background: rgba(30, 41, 59, 0.35);
      }
      .gap-sentence {
        direction: ltr;
        text-align: left;
        font-size: 1rem;
        line-height: 1.55;
        margin: 8px 0;
      }
      .paper-meta {
        direction: ltr;
        text-align: left;
        font-size: 0.85rem;
        opacity: 0.8;
      }
      .badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        margin-right: 6px;
        margin-bottom: 4px;
        background: rgba(79, 140, 255, 0.18);
        color: #93c5fd;
        border: 1px solid rgba(79, 140, 255, 0.35);
      }
      .badge-open_challenge { background: rgba(244,63,94,.18); color:#fda4af; border-color: rgba(244,63,94,.4); }
      .badge-data_gap { background: rgba(245,158,11,.18); color:#fcd34d; border-color: rgba(245,158,11,.4); }
      .badge-limitation { background: rgba(167,139,250,.18); color:#ddd6fe; border-color: rgba(167,139,250,.4); }
      .badge-future_work { background: rgba(45,212,191,.18); color:#99f6e4; border-color: rgba(45,212,191,.4); }
      .tag-pill {
        display: inline-block;
        padding: 4px 10px;
        margin: 3px;
        border-radius: 999px;
        font-size: 0.82rem;
        background: rgba(148,163,184,0.14);
        border: 1px solid rgba(148,163,184,0.28);
      }
    </style>
    """,
    unsafe_allow_html=True,
)

PRESET_TOPICS = [
    "fractional gradient descent deep learning optimization",
    "fractional-order neural network backpropagation",
    "fractional calculus machine learning convergence",
    "fractional-order Adam SGD optimizer",
    "fractional CNN image classification segmentation",
    "computer vision transformer segmentation open challenge",
]


@st.cache_data(ttl=300, show_spinner=False)
def cached_discover(domain: str, year_from: int, limit: int, sort: str) -> Dict[str, Any]:
    raw = crawler.discover_general(
        domain=domain,
        year_from=year_from,
        limit_per_source=limit,
        sort=sort,
    )
    analysis = gap_analyzer.analyze_corpus(raw["papers"], query=raw["query"])
    return {**raw, **analysis}


@st.cache_data(ttl=300, show_spinner=False)
def cached_search(
    query: str,
    sources_tuple: tuple[str, ...],
    limit: int,
    year_from: Optional[int],
    year_to: Optional[int],
    sort: str,
) -> Dict[str, Any]:
    raw = crawler.crawl_papers(
        query=query,
        sources=list(sources_tuple),
        limit_per_source=limit,
        year_from=year_from,
        year_to=year_to,
        oa_only=True,
        sort=sort,
        use_cache=False,  # handled by st.cache_data
    )
    analysis = gap_analyzer.analyze_corpus(raw["papers"], query=query)
    return {**raw, **analysis}


def _safe_html(text: Any) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def main() -> None:
    st.markdown(
        """
        <div class="rtl-block">
          <h1 style="margin-bottom:4px;">◎ كراولر الأبحاث والفجوات البحثية</h1>
          <p style="opacity:0.78;margin-top:0;">
            Open-Access Research &amp; Gap Crawler — <b>CV &amp; Fractional DL / ML / Optimization</b>
            &nbsp;|&nbsp; OpenAlex • arXiv • Europe PMC
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if "results" not in st.session_state:
        st.session_state["results"] = None

    with st.sidebar:
        st.markdown("### ⚙️ إعدادات البحث")
        mode = st.radio(
            "وضع التشغيل",
            ["استكشاف عام (CV & Fractional)", "بحث حسب التوبيك (Topic Gaps)"],
            index=0,
        )

        if mode.startswith("استكشاف"):
            domain_keys = list(crawler.GENERAL_DOMAINS.keys())
            domain = st.selectbox(
                "المجال",
                domain_keys,
                format_func=lambda k: crawler.GENERAL_DOMAINS[k]["label_ar"],
                index=0,
            )
            year_from = st.number_input("من سنة", min_value=2000, max_value=2027, value=2023, step=1)
            limit = st.slider("عدد الأبحاث لكل مصدر", min_value=4, max_value=25, value=10)
            sort = st.selectbox(
                "الترتيب",
                ["recent", "cited", "relevance"],
                format_func=lambda s: {"recent": "الأحدث أولاً", "cited": "الأكثر استشهاداً", "relevance": "الأكثر صلة"}[s],
            )
            run_clicked = st.button("🚀 استكشف الأبحاث والجابس", type="primary", use_container_width=True)
            if run_clicked:
                with st.spinner("جاري جلب الأبحاث من OpenAlex و arXiv و Europe PMC واستخراج الفجوات..."):
                    st.session_state["results"] = cached_discover(domain, int(year_from), int(limit), sort)
        else:
            preset = st.selectbox(
                "اقتراحات سريعة (CV / Fractional)",
                ["(اكتب توبيك بنفسك)"] + PRESET_TOPICS,
                index=0,
            )
            default_q = "" if preset.startswith("(") else preset
            query = st.text_input(
                "التوبيك (يفضّل بالإنجليزي)",
                value=default_q,
                placeholder="e.g. fractional calculus image denoising",
            )
            sources = st.multiselect(
                "المصادر المفتوحة",
                ["openalex", "arxiv", "europepmc"],
                default=["openalex", "arxiv", "europepmc"],
                format_func=lambda s: {"openalex": "OpenAlex", "arxiv": "arXiv", "europepmc": "Europe PMC"}[s],
            )
            col_y1, col_y2 = st.columns(2)
            with col_y1:
                use_yf = st.checkbox("من سنة", value=False)
                year_from = st.number_input("السنة من", 1990, 2027, 2021, disabled=not use_yf)
            with col_y2:
                use_yt = st.checkbox("إلى سنة", value=False)
                year_to = st.number_input("السنة إلى", 1990, 2027, 2026, disabled=not use_yt)
            limit = st.slider("عدد الأبحاث لكل مصدر", min_value=3, max_value=30, value=12)
            sort = st.selectbox(
                "الترتيب",
                ["relevance", "recent", "cited"],
                format_func=lambda s: {"relevance": "الأكثر صلة", "recent": "الأحدث أولاً", "cited": "الأكثر استشهاداً"}[s],
            )
            run_clicked = st.button("🔎 ابحث واستخرج الجابس", type="primary", use_container_width=True)
            if run_clicked:
                if not query.strip():
                    st.warning("من فضلك اكتب التوبيك اللي عايز تبحث عنه.")
                elif not sources:
                    st.warning("اختار مصدر واحد على الأقل.")
                else:
                    with st.spinner("جاري البحث واستخراج الفجوات البحثية..."):
                        st.session_state["results"] = cached_search(
                            query.strip(),
                            tuple(sorted(sources)),
                            int(limit),
                            int(year_from) if use_yf else None,
                            int(year_to) if use_yt else None,
                            sort,
                        )

        data = st.session_state.get("results")
        if data and data.get("papers"):
            st.divider()
            st.markdown("### 📥 تصدير التقرير")
            st.download_button(
                "تحميل تقرير Markdown",
                data=_build_markdown_report(data),
                file_name="research_report.md",
                mime="text/markdown",
                use_container_width=True,
            )
            st.download_button(
                "تحميل الفجوات CSV",
                data=_build_csv_report(data, "gaps"),
                file_name="research_gaps.csv",
                mime="text/csv",
                use_container_width=True,
            )
            st.download_button(
                "تحميل الأبحاث CSV",
                data=_build_csv_report(data, "papers"),
                file_name="research_papers.csv",
                mime="text/csv",
                use_container_width=True,
            )
            st.download_button(
                "تحميل JSON كامل",
                data=json.dumps(data, ensure_ascii=False, indent=2),
                file_name="research_report.json",
                mime="application/json",
                use_container_width=True,
            )

    data = st.session_state.get("results")
    if not data:
        st.info(
            "👈 اختار من القائمة الجانبية **استكشاف عام (CV & Fractional)** أو **بحث حسب التوبيك** واضغط الزر علشان تبدأ جلب الأبحاث المفتوحة واستخراج الفجوات البحثية."
        )
        return

    if data.get("errors"):
        st.warning("تنبيه من بعض المصادر: " + " | ".join(data["errors"]))

    stats = data.get("stats") or {}
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("أبحاث مفتوحة", stats.get("total_papers", 0))
    c2.metric("فجوات بحثية مستخرجة", stats.get("total_gaps", 0))
    c3.metric("تحديات مفتوحة", stats.get("open_challenges", 0))
    c4.metric("أبحاث بـ PDF مباشر", stats.get("papers_with_pdf", 0))

    st.caption(f"Topic / Domain: **{data.get('query', '')}** • Fetched at: {data.get('fetched_at', '')}")

    tab_gaps, tab_papers, tab_insights = st.tabs(
        [
            f"🧩 الفجوات البحثية ({stats.get('total_gaps', 0)})",
            f"📄 الأبحاث المفتوحة ({stats.get('total_papers', 0)})",
            "📊 تحليل الفجوات العام (Insights)",
        ]
    )

    with tab_gaps:
        gaps: List[Dict[str, Any]] = data.get("gaps") or []
        if not gaps:
            st.info("مفيش فجوات بحثية صريحة اتلقت في الـ abstracts الحالية. جرب توسّع عدد الأبحاث أو تغيّر الكلمات.")
        else:
            fcol1, fcol2 = st.columns([1, 2])
            with fcol1:
                cat_choice = st.selectbox(
                    "تصنيف الفجوة",
                    ["all", "open_challenge", "data_gap", "limitation", "future_work"],
                    format_func=lambda k: {
                        "all": "الكل",
                        "open_challenge": "تحدي مفتوح (Open Challenge)",
                        "data_gap": "فجوة بيانات (Data Gap)",
                        "limitation": "قيود منهجية (Limitation)",
                        "future_work": "اتجاه مستقبلي (Future Work)",
                    }[k],
                )
            with fcol2:
                local_q = st.text_input("تصفية سريعة داخل الفجوات", placeholder="keyword...")

            filtered_gaps = [
                g
                for g in gaps
                if (cat_choice == "all" or g["category"] == cat_choice)
                and (
                    not local_q.strip()
                    or local_q.strip().lower()
                    in f"{g['sentence']} {g['paper_title']} {' '.join(g.get('triggers') or [])}".lower()
                )
            ]

            for g in filtered_gaps:
                triggers_html = "".join(
                    f'<span class="badge">{_safe_html(t)}</span>' for t in (g.get("triggers") or [])
                )
                links = []
                if g.get("paper_url"):
                    links.append(f'<a href="{_safe_html(g["paper_url"])}" target="_blank">🔗 Open Paper</a>')
                if g.get("paper_pdf_url"):
                    links.append(f'<a href="{_safe_html(g["paper_pdf_url"])}" target="_blank">📄 Free PDF</a>')
                links_html = " &nbsp;|&nbsp; ".join(links)

                st.markdown(
                    f"""
                    <div class="gap-card">
                      <div>
                        <span class="badge badge-{_safe_html(g['category'])}">{_safe_html(g['category_label_ar'])} • {_safe_html(g['category_label_en'])}</span>
                        <span class="badge">{_safe_html(g['paper_source'])}</span>
                        {triggers_html}
                        <span style="float:right;font-size:0.82rem;opacity:0.8;">Confidence: {_safe_html(g['confidence'])}%</span>
                      </div>
                      <p class="gap-sentence">“{_safe_html(g['sentence'])}”</p>
                      <div class="paper-meta">
                        <b>Paper:</b> {_safe_html(g['paper_title'])} ({_safe_html(g.get('paper_year') or 'n.d.')})
                        &nbsp;&nbsp; {links_html}
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with tab_papers:
        papers: List[Dict[str, Any]] = data.get("papers") or []
        pcol1, pcol2 = st.columns([1, 1])
        with pcol1:
            src_choice = st.selectbox("المصدر", ["all", "OpenAlex", "arXiv", "Europe PMC"])
        with pcol2:
            only_gaps = st.checkbox("اعرض الأبحاث التي تحتوي على فجوات فقط", value=False)

        filtered_papers = [
            p
            for p in papers
            if (src_choice == "all" or p.get("source") == src_choice)
            and (not only_gaps or (p.get("gap_count") or 0) > 0)
        ]

        for p in filtered_papers:
            authors = ", ".join((p.get("authors") or [])[:5]) or "Unknown authors"
            cites = f" | Citations: {p['citations']}" if p.get("citations") is not None else ""
            with st.expander(f"[{p.get('source')}] {p.get('title')} ({p.get('year') or 'n.d.'}) — {p.get('gap_count', 0)} gaps"):
                st.markdown(f"**Authors:** {authors}")
                st.markdown(f"**Venue:** {p.get('venue', '')}{cites}")
                if p.get("doi"):
                    st.markdown(f"**DOI:** `{p['doi']}`")
                lcols = st.columns([1, 1, 4])
                if p.get("url"):
                    lcols[0].link_button("🔗 فتح البحث", p["url"])
                if p.get("pdf_url"):
                    lcols[1].link_button("📄 PDF مباشر", p["pdf_url"])
                st.markdown("**Abstract:**")
                st.write(p.get("abstract") or "No abstract provided.")
                if p.get("gaps"):
                    st.markdown("**Extracted Gaps:**")
                    for g in p["gaps"]:
                        st.markdown(f"- **[{g['category_label_en']}]** ({g['confidence']}%) {g['sentence']}")

    with tab_insights:
        insights = data.get("insights") or {}
        if insights.get("temporal_insight"):
            st.info(insights["temporal_insight"])

        icol1, icol2 = st.columns(2)
        with icol1:
            st.markdown("#### 💡 أسئلة بحثية مقترحة (Gap-Driven)")
            for q in insights.get("suggested_questions") or []:
                st.markdown(f"- **{q.get('type', 'Idea')}:** {q.get('question', '')}")

            st.markdown("#### 🔬 موضوعات فرعية قليلة الدراسة")
            under = insights.get("under_explored_topics") or []
            if under:
                tags_html = "".join(
                    f'<span class="tag-pill">{_safe_html(t["term"])} ({t["count"]})</span>'
                    for t in under
                )
                st.markdown(f'<div style="direction:ltr;text-align:left;">{tags_html}</div>', unsafe_allow_html=True)
            else:
                st.caption("محتاج على الأقل 5 أبحاث لاكتشاف الموضوعات الفرعية النادرة.")

        with icol2:
            st.markdown("#### توزيع الفجوات حسب التصنيف")
            cats = insights.get("categories") or []
            if cats:
                st.bar_chart({c["label_en"]: c["count"] for c in cats})

            st.markdown("#### توزيع الأبحاث حسب سنة النشر")
            yrs = insights.get("year_distribution") or []
            if yrs:
                st.bar_chart({str(y["year"]): y["count"] for y in yrs})


if __name__ == "__main__":
    main()
