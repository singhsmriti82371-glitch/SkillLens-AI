# SkillLens AI

**Live App:** [https://skilllens-ai-0qq6.onrender.com](https://skilllens-ai-0qq6.onrender.com)

I built **SkillLens AI** to solve a problem almost every college student and fresher faces during placements: you apply to dozens of roles without knowing how closely you match, which single skill will actually unlock more opportunities, or how to practice answers before an interview.

Instead of just listing jobs, this app puts user accounts, resume analysis, job fit tracking, a skill simulator, and interview preparation in one clean workspace.

## Screenshots

| Sign In & Sign Up | Role Match & What-If Skill Simulator |
|---|---|
| ![Login Gate](docs/screenshots/1_Login_Gate.png) | ![Discover & Simulator](docs/screenshots/2_Discover_WhatIf_Simulator.png) |

| Application Tracker | Prep Plan & Mock Interview Scorer |
|---|---|
| ![Application Tracker](docs/screenshots/3_Applications_Tracker.png) | ![Prep & Mock Interview](docs/screenshots/4_Prep_Mock_Interview.png) |

## What You Can Do With It

- **Sign In & Personal Accounts** — Create a personal account (8+ char password, salted SHA-256 auth, change password & account deletion) or use the 1-click HR / Judge Demo Sign In.
- **Resume PDF Analysis** — Upload any text-based resume PDF to pull out your details and skills automatically, or edit your skills directly from the sidebar.
- **Instant Role Matching** — Search, filter, and sort roles by best match, highest package, or fewest missing skills. Every card clearly shows what you already know and what to pick up next.
- **What-If Skill Simulator** — Click any missing skill to preview how much your overall match score improves and how many additional roles open up before you commit time to learning it.
- **Learning Path Breakdown** — Tap any role to view a clear step-by-step skill checklist and readiness status (`Ready to Apply` / `Almost Ready`).
- **Check Any Job Posting** — Paste a job description from email, college groups, or placement notices to immediately see how well you fit and save it to your list.
- **Application Tracker** — Keep everything organized across `Saved`, `Applied`, `Interview`, and `Offer` stages without using spreadsheets.
- **Cover Note & Mock Interview Practice** — Generate a tailored cover note and 7-day prep checklist, practice answers right in the browser with instant `/10` feedback, and ask follow-up questions in English, Hindi, or Hinglish.

## Built With

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python (FastAPI, Uvicorn)
- **Database:** SQLite (`SKILLLENS_DB_PATH` configurable for persistent disks)
- **Matching & Search Logic:** Custom Python implementations of arrays, strings, merge sort (`O(n log n)`), binary search (`O(log n)`), and recursion in `dsa_engine.py`
- **PDF Parsing:** `pypdf`
- **AI Responses:** Optional Gemini API integration (`GEMINI_API_KEY`) with a built-in local fallback so every feature keeps working even without an API key

## Project Structure

```text
SkillLens-AI/
├── server.py          # Auth, API endpoints, SQLite storage, PDF upload, interview & mentor logic
├── dsa_engine.py      # Matching, merge sort, binary search, and recursive learning paths
├── data.py            # Initial sample profile and role catalog
├── tests/             # Automated unit & API tests
├── docs/screenshots/  # App screenshots
├── requirements.txt   # Python dependencies
├── render.yaml        # Deployment configuration for Render
└── static/
    ├── index.html
    ├── styles.css
    └── app.js
```

## Run Locally & Run Tests

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python server.py
```

Open `http://127.0.0.1:8060` in your browser.

To turn on live Gemini responses, set `GEMINI_API_KEY` in your environment before running the server (optional: `GEMINI_MODEL`, default `gemini-2.5-flash`).

## Deploying on Render

This repository includes `render.yaml`, so you can deploy directly as a Render Web Service Blueprint (`pip install -r requirements.txt` and `uvicorn server:app --host 0.0.0.0 --port $PORT`). Add `GEMINI_API_KEY` in Render's **Environment** tab to enable live Gemini responses, and attach a persistent disk via `SKILLLENS_DB_PATH` if deploying on a paid persistent plan.

## Author

**Smriti Singh** — B.Tech CSE (AI), SSIPMT Raipur  
- GitHub: [github.com/smritisingh-dev](https://github.com/smritisingh-dev)
- Portfolio: [smriti-portfolio.onrender.com](https://smriti-portfolio.onrender.com)

## License

MIT License — see [LICENSE](LICENSE).
