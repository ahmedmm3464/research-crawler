(() => {
  let currentData = null;
  let currentDomain = "all";
  let currentGapCat = "all";
  let currentPaperSrc = "all";

  const $ = (id) => document.getElementById(id);

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showLoading(show) {
    $("loadingOverlay").classList.toggle("hidden", !show);
  }

  function showBanner(msg) {
    const el = $("statusBanner");
    if (!msg) {
      el.classList.add("hidden");
      el.textContent = "";
      return;
    }
    el.textContent = msg;
    el.classList.remove("hidden");
  }

  function setExportsEnabled(enabled) {
    $("exportMd").disabled = !enabled;
    $("exportCsvGaps").disabled = !enabled;
    $("exportJson").disabled = !enabled;
  }

  // Theme toggle
  $("themeToggle").addEventListener("click", () => {
    const isLight = document.body.classList.toggle("light");
    $("themeToggle").textContent = isLight ? "☀️ المظهر" : "🌙 المظهر";
  });

  // Mode toggle
  $("modeDiscover").addEventListener("click", () => {
    $("modeDiscover").classList.add("active");
    $("modeSearch").classList.remove("active");
    $("discoverControls").classList.remove("hidden");
    $("searchControls").classList.add("hidden");
  });

  $("modeSearch").addEventListener("click", () => {
    $("modeSearch").classList.add("active");
    $("modeDiscover").classList.remove("active");
    $("searchControls").classList.remove("hidden");
    $("discoverControls").classList.add("hidden");
    $("searchInput").focus();
  });

  // Domain chips
  $("domainChips").addEventListener("click", (e) => {
    const btn = e.target.closest(".chip");
    if (!btn) return;
    currentDomain = btn.dataset.domain;
    document.querySelectorAll("#domainChips .chip").forEach((c) => c.classList.remove("active"));
    btn.classList.add("active");
  });

  // Preset topic chips
  document.querySelectorAll(".preset-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      $("searchInput").value = btn.dataset.q;
      runSearch();
    });
  });

  // Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
      $(`tab-${target}`).classList.remove("hidden");
    });
  });

  // Local filters
  $("gapCategoryFilter").addEventListener("click", (e) => {
    const btn = e.target.closest(".chip");
    if (!btn) return;
    currentGapCat = btn.dataset.cat;
    document.querySelectorAll("#gapCategoryFilter .chip").forEach((c) => c.classList.remove("active"));
    btn.classList.add("active");
    renderGaps();
  });

  $("gapLocalFilter").addEventListener("input", () => renderGaps());

  $("paperSourceFilter").addEventListener("click", (e) => {
    const btn = e.target.closest(".chip");
    if (!btn) return;
    currentPaperSrc = btn.dataset.src;
    document.querySelectorAll("#paperSourceFilter .chip").forEach((c) => c.classList.remove("active"));
    btn.classList.add("active");
    renderPapers();
  });

  $("onlyWithGaps").addEventListener("change", () => renderPapers());

  async function runDiscover() {
    showLoading(true);
    showBanner("");
    const yearFrom = $("discoverYear").value || 2023;
    const limit = $("discoverLimit").value || 10;
    const sort = $("discoverSort").value || "recent";
    try {
      const res = await fetch(
        `/api/discover?domain=${encodeURIComponent(currentDomain)}&year_from=${encodeURIComponent(yearFrom)}&limit=${encodeURIComponent(limit)}&sort=${encodeURIComponent(sort)}`
      );
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Request failed");
      applyResults(data);
    } catch (err) {
      showBanner(`حدث خطأ أثناء الجلب: ${err.message}`);
    } finally {
      showLoading(false);
    }
  }

  async function runSearch() {
    const q = $("searchInput").value.trim();
    if (!q) {
      showBanner("من فضلك اكتب التوبيك اللي عايز تبحث عنه.");
      return;
    }
    const sources = Array.from(document.querySelectorAll('input[name="source"]:checked')).map((el) => el.value);
    if (!sources.length) {
      showBanner("اختار مصدر واحد على الأقل.");
      return;
    }
    showLoading(true);
    showBanner("");
    const params = new URLSearchParams({
      q,
      sources: sources.join(","),
      limit: $("searchLimit").value || "12",
      sort: $("searchSort").value || "relevance",
    });
    if ($("searchYearFrom").value) params.set("year_from", $("searchYearFrom").value);
    if ($("searchYearTo").value) params.set("year_to", $("searchYearTo").value);

    try {
      const res = await fetch(`/api/search?${params.toString()}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Request failed");
      applyResults(data);
    } catch (err) {
      showBanner(`حدث خطأ أثناء البحث: ${err.message}`);
    } finally {
      showLoading(false);
    }
  }

  $("runDiscoverBtn").addEventListener("click", runDiscover);
  $("searchForm").addEventListener("submit", (e) => {
    e.preventDefault();
    runSearch();
  });

  function applyResults(data) {
    currentData = data;
    const stats = data.stats || {};
    $("statPapers").textContent = stats.total_papers ?? 0;
    $("statGaps").textContent = stats.total_gaps ?? 0;
    $("statOpen").textContent = stats.open_challenges ?? 0;
    $("statPdf").textContent = stats.papers_with_pdf ?? 0;
    $("tabGapCount").textContent = stats.total_gaps ?? 0;
    $("tabPaperCount").textContent = stats.total_papers ?? 0;

    if (data.errors && data.errors.length) {
      showBanner(`تنبيه من بعض المصادر: ${data.errors.join(" | ")}`);
    } else if (!stats.total_papers) {
      showBanner("مفيش نتائج مطابقة للبحث ده. جرب كلمات أبسط أو إنجليزي.");
    } else {
      showBanner("");
    }

    setExportsEnabled((data.papers || []).length > 0);
    renderGaps();
    renderPapers();
    renderInsights();
  }

  function renderGaps() {
    const container = $("gapsList");
    if (!currentData || !(currentData.gaps || []).length) {
      container.innerHTML = `<div class="empty-state">مفيش فجوات بحثية معروضة حالياً. اضغط استكشاف أو ابحث عن توبيك.</div>`;
      return;
    }

    const q = $("gapLocalFilter").value.trim().toLowerCase();
    const filtered = currentData.gaps.filter((g) => {
      if (currentGapCat !== "all" && g.category !== currentGapCat) return false;
      if (q) {
        const hay = `${g.sentence} ${g.paper_title} ${(g.triggers || []).join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (!filtered.length) {
      container.innerHTML = `<div class="empty-state">مفيش فجوات مطابقة للفلتر الحالي.</div>`;
      return;
    }

    container.innerHTML = filtered
      .map((g) => {
        const triggers = (g.triggers || [])
          .map((t) => `<span class="badge badge-source">${esc(t)}</span>`)
          .join("");
        const pdfLink = g.paper_pdf_url
          ? `<a class="link-btn pdf" href="${esc(g.paper_pdf_url)}" target="_blank" rel="noopener">📄 PDF</a>`
          : "";
        const paperLink = g.paper_url
          ? `<a class="link-btn" href="${esc(g.paper_url)}" target="_blank" rel="noopener">🔗 فتح البحث</a>`
          : "";
        return `
          <article class="item-card">
            <div class="item-header">
              <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;">
                <span class="badge badge-${esc(g.category)}">${esc(g.category_label_ar)} • ${esc(g.category_label_en)}</span>
                <span class="badge badge-source">${esc(g.paper_source)}</span>
                ${triggers}
              </div>
              <span class="muted-text" style="font-size:0.82rem;">ثقة: ${esc(g.confidence)}%</span>
            </div>
            <p class="gap-sentence">“${esc(g.sentence)}”</p>
            <div class="meta-row">
              <span><strong>Paper:</strong> ${esc(g.paper_title)} (${esc(g.paper_year || "n.d.")})</span>
              ${g.paper_citations != null ? `<span>Citations: ${esc(g.paper_citations)}</span>` : ""}
            </div>
            <div class="links-row">${paperLink}${pdfLink}</div>
          </article>
        `;
      })
      .join("");
  }

  function renderPapers() {
    const container = $("papersList");
    if (!currentData || !(currentData.papers || []).length) {
      container.innerHTML = `<div class="empty-state">مفيش أبحاث معروضة حالياً.</div>`;
      return;
    }

    const onlyGaps = $("onlyWithGaps").checked;
    const filtered = currentData.papers.filter((p) => {
      if (currentPaperSrc !== "all" && p.source !== currentPaperSrc) return false;
      if (onlyGaps && !(p.gaps && p.gaps.length)) return false;
      return true;
    });

    if (!filtered.length) {
      container.innerHTML = `<div class="empty-state">مفيش أبحاث مطابقة للفلتر الحالي.</div>`;
      return;
    }

    container.innerHTML = filtered
      .map((p) => {
        const authors = (p.authors || []).join(", ") || "Unknown authors";
        const abs = p.abstract
          ? p.abstract.length > 420
            ? esc(p.abstract.slice(0, 420)) + "..."
            : esc(p.abstract)
          : "No abstract provided.";
        const pdfBtn = p.pdf_url
          ? `<a class="link-btn pdf" href="${esc(p.pdf_url)}" target="_blank" rel="noopener">📄 تحميل PDF مفتوح</a>`
          : "";
        const urlBtn = p.url
          ? `<a class="link-btn" href="${esc(p.url)}" target="_blank" rel="noopener">🔗 صفحة البحث</a>`
          : "";
        const doiText = p.doi ? `<span>DOI: ${esc(p.doi)}</span>` : "";
        const citeText = p.citations != null ? `<span>Citations: ${esc(p.citations)}</span>` : "";

        const inlineGaps =
          p.gaps && p.gaps.length
            ? `<div class="inline-gaps">
                ${p.gaps
                  .slice(0, 2)
                  .map(
                    (g) =>
                      `<div class="inline-gap-item"><strong>${esc(g.category_label_en)}:</strong> ${esc(g.sentence)}</div>`
                  )
                  .join("")}
              </div>`
            : "";

        return `
          <article class="item-card">
            <div class="item-header">
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                <span class="badge badge-source">${esc(p.source)}</span>
                <span class="badge badge-oa">Open Access</span>
                ${p.gap_count ? `<span class="badge badge-open_challenge">${esc(p.gap_count)} gaps</span>` : ""}
              </div>
              <span class="muted-text" style="font-size:0.84rem;">${esc(p.year || "n.d.")}</span>
            </div>
            <h3 class="paper-title">
              ${p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.title)}</a>` : esc(p.title)}
            </h3>
            <div class="meta-row">
              <span>${esc(authors)}</span>
              <span>• ${esc(p.venue || "")}</span>
              ${citeText}
              ${doiText}
            </div>
            <p class="paper-abstract">${abs}</p>
            <div class="links-row">${urlBtn}${pdfBtn}</div>
            ${inlineGaps}
          </article>
        `;
      })
      .join("");
  }

  function renderInsights() {
    if (!currentData || !currentData.insights) return;
    const ins = currentData.insights;

    $("temporalInsight").textContent = ins.temporal_insight || "No temporal insight available yet.";

    const qEl = $("suggestedQuestions");
    const qs = ins.suggested_questions || [];
    qEl.innerHTML = qs.length
      ? qs
          .map(
            (q) => `<div class="question-box"><strong>${esc(q.type)}</strong>${esc(q.question)}</div>`
          )
          .join("")
      : `<p class="muted-text">No suggestions yet.</p>`;

    const uEl = $("underExploredTags");
    const under = ins.under_explored_topics || [];
    uEl.innerHTML = under.length
      ? under
          .map((t) => `<span class="tag-pill">${esc(t.term)} <small>(${esc(t.count)})</small></span>`)
          .join("")
      : `<p class="muted-text">Need at least 5 papers to detect rare subtopics.</p>`;

    const catEl = $("categoryBars");
    const cats = ins.categories || [];
    const maxCat = Math.max(1, ...cats.map((c) => c.count || 0));
    catEl.innerHTML = cats
      .map(
        (c) => `
          <div class="bar-row">
            <span class="bar-label">${esc(c.label_ar)}</span>
            <div class="bar-track"><div class="bar-fill" style="width:${Math.round(((c.count || 0) / maxCat) * 100)}%"></div></div>
            <span class="bar-val">${esc(c.count || 0)}</span>
          </div>`
      )
      .join("");

    const yrEl = $("yearBars");
    const yrs = ins.year_distribution || [];
    const maxYr = Math.max(1, ...yrs.map((y) => y.count || 0));
    yrEl.innerHTML = yrs.length
      ? yrs
          .map(
            (y) => `
              <div class="bar-row">
                <span class="bar-label" dir="ltr">${esc(y.year)}</span>
                <div class="bar-track"><div class="bar-fill" style="width:${Math.round(((y.count || 0) / maxYr) * 100)}%"></div></div>
                <span class="bar-val">${esc(y.count)}</span>
              </div>`
          )
          .join("")
      : `<p class="muted-text">No year data available.</p>`;
  }

  async function exportReport(format, filename) {
    if (!currentData) return;
    try {
      const res = await fetch("/api/export", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ format, data: currentData }),
      });
      if (!res.ok) throw new Error("Export failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      showBanner(`فشل التصدير: ${err.message}`);
    }
  }

  $("exportMd").addEventListener("click", () => exportReport("md", "research_report.md"));
  $("exportCsvGaps").addEventListener("click", () => exportReport("csv_gaps", "research_gaps.csv"));
  $("exportJson").addEventListener("click", () => exportReport("json", "research_report.json"));
})();
