# SkillLens AI

**Live App:** [https://skilllens-ai-0qq6.onrender.com](https://skilllens-ai-0qq6.onrender.com)

I built **SkillLens AI** to solve a problem almost every college student and fresher faces during placements: you apply to dozens of roles without knowing how closely you match, which single skill will actually unlock more opportunities, or how to practice answers before an interview.

Instead of just listing jobs, this app puts your resume analysis, job fit tracking, skill simulator, and interview preparation in one clean workspace.

## What You Can Do With It

- **Resume PDF Analysis** — Upload any text-based resume PDF to pull out your details and skills automatically, or edit your skills directly from the sidebar.
- **Instant Role Matching** — Search, filter, and sort roles by best match, highest package, or fewest missing skills. Every card clearly shows what you already know and what to pick up next.
- **What-If Skill Simulator** — Click any missing skill to preview how much your overall match score improves and how many additional roles open up before you commit time to learning it.
- **Learning Path Breakdown** — Tap any role to view a clear step-by-step skill checklist and readiness status (`Ready to Apply` / `Almost Ready`).
- **Check Any Job Posting** — Paste a job description from email, college groups, or placement notices to immediately see how well you fit and save it to your list.
- **Application Tracker** — Keep everything organized across `Saved`, `Applied`, `Interview`, and `Offer` stages without using spreadsheets.
- **Cover Note & Mock Interview Practice** — Generate a tailored cover note and 7-day prep checklist, practice answers right in the browser with instant `/10` feedback, and ask follow-up questions in simple English.

## Built With

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python (FastAPI, Uvicorn)
- **Database:** SQLite
- **Matching & Search Logic:** Custom Python implementations of arrays, strings, merge sort (`O(n log n)`), binary search (`O(log n)`), and recursion in `dsa_engine.py`
- **PDF Parsing:** `pypdf`
- **AI Responses:** Optional Gemini API integration (`GEMINI_API_KEY`) with a built-in local fallback so every feature keeps working even without an API key

## Project Structure

```text
SkillLens-AI/
├── server.py          # API endpoints, SQLite storage, PDF upload, interview & mentor logic
├── dsa_engine.py      # Matching, merge sort, binary search, and recursive learning paths
├── data.py            # Initial sample profile and role catalog
├── requirements.txt   # Python dependencies
├── render.yaml        # Deployment configuration for Render
└── static/
    ├── index.html
    ├── styles.css
    └── app.js
```

## Run Locally

```bash
pip install -r requirements.txt
python server.py
```

Open `http://127.0.0.1:8060` in your browser.

To turn on live Gemini responses, set `GEMINI_API_KEY` in your environment before running the server (optional: `GEMINI_MODEL`, default `gemini-2.5-flash`).

## Deploying on Render

This repository includes `render.yaml`, so you can deploy directly as a Render Web Service Blueprint with `pip install -r requirements.txt` and `uvicorn server:app --host 0.0.0.0 --port $PORT`.

## Author

**Smriti Singh** — B.Tech CSE (AI), SSIPMT Raipur  
- GitHub: [github.com/singhsmriti82371-glitch](https://github.com/singhsmriti82371-glitch)
- Portfolio: [smriti-portfolio.onrender.com](https://smriti-portfolio.onrender.com)

## License

MIT License — see [LICENSE](LICENSE).
