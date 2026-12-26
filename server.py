"""
SkillLens AI backend server.
Handles user authentication, resume PDF parsing, role matching, application tracking, and interview prep.
"""

import hashlib
import io
import json
import os
import re
import secrets
import sqlite3
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import data as seed_data
import dsa_engine as dsa

try:
    from pypdf import PdfReader
    HAS_PYPDF = True
except Exception:
    HAS_PYPDF = False

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DB_PATH = Path(os.getenv("SKILLLENS_DB_PATH", str(BASE_DIR / "skilllens.db")))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

app = FastAPI(title="SkillLens AI — Career Match & Prep Platform", version="2.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

ALLOWED_APP_STATUSES = ("Saved", "Applied", "Interview", "Offer")


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_gemini_key() -> str:
    return (os.getenv("GEMINI_API_KEY") or "").strip()


def hash_pw(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# SQLite Database Initialization
# ---------------------------------------------------------------------------
def init_db() -> None:
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_profiles (
            user_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            headline TEXT NOT NULL,
            location TEXT NOT NULL,
            skills_json TEXT NOT NULL,
            resume_summary TEXT NOT NULL,
            source_label TEXT NOT NULL DEFAULT 'Starter Profile',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_user_id INTEGER NOT NULL DEFAULT 0,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            location TEXT NOT NULL,
            type TEXT NOT NULL DEFAULT 'Full-Time',
            salary_lpa REAL NOT NULL DEFAULT 6.0,
            posted TEXT NOT NULL DEFAULT 'Just now',
            description TEXT NOT NULL,
            required_skills_json TEXT NOT NULL,
            bonus_skills_json TEXT NOT NULL DEFAULT '[]',
            hiring_rule_json TEXT NOT NULL DEFAULT '{}',
            skill_tree_json TEXT NOT NULL DEFAULT '{}',
            is_custom INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_applications (
            user_id INTEGER NOT NULL,
            job_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Saved',
            notes TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            PRIMARY KEY (user_id, job_id)
        );
        """
    )

    # Ensure owner_user_id column exists if upgrading an existing jobs table
    cols = {r["name"] for r in cur.execute("PRAGMA table_info(jobs)").fetchall()}
    if "owner_user_id" not in cols:
        cur.execute("ALTER TABLE jobs ADD COLUMN owner_user_id INTEGER NOT NULL DEFAULT 0")

    # Seed starter demo user (demo@skilllens.ai / demo1234)
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        salt = secrets.token_hex(8)
        cur.execute(
            "INSERT INTO users (name, email, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)",
            ("Smriti Singh", "demo@skilllens.ai", hash_pw("demo1234", salt), salt, now_iso()),
        )
        demo_id = cur.lastrowid
        p = seed_data.DEFAULT_PROFILE
        cur.execute(
            """INSERT INTO user_profiles
               (user_id, name, headline, location, skills_json, resume_summary, source_label, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                demo_id, p["name"], p["headline"], p["location"],
                json.dumps(p["skills"]), p["resume_summary"],
                "Starter Profile", now_iso(),
            ),
        )

    if cur.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 0:
        for j in seed_data.SEED_JOBS:
            cur.execute(
                """INSERT INTO jobs
                   (owner_user_id, title, company, location, type, salary_lpa, posted, description,
                    required_skills_json, bonus_skills_json, hiring_rule_json, skill_tree_json, is_custom, created_at)
                   VALUES (0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)""",
                (
                    j["title"], j["company"], j["location"], j["type"], j["salary_lpa"],
                    j["posted"], j["description"], json.dumps(j["required_skills"]),
                    json.dumps(j.get("bonus_skills", [])),
                    json.dumps(j.get("hiring_rule", {})),
                    json.dumps(j.get("skill_tree", {})),
                    now_iso(),
                ),
            )
    conn.commit()
    conn.close()


init_db()


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def require_user(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    token = authorization[7:].strip()
    conn = get_conn()
    row = conn.execute(
        "SELECT u.id, u.name, u.email FROM sessions s JOIN users u ON s.user_id = u.id WHERE s.token = ?",
        (token,),
    ).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    return {"id": row["id"], "name": row["name"], "email": row["email"], "token": token}


def ensure_user_profile(conn: sqlite3.Connection, user: Dict[str, Any]) -> None:
    exists = conn.execute("SELECT 1 FROM user_profiles WHERE user_id = ?", (user["id"],)).fetchone()
    if not exists:
        conn.execute(
            """INSERT INTO user_profiles
               (user_id, name, headline, location, skills_json, resume_summary, source_label, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user["id"],
                user["name"],
                "Student / Job Seeker",
                "India",
                json.dumps(["HTML", "CSS", "JavaScript", "Python"]),
                "New member building skills and exploring matched roles.",
                "New Account",
                now_iso(),
            ),
        )
        conn.commit()


def read_profile(conn: sqlite3.Connection, user: Dict[str, Any]) -> Dict[str, Any]:
    ensure_user_profile(conn, user)
    row = conn.execute("SELECT * FROM user_profiles WHERE user_id = ?", (user["id"],)).fetchone()
    return {
        "name": row["name"],
        "email": user["email"],
        "headline": row["headline"],
        "location": row["location"],
        "skills": json.loads(row["skills_json"] or "[]"),
        "resume_summary": row["resume_summary"],
        "source_label": row["source_label"],
        "updated_at": row["updated_at"],
    }


def read_applications_map(conn: sqlite3.Connection, user_id: int) -> Dict[int, Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM user_applications WHERE user_id = ?", (user_id,)).fetchall()
    return {
        r["job_id"]: {
            "status": r["status"],
            "notes": r["notes"],
            "updated_at": r["updated_at"],
        }
        for r in rows
    }


def read_jobs(conn: sqlite3.Connection, user_id: int) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM jobs WHERE owner_user_id = 0 OR owner_user_id = ? ORDER BY id ASC",
        (user_id,),
    ).fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        out.append({
            "id": r["id"],
            "title": r["title"],
            "company": r["company"],
            "location": r["location"],
            "type": r["type"],
            "salary_lpa": r["salary_lpa"],
            "posted": r["posted"],
            "description": r["description"],
            "required_skills": json.loads(r["required_skills_json"] or "[]"),
            "bonus_skills": json.loads(r["bonus_skills_json"] or "[]"),
            "hiring_rule": json.loads(r["hiring_rule_json"] or "{}") or None,
            "skill_tree": json.loads(r["skill_tree_json"] or "{}") or None,
            "is_custom": bool(r["is_custom"]),
        })
    return out


def compute_readiness_score(prof: Dict[str, Any], avg_match: int) -> Dict[str, Any]:
    skill_pts = min(40, len(prof["skills"]) * 4)
    summary_pts = 20 if len(prof["resume_summary"]) >= 80 else (10 if len(prof["resume_summary"]) >= 25 else 0)
    match_pts = round(avg_match * 0.4)
    total = min(100, skill_pts + summary_pts + match_pts)
    level = "Job Ready" if total >= 80 else ("Strong Progress" if total >= 60 else "Getting Started")
    tip = (
        "You look strong across top roles — start practicing mock interviews and apply confidently!"
        if total >= 80
        else "Add 1–2 high-demand missing skills using the Skill Simulator to unlock more roles."
    )
    return {"score": total, "level": level, "tip": tip}


def enrich_with_apps(jobs: List[Dict[str, Any]], apps_map: Dict[int, Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for j in jobs:
        app_info = apps_map.get(j["id"])
        out.append({
            **j,
            "application_status": app_info["status"] if app_info else "",
            "application_notes": app_info["notes"] if app_info else "",
        })
    return out


def build_clean_pipeline(
    conn: sqlite3.Connection,
    user: Dict[str, Any],
    search: str = "",
    sort_by: str = "score",
    threshold: int = 0,
    only_above: bool = False,
) -> Dict[str, Any]:
    prof = read_profile(conn, user)
    jobs = read_jobs(conn, user["id"])
    apps_map = read_applications_map(conn, user["id"])

    res = dsa.run_match_pipeline(
        jobs,
        prof["skills"],
        search_query=search,
        sort_by=sort_by,
        threshold=threshold,
        only_above_threshold=only_above,
    )
    enriched_jobs = enrich_with_apps(res["jobs"], apps_map)

    counts = {"Saved": 0, "Applied": 0, "Interview": 0, "Offer": 0}
    for info in apps_map.values():
        if info["status"] in counts:
            counts[info["status"]] += 1

    user_low = {s.lower() for s in prof["skills"]}
    missing_freq: Dict[str, int] = {}
    for j in jobs:
        for req in j["required_skills"]:
            if req.lower() not in user_low:
                missing_freq[req] = missing_freq.get(req, 0) + 1
    top_gaps_raw = [{"skill": k, "unlocks_jobs": v} for k, v in missing_freq.items()]
    top_gaps, _ = dsa.merge_sort(top_gaps_raw, key_fn=lambda x: x["unlocks_jobs"], descending=True)

    readiness = compute_readiness_score(prof, res["summary"]["avg_score"])
    return {
        "profile": prof,
        "jobs": enriched_jobs,
        "summary": {
            "total_jobs": res["summary"]["total_jobs"],
            "avg_score": res["summary"]["avg_score"],
            "strong_matches": res["summary"]["matched_above_threshold"],
            "user_skill_count": res["summary"]["user_skill_count"],
        },
        "readiness": readiness,
        "tracker_counts": counts,
        "top_skill_opportunities": top_gaps[:6],
        "has_gemini": bool(get_gemini_key()),
        "known_skills": dsa.KNOWN_SKILLS,
        "pdf_supported": HAS_PYPDF,
    }


def parse_resume_header(raw_text: str) -> Dict[str, str]:
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    name = ""
    headline = ""
    location = ""

    summary_idx = next((i for i, ln in enumerate(lines) if ln.lower() == "summary"), -1)
    if summary_idx >= 3:
        loc_cand = lines[summary_idx - 1]
        if len(loc_cand) <= 60 and "|" not in loc_cand:
            location = loc_cand
            head_end = summary_idx - 1
        else:
            head_end = summary_idx
        for i in range(head_end - 1, max(0, head_end - 8) - 1, -1):
            ln = lines[i]
            if (
                2 <= len(ln.split()) <= 4
                and re.fullmatch(r"[A-Za-z.\s]+", ln)
                and not any(k in ln.lower() for k in ("certificate", "challenge", "position", "participation", "languages", "certifications", "hindi", "english", "top skills", "project expo"))
            ):
                name = ln
                headline = " ".join(lines[i + 1 : head_end]).strip()[:160]
                break

    if not name:
        noise_re = re.compile(r"(@|https?://|www\.|linkedin\.com|github\.com|\(work\)|\(linkedin\)|\(personal\)|\(blog\)|\d{7,})", re.I)
        skip_words = {"contact", "top skills", "languages", "certifications", "summary", "experience", "education", "page", "resume", "curriculum vitae"}
        clean_lines = [ln for ln in lines if ln.lower() not in skip_words and not noise_re.search(ln)]
        name = clean_lines[0][:60] if clean_lines else ""
        headline = clean_lines[1][:160] if len(clean_lines) > 1 else ""

    return {"name": name, "headline": headline, "location": location}


# ---------------------------------------------------------------------------
# Gemini LLM Integration + Smart Local Fallback
# ---------------------------------------------------------------------------
def call_gemini_text(prompt: str, json_mode: bool = False) -> Optional[str]:
    api_key = get_gemini_key()
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={api_key}"
    payload: Dict[str, Any] = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.45},
    }
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None


def build_fallback_coach(profile: Dict[str, Any], job: Dict[str, Any]) -> Dict[str, Any]:
    matched = job["matched_skills"]
    missing = job["missing_skills"]
    m_str = ", ".join(matched[:4]) if matched else "core problem solving"
    first_gap = missing[0] if missing else "real-world testing & deployment"

    return {
        "mode_label": "Smart Coach Active",
        "summary": (
            f"You're already a {job['score']}% match for {job['title']} at {job['company']}. "
            + (f"Focusing on {', '.join(missing[:2])} next will make your application stand out fast." if missing else "You meet every required skill — sharpen your interview answers and apply now!")
        ),
        "cover_note": (
            f"Hi Hiring Team at {job['company']},\n\n"
            f"I'm {profile['name']}, excited to apply for the {job['title']} role. "
            f"I bring hands-on experience with {m_str} and love building practical, user-friendly apps that solve real problems. "
            f"I would love the opportunity to contribute to your team and grow quickly in this role.\n\n"
            f"Best regards,\n{profile['name']}"
        ),
        "bullet_rewrites": [
            f"Built practical web projects aligned with {job['title']} requirements using {m_str}.",
            "Designed clean, responsive user experiences and connected dynamic data storage to real user workflows.",
            (
                f"Currently strengthening {first_gap} to deliver even stronger, production-ready features."
                if missing
                else "Delivered end-to-end projects covering all required skills, with clear demos and documentation."
            ),
        ],
        "study_plan": [
            f"Day 1–2: Learn core basics of {first_gap} and build one tiny working example." if missing else "Day 1–2: Review your top 2 projects and write down the biggest problem each solves.",
            f"Day 3–4: Practice hands-on mini tasks using {matched[0] if matched else 'your main language'} and clean code structure.",
            f"Day 5: Prepare 2-minute walkthroughs of your best project for {job['company']}.",
            "Day 6: Update your resume bullets to highlight outcomes and working links.",
            "Day 7: Practice answering the 5 questions right below in Mock Interview Practice.",
        ],
        "interview_questions": [
            f"Tell me about a project using {matched[0] if matched else 'code'} and what you learned.",
            f"Why do you want the {job['title']} role at {job['company']}?",
            f"How would you quickly learn {first_gap} on the job?" if missing else "How do you debug a tricky issue when you get stuck?",
            "What was your hardest bug in a project and how did you fix it?",
            "Which one feature in your best project would you improve next?",
        ],
    }


def generate_ai_coach(profile: Dict[str, Any], job: Dict[str, Any]) -> Dict[str, Any]:
    prompt = (
        "You are a warm, practical career mentor for a college student or fresher in India.\n"
        f"Student: {profile['name']} | About: {profile['resume_summary']}\n"
        f"Skills: {', '.join(profile['skills'])}\n"
        f"Target Job: {job['title']} at {job['company']} ({job['location']})\n"
        f"Match Score: {job['score']}% | Matched: {', '.join(job['matched_skills'])} | Missing: {', '.join(job['missing_skills'])}\n\n"
        "Return ONLY valid JSON with these keys:\n"
        '{"summary":"2 friendly sentences","cover_note":"short 4-line application message",'
        '"bullet_rewrites":["3 crisp resume bullets"],"study_plan":["5 short action steps"],'
        '"interview_questions":["5 realistic interview questions"]}'
    )
    raw = call_gemini_text(prompt, json_mode=True)
    if raw:
        try:
            parsed = json.loads(raw)
            return {
                "mode_label": f"AI Live ({GEMINI_MODEL})",
                "summary": str(parsed.get("summary", "")),
                "cover_note": str(parsed.get("cover_note", "")),
                "bullet_rewrites": list(parsed.get("bullet_rewrites", []))[:4],
                "study_plan": list(parsed.get("study_plan", []))[:6],
                "interview_questions": list(parsed.get("interview_questions", []))[:6],
            }
        except Exception:
            pass
    return build_fallback_coach(profile, job)


# ---------------------------------------------------------------------------
# Request Models
# ---------------------------------------------------------------------------
class RegisterIn(BaseModel):
    name: str
    email: str
    password: str
    headline: str = "Student / Aspiring Software Engineer"
    location: str = "India"


class LoginIn(BaseModel):
    email: str
    password: str


class PasswordChangeIn(BaseModel):
    old_password: str
    new_password: str


class MatchRequest(BaseModel):
    search: str = ""
    sort_by: str = "score"
    threshold: int = 50
    only_above: bool = False


class SimulateRequest(BaseModel):
    extra_skills: List[str] = []
    threshold: int = 60


class ProfileUpdate(BaseModel):
    name: str
    headline: str = ""
    location: str = ""
    resume_summary: str = ""
    skills: List[str] = []


class ParseTextIn(BaseModel):
    text: str
    mode: str = "merge"


class JobCreateIn(BaseModel):
    title: str
    company: str = "Hiring Team"
    location: str = "India · Remote"
    type: str = "Full-Time"
    salary_lpa: float = 7.0
    description: str
    required_skills: Optional[List[str]] = None


class ApplicationIn(BaseModel):
    job_id: int
    status: str = "Saved"
    notes: str = ""


class CoachIn(BaseModel):
    job_id: int


class ChatIn(BaseModel):
    job_id: int
    question: str


class GradeAnswerIn(BaseModel):
    job_id: int
    question: str
    answer: str


# ---------------------------------------------------------------------------
# Auth Routes
# ---------------------------------------------------------------------------
@app.get("/")
def serve_home():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.post("/api/auth/register")
def api_register(body: RegisterIn):
    name = body.name.strip()
    email = body.email.strip().lower()
    pw = body.password
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Please enter your full name.")
    if "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if len(pw) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")

    conn = get_conn()
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="An account with this email already exists. Please sign in.")

    salt = secrets.token_hex(8)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (name, email, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)",
        (name, email, hash_pw(pw, salt), salt, now_iso()),
    )
    user_id = cur.lastrowid
    cur.execute(
        """INSERT INTO user_profiles
           (user_id, name, headline, location, skills_json, resume_summary, source_label, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            user_id,
            name,
            body.headline.strip() or "Student / Job Seeker",
            body.location.strip() or "India",
            json.dumps(["HTML", "CSS", "JavaScript", "Python"]),
            "Exploring matched roles and building job-ready skills.",
            "New Member",
            now_iso(),
        ),
    )
    token = secrets.token_urlsafe(24)
    cur.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, user_id, now_iso()))
    conn.commit()
    conn.close()
    return {"ok": True, "token": token, "user": {"id": user_id, "name": name, "email": email}}


@app.post("/api/auth/login")
def api_login(body: LoginIn):
    email = body.email.strip().lower()
    pw = body.password
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row or hash_pw(pw, row["salt"]) != row["password_hash"]:
        conn.close()
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = secrets.token_urlsafe(24)
    conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, row["id"], now_iso()))
    conn.commit()
    conn.close()
    return {"ok": True, "token": token, "user": {"id": row["id"], "name": row["name"], "email": row["email"]}}


@app.post("/api/auth/demo")
def api_demo_login():
    """Issue a session token for the built-in HR/Judge demo account without exposing credentials in JS."""
    conn = get_conn()
    row = conn.execute("SELECT id, name, email FROM users WHERE email = ?", ("demo@skilllens.ai",)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Demo account unavailable.")
    token = secrets.token_urlsafe(24)
    conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, row["id"], now_iso()))
    conn.commit()
    conn.close()
    return {"ok": True, "token": token, "user": {"id": row["id"], "name": row["name"], "email": row["email"]}}


@app.post("/api/auth/password")
def api_change_password(body: PasswordChangeIn, user: Dict[str, Any] = Depends(require_user)):
    if len(body.new_password) < 8:
        raise HTTPException(status_code=400, detail="New password must be at least 8 characters.")
    conn = get_conn()
    row = conn.execute("SELECT password_hash, salt FROM users WHERE id = ?", (user["id"],)).fetchone()
    if not row or hash_pw(body.old_password, row["salt"]) != row["password_hash"]:
        conn.close()
        raise HTTPException(status_code=401, detail="Current password is incorrect.")
    new_salt = secrets.token_hex(8)
    conn.execute(
        "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
        (hash_pw(body.new_password, new_salt), new_salt, user["id"]),
    )
    conn.commit()
    conn.close()
    return {"ok": True}


@app.delete("/api/auth/account")
def api_delete_account(user: Dict[str, Any] = Depends(require_user)):
    if user["email"] == "demo@skilllens.ai":
        raise HTTPException(status_code=400, detail="The shared HR demo account cannot be deleted.")
    conn = get_conn()
    conn.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
    conn.execute("DELETE FROM user_applications WHERE user_id = ?", (user["id"],))
    conn.execute("DELETE FROM user_profiles WHERE user_id = ?", (user["id"],))
    conn.execute("DELETE FROM jobs WHERE owner_user_id = ? AND is_custom = 1", (user["id"],))
    conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.post("/api/auth/logout")
def api_logout(user: Dict[str, Any] = Depends(require_user)):
    conn = get_conn()
    conn.execute("DELETE FROM sessions WHERE token = ?", (user["token"],))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/auth/me")
def api_me(user: Dict[str, Any] = Depends(require_user)):
    return {"ok": True, "user": {"id": user["id"], "name": user["name"], "email": user["email"]}}


# ---------------------------------------------------------------------------
# Protected App Routes
# ---------------------------------------------------------------------------
@app.get("/api/state")
def api_state(user: Dict[str, Any] = Depends(require_user)):
    conn = get_conn()
    out = build_clean_pipeline(conn, user, threshold=60)
    conn.close()
    return out


@app.post("/api/match")
def api_match(req: MatchRequest, user: Dict[str, Any] = Depends(require_user)):
    conn = get_conn()
    out = build_clean_pipeline(
        conn,
        user,
        search=req.search,
        sort_by=req.sort_by,
        threshold=max(0, min(100, req.threshold)),
        only_above=req.only_above,
    )
    conn.close()
    return out


@app.post("/api/simulate")
def api_simulate(req: SimulateRequest, user: Dict[str, Any] = Depends(require_user)):
    conn = get_conn()
    prof = read_profile(conn, user)
    jobs = read_jobs(conn, user["id"])
    conn.close()

    base = dsa.run_match_pipeline(jobs, prof["skills"], threshold=req.threshold)
    combined_skills = prof["skills"][:]
    seen = {s.lower() for s in combined_skills}
    added = []
    for s in req.extra_skills:
        st = s.strip()
        if st and st.lower() not in seen:
            combined_skills.append(st)
            added.append(st)
            seen.add(st.lower())

    after = dsa.run_match_pipeline(jobs, combined_skills, threshold=req.threshold)
    base_map = {j["id"]: j["score"] for j in base["jobs"]}
    boosted_jobs = []
    for j in after["jobs"]:
        old = base_map.get(j["id"], 0)
        if j["score"] > old:
            boosted_jobs.append({
                "id": j["id"],
                "title": j["title"],
                "company": j["company"],
                "old_score": old,
                "new_score": j["score"],
                "gain": j["score"] - old,
            })

    return {
        "added_skills": added,
        "old_avg": base["summary"]["avg_score"],
        "new_avg": after["summary"]["avg_score"],
        "avg_gain": after["summary"]["avg_score"] - base["summary"]["avg_score"],
        "old_strong": base["summary"]["matched_above_threshold"],
        "new_strong": after["summary"]["matched_above_threshold"],
        "newly_unlocked": max(0, after["summary"]["matched_above_threshold"] - base["summary"]["matched_above_threshold"]),
        "boosted_jobs": boosted_jobs[:6],
    }


@app.put("/api/profile")
def api_update_profile(body: ProfileUpdate, user: Dict[str, Any] = Depends(require_user)):
    clean_skills = []
    seen = set()
    for s in body.skills:
        st = s.strip()
        if st and st.lower() not in seen:
            clean_skills.append(st)
            seen.add(st.lower())
    conn = get_conn()
    ensure_user_profile(conn, user)
    conn.execute(
        """UPDATE user_profiles
           SET name=?, headline=?, location=?, resume_summary=?, skills_json=?, updated_at=?
           WHERE user_id=?""",
        (
            body.name.strip() or user["name"],
            body.headline.strip(),
            body.location.strip(),
            body.resume_summary.strip(),
            json.dumps(clean_skills),
            now_iso(),
            user["id"],
        ),
    )
    conn.commit()
    prof = read_profile(conn, user)
    conn.close()
    return {"ok": True, "profile": prof}


@app.post("/api/profile/reset")
def api_reset_profile(user: Dict[str, Any] = Depends(require_user)):
    p = seed_data.DEFAULT_PROFILE
    conn = get_conn()
    ensure_user_profile(conn, user)
    conn.execute(
        """UPDATE user_profiles
           SET name=?, headline=?, location=?, skills_json=?, resume_summary=?, source_label=?, updated_at=?
           WHERE user_id=?""",
        (
            p["name"], p["headline"], p["location"],
            json.dumps(p["skills"]), p["resume_summary"],
            "Starter Profile", now_iso(), user["id"],
        ),
    )
    conn.commit()
    prof = read_profile(conn, user)
    conn.close()
    return {"ok": True, "profile": prof}


@app.post("/api/parse-text")
def api_parse_text(body: ParseTextIn, user: Dict[str, Any] = Depends(require_user)):
    extracted = dsa.extract_skills_from_text(body.text)
    conn = get_conn()
    prof = read_profile(conn, user)
    if body.mode == "replace" and extracted:
        new_skills = extracted
    else:
        seen = {s.lower() for s in prof["skills"]}
        new_skills = prof["skills"][:]
        for s in extracted:
            if s.lower() not in seen:
                new_skills.append(s)
                seen.add(s.lower())

    summary_snippet = body.text.strip()[:500] if body.text.strip() else prof["resume_summary"]
    conn.execute(
        "UPDATE user_profiles SET skills_json=?, resume_summary=?, source_label=?, updated_at=? WHERE user_id=?",
        (json.dumps(new_skills), summary_snippet, "Pasted Resume", now_iso(), user["id"]),
    )
    conn.commit()
    updated = read_profile(conn, user)
    conn.close()
    return {"ok": True, "extracted_skills": extracted, "profile": updated}


@app.post("/api/upload-pdf")
async def api_upload_pdf(file: UploadFile = File(...), user: Dict[str, Any] = Depends(require_user)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a valid .pdf resume file.")
    raw_bytes = await file.read()
    if len(raw_bytes) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="PDF file must be under 8 MB.")
    if not HAS_PYPDF:
        raise HTTPException(status_code=500, detail="PDF reader is not installed.")

    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
        full_text = "\n".join(pg.extract_text() or "" for pg in reader.pages)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read PDF: {exc}")

    if len(full_text.strip()) < 20:
        raise HTTPException(status_code=400, detail="This PDF has no readable text. Please upload a text-based resume PDF.")

    header = parse_resume_header(full_text)
    extracted_skills = dsa.extract_skills_from_text(full_text)

    conn = get_conn()
    prof = read_profile(conn, user)
    new_skills = extracted_skills if extracted_skills else prof["skills"]

    conn.execute(
        """UPDATE user_profiles
           SET name=?, headline=?, location=?, skills_json=?, resume_summary=?, source_label=?, updated_at=?
           WHERE user_id=?""",
        (
            header["name"] or prof["name"],
            header["headline"] or prof["headline"],
            header["location"] or prof["location"],
            json.dumps(new_skills),
            re.sub(r"\s+", " ", full_text)[:520],
            f"Resume: {file.filename}",
            now_iso(),
            user["id"],
        ),
    )
    conn.commit()
    updated = read_profile(conn, user)
    conn.close()
    return {
        "ok": True,
        "filename": file.filename,
        "pages": len(reader.pages),
        "extracted_skills": extracted_skills,
        "profile": updated,
    }


@app.post("/api/jobs")
def api_add_job(body: JobCreateIn, user: Dict[str, Any] = Depends(require_user)):
    if not body.title.strip() or not body.description.strip():
        raise HTTPException(status_code=400, detail="Job title and description are required.")
    extracted = dsa.extract_skills_from_text(f"{body.title} {body.description}")
    req_skills = [s.strip() for s in (body.required_skills or []) if s.strip()] or extracted
    if not req_skills:
        req_skills = ["Python", "JavaScript", "Communication"]

    half = max(1, (len(req_skills) + 1) // 2)
    skill_tree = {
        "name": body.title.strip(),
        "children": [
            {"name": "Must-Have First", "children": [{"name": s} for s in req_skills[:half]]},
            {"name": "Next Step", "children": [{"name": s} for s in (req_skills[half:] or ["Communication"])]},
        ],
    }
    hiring_rule = {"op": "AND", "rules": [{"skill": s} for s in req_skills[:min(3, len(req_skills))]]}

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO jobs
           (owner_user_id, title, company, location, type, salary_lpa, posted, description,
            required_skills_json, bonus_skills_json, hiring_rule_json, skill_tree_json, is_custom, created_at)
           VALUES (?, ?, ?, ?, ?, ?, 'Just now', ?, ?, '[]', ?, ?, 1, ?)""",
        (
            user["id"],
            body.title.strip(),
            body.company.strip() or "Hiring Team",
            body.location.strip() or "India · Remote",
            body.type.strip() or "Full-Time",
            float(body.salary_lpa or 0),
            body.description.strip(),
            json.dumps(req_skills),
            json.dumps(hiring_rule),
            json.dumps(skill_tree),
            now_iso(),
        ),
    )
    new_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {"ok": True, "id": new_id, "extracted_skills": req_skills}


@app.delete("/api/jobs/{job_id}")
def api_delete_job(job_id: int, user: Dict[str, Any] = Depends(require_user)):
    conn = get_conn()
    conn.execute("DELETE FROM jobs WHERE id = ? AND owner_user_id = ? AND is_custom = 1", (job_id, user["id"]))
    conn.execute("DELETE FROM user_applications WHERE user_id = ? AND job_id = ?", (user["id"], job_id))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.post("/api/applications")
def api_save_application(body: ApplicationIn, user: Dict[str, Any] = Depends(require_user)):
    if body.status not in ALLOWED_APP_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status.")
    conn = get_conn()
    conn.execute(
        """INSERT INTO user_applications (user_id, job_id, status, notes, updated_at)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(user_id, job_id) DO UPDATE SET status=excluded.status, notes=excluded.notes, updated_at=excluded.updated_at""",
        (user["id"], body.job_id, body.status, body.notes.strip(), now_iso()),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "job_id": body.job_id, "status": body.status}


@app.delete("/api/applications/{job_id}")
def api_remove_application(job_id: int, user: Dict[str, Any] = Depends(require_user)):
    conn = get_conn()
    conn.execute("DELETE FROM user_applications WHERE user_id = ? AND job_id = ?", (user["id"], job_id))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.post("/api/ai-coach")
def api_ai_coach(body: CoachIn, user: Dict[str, Any] = Depends(require_user)):
    conn = get_conn()
    prof = read_profile(conn, user)
    jobs = read_jobs(conn, user["id"])
    conn.close()
    target = next((j for j in jobs if j["id"] == body.job_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Job not found")
    scored_job = dsa.score_single_job(target, prof["skills"])
    return generate_ai_coach(prof, scored_job)


@app.post("/api/grade-answer")
def api_grade_answer(body: GradeAnswerIn, user: Dict[str, Any] = Depends(require_user)):
    ans = (body.answer or "").strip()
    if len(ans) < 12:
        raise HTTPException(status_code=400, detail="Write at least a sentence or two before checking your answer.")

    conn = get_conn()
    prof = read_profile(conn, user)
    jobs = read_jobs(conn, user["id"])
    conn.close()
    target = next((j for j in jobs if j["id"] == body.job_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Job not found")
    job = dsa.score_single_job(target, prof["skills"])

    prompt = (
        f"Grade a student's mock interview answer for the role '{job['title']}' at '{job['company']}'.\n"
        f"Question: {body.question}\n"
        f"Student Answer: {ans}\n\n"
        "Return ONLY valid JSON: "
        '{"score":8,"strength":"1 short sentence","improve":"1 actionable tip","better_line":"1 crisp polished sentence"}'
    )
    raw = call_gemini_text(prompt, json_mode=True)
    if raw:
        try:
            p = json.loads(raw)
            return {
                "score": max(1, min(10, int(p.get("score", 7)))),
                "strength": str(p.get("strength", "")),
                "improve": str(p.get("improve", "")),
                "better_line": str(p.get("better_line", "")),
            }
        except Exception:
            pass

    words = len(ans.split())
    al = ans.lower()
    skill_hits = [s for s in (job["matched_skills"] + job["required_skills"]) if s.lower() in al]
    has_example = any(w in al for w in ("project", "built", "made", "created", "example", "used", "solved", "learned", "team", "banaya"))
    score = 5
    if words >= 25:
        score += 1
    if words >= 50:
        score += 1
    if skill_hits:
        score += 1
    if has_example:
        score += 2
    score = min(10, score)

    return {
        "score": score,
        "strength": (
            f"Nice clarity ({words} words)"
            + (f" and strong mention of {', '.join(list(dict.fromkeys(skill_hits))[:2])}!" if skill_hits else "!")
        ),
        "improve": (
            "Add one concrete project outcome (what changed or what you achieved) to push this to a 9–10/10."
            if not has_example
            else "Quantify your impact slightly (e.g. users helped, time saved, or competition rank)."
        ),
        "better_line": (
            f"\"In my recent project using {job['matched_skills'][0] if job['matched_skills'] else 'Python'}, "
            "I solved a real user problem step by step, tested edge cases, and delivered a working demo.\""
        ),
    }


@app.post("/api/ai-chat")
def api_ai_chat(body: ChatIn, user: Dict[str, Any] = Depends(require_user)):
    q = (body.question or "").strip()
    if not q:
        raise HTTPException(status_code=400, detail="Please enter a question.")
    conn = get_conn()
    prof = read_profile(conn, user)
    jobs = read_jobs(conn, user["id"])
    conn.close()
    target = next((j for j in jobs if j["id"] == body.job_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Job not found")
    job = dsa.score_single_job(target, prof["skills"])

    prompt = (
        f"You are SkillLens AI, a friendly career coach helping {prof['name']} prepare for {job['title']} at {job['company']}.\n"
        f"Skills: {', '.join(prof['skills'])}. Matched: {', '.join(job['matched_skills'])}. Missing: {', '.join(job['missing_skills'])}. Match: {job['score']}%.\n"
        f"Question: {q}\n"
        "Answer in 3 concise, encouraging sentences matching the user's language (Hindi/Hinglish/English)."
    )
    ans = call_gemini_text(prompt, json_mode=False)
    if ans:
        return {"answer": ans.strip()}

    ql = q.lower()
    is_hinglish = any(w in ql for w in ("kaise", "kya", "sikhu", "batao", "mera", "mujhe", "hai", "chahiye", "karu"))
    missing = job["missing_skills"]
    matched = job["matched_skills"]
    if any(w in ql for w in ("salary", "package", "lpa", "pay")):
        reply = (
            f"{job['company']} में {job['title']} का अनुमानित पैकेज ₹{job['salary_lpa']} LPA है। {', '.join(missing[:2]) or 'इंटरव्यू तैयारी'} मज़बूत करने से बेहतर ऑफर के चांस बढ़ते हैं।"
            if is_hinglish else
            f"{job['title']} at {job['company']} offers around ₹{job['salary_lpa']} LPA. Closing {', '.join(missing[:2]) or 'interview depth'} helps you negotiate stronger offers."
        )
    elif any(w in ql for w in ("missing", "learn", "gap", "sikhu", "kya")):
        if is_hinglish:
            reply = (
                f"{job['title']} के लिए पहले ये सीखें: {', '.join(missing)}! दाएँ पैनल पर '+ Skill' पर क्लिक करके देखें कि स्कोर कितना बढ़ेगा।"
                if missing else "बढ़िया! इस रोल की सभी ज़रूरी स्किल्स आपके पास पहले से हैं — अब नीचे Mock Interview Practice में जवाबों की प्रैक्टिस करें।"
            )
        else:
            reply = (
                f"For {job['title']}, focus first on: {', '.join(missing)}! Try clicking '+ Skill' on the right panel to see how much your score jumps."
                if missing else "You already match all required skills for this role! Focus on practicing answers right below in Mock Interview Practice."
            )
    elif any(w in ql for w in ("interview", "question", "sawal")):
        reply = (
            f"{job['company']} के लिए {', '.join((matched or ['अपने प्रोजेक्ट्स'])[:2])} पर 1 असली प्रोजेक्ट, रोल चुनने की वजह, और 1 मुश्किल बग जो आपने फिक्स किया — ये तीनों तैयार रखें।"
            if is_hinglish else
            f"Be ready to explain 1 real project built with {', '.join((matched or ['your main skill'])[:2])}, why you want this role at {job['company']}, and one challenge you solved."
        )
    elif any(w in ql for w in ("resume", "cover", "bio")):
        reply = f"Keep your top line short and outcome-focused: lead with {job['matched_skills'][0] if job['matched_skills'] else 'your best project'}, mention live demos, and tailor keywords to {job['title']}."
    else:
        reply = (
            f"For {job['title']} ({job['score']}% match), lead with {', '.join(matched[:3]) or 'your strongest skills'}"
            + (f" and spend this week practicing {missing[0]}." if missing else " and apply with your tailored cover note!")
        )
    return {"answer": reply}


@app.get("/api/export-report")
def api_export_report(user: Dict[str, Any] = Depends(require_user)):
    conn = get_conn()
    out = build_clean_pipeline(conn, user, threshold=60)
    conn.close()
    return JSONResponse(
        content={"exported_at": now_iso(), **out},
        headers={"Content-Disposition": 'attachment; filename="skilllens_career_report.json"'},
    )


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8060"))
    uvicorn.run(app, host="0.0.0.0", port=port)
