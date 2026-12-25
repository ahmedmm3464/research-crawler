# Open Research & Gap Crawler (كراولر الأبحاث والفجوات)

أداة **Python** بدون أي مكتبات خارجية (Zero Dependencies) بتجيبلك:
1. **أبحاث علمية مفتوحة (Open Access)** من 3 مصادر مجانية بدون API Keys:
   - **OpenAlex**
   - **arXiv**
   - **Europe PMC**
2. **استكشاف عام (General Open Research & Open Gaps)** مركّز على **Computer Vision (CV)** و **Fractional Calculus في الـ Deep Learning و Machine Learning و Optimization** (`cv`, `fractional_opt`, `fractional_dl`, `fractional_ml`, `cv_fractional`).
3. **بحث حسب التوبيك (Topic-Based Search)** مع استخراج تلقائي للـ **Research Gaps** وتصنيفها إلى:
   - `Open Challenge` (تحدي مفتوح / غير مستكشف)
   - `Data / Empirical Gap` (فجوة بيانات / تحقق عملي)
   - `Methodological Limitation` (قيود منهجية وتقنية)
   - `Future Direction` (اتجاه بحثي مستقبلي)
4. **تحليل شامل (Cross-Paper Insights)**: الموضوعات الفرعية قليلة الدراسة، تحليل التوقيت الزمني، وأسئلة بحثية مقترحة.
5. **تصدير النتائج** كـ **Markdown Report** أو **CSV** أو **JSON**.

## النشر على Streamlit Community Cloud

1. افتح [share.streamlit.io](https://share.streamlit.io) وسجّل دخول بـ GitHub.
2. اضغط **New app** واختار:
   - **Repository:** `ahmedmm3464/research-crawler`
   - **Branch:** `main`
   - **Main file path:** `streamlit_app.py`
3. اضغط **Deploy** — هيقرأ `requirements.txt` و `.streamlit/config.toml` ويشتغل فوراً.

للتشغيل المحلي بـ Streamlit:
```powershell
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## التشغيل (Web Dashboard بدون Streamlit)

```powershell
cd C:\Users\ASUS\.gemini\antigravity\scratch\research-crawler
python server.py
```

بعدين افتح المتصفح على:
`http://127.0.0.1:8080`

## التشغيل من التيرمينال (CLI)

```powershell
# استكشاف عام لأبحاث وجابس Computer Vision و Fractional Calculus
python cli.py --discover --domain all --limit 10 --export md

# استكشاف تقاطع CV + Fractional
python cli.py --discover --domain cv_fractional --limit 10 --export md

# البحث عن توبيك معين واستخراج الجابس
python cli.py "fractional derivative image processing" --year-from 2022 --limit 12 --export csv_gaps
```
