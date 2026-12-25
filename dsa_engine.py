"""
Matching, sorting, threshold lookup, and skill-tree utilities for SkillLens AI.
"""

import re
import time
from typing import Any, Callable, Dict, List, Set, Tuple


# Master skill dictionary (kept clean and practical for Indian tech roles)
KNOWN_SKILLS: List[str] = [
    "JavaScript", "HTML", "CSS", "Python", "C", "Java", "PHP", "MySQL",
    "AI Prompt Engineering", "SQL", "TypeScript", "C++", "React", "Node.js",
    "FastAPI", "Flask", "Django", "SQLite", "MongoDB", "PostgreSQL",
    "Git", "GitHub", "REST APIs", "JSON", "Bootstrap", "Tailwind CSS",
    "Data Structures", "Algorithms", "OOP", "DBMS", "Operating Systems",
    "Computer Networks", "Linux", "Cloud Deployment", "Render", "Docker",
    "Machine Learning", "Deep Learning", "OpenCV", "MediaPipe", "AI Agents",
    "NLP", "LLMs", "Data Analysis", "Excel", "Power BI", "Arduino",
    "Raspberry Pi", "ESP32-CAM", "IoT", "Robotics", "Figma", "UI/UX",
    "Problem Solving", "Communication", "Debate", "Leadership", "Teamwork",
]

# Simple synonym map (Strings + lookup) to catch real-world wording
SKILL_ALIASES: Dict[str, str] = {
    "js": "JavaScript",
    "es6": "JavaScript",
    "html5": "HTML",
    "css3": "CSS",
    "py": "Python",
    "python3": "Python",
    "prompt engineering": "AI Prompt Engineering",
    "ai prompt": "AI Prompt Engineering",
    "dsa": "Data Structures",
    "data structure": "Data Structures",
    "object oriented": "OOP",
    "object-oriented": "OOP",
    "rest api": "REST APIs",
    "restful api": "REST APIs",
    "api": "REST APIs",
    "apis": "REST APIs",
    "ml": "Machine Learning",
    "llm": "LLMs",
    "gemini": "LLMs",
    "chatgpt": "LLMs",
    "openai": "LLMs",
    "responsive ui": "CSS",
    "responsive design": "CSS",
    "mysql database": "MySQL",
    "database": "SQL",
    "postgres": "PostgreSQL",
    "git hub": "GitHub",
    "ui ux": "UI/UX",
    "cloud": "Cloud Deployment",
    "deployment": "Cloud Deployment",
    "esp32": "ESP32-CAM",
    "arduino uno": "Arduino",
    "ts": "TypeScript",
    "cpp": "C++",
    "reactjs": "React",
    "nodejs": "Node.js",
}


# ---------------------------------------------------------------------------
# 1. STRINGS: Normalization, Tokenization, Extraction & Highlighting
# ---------------------------------------------------------------------------
def clean_text(text: str) -> str:
    """Normalize whitespace, lowercase, and strip noisy punctuation."""
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9+#.\-/\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_skills_from_text(raw_text: str) -> List[str]:
    """Extract canonical skills from any resume, LinkedIn PDF, or JD string."""
    norm = f" {clean_text(raw_text)} "
    found: List[str] = []
    seen_lower: Set[str] = set()

    # Exact canonical skill matching with safe word boundaries
    for skill in KNOWN_SKILLS:
        s_low = skill.lower()
        pattern = r"(?<![a-z0-9])" + re.escape(s_low) + r"(?![a-z0-9])"
        if re.search(pattern, norm):
            if s_low not in seen_lower:
                found.append(skill)
                seen_lower.add(s_low)

    # Alias matching (e.g. 'js' -> 'JavaScript', 'dsa' -> 'Data Structures')
    for alias, canonical in SKILL_ALIASES.items():
        pattern = r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])"
        if re.search(pattern, norm):
            c_low = canonical.lower()
            if c_low not in seen_lower:
                found.append(canonical)
                seen_lower.add(c_low)

    return found


def extract_keywords_stats(raw_text: str, limit: int = 12) -> List[Dict[str, Any]]:
    """Frequency counter using String tokenization + Array sorting."""
    stopwords = {
        "the", "and", "for", "with", "that", "this", "from", "have", "will",
        "your", "are", "you", "our", "into", "about", "using", "build", "work",
        "team", "good", "strong", "skills", "knowledge", "experience", "role",
        "ability", "looking", "candidate", "must", "plus", "years", "year",
        "all", "who", "can", "was", "were", "been", "being", "their", "them",
        "also", "well", "more", "some", "such", "other", "than", "then", "into",
    }
    tokens = clean_text(raw_text).split(" ")
    counts: Dict[str, int] = {}
    for tok in tokens:
        t = tok.strip(".-/")
        if len(t) >= 3 and t not in stopwords and not t.isdigit():
            counts[t] = counts.get(t, 0) + 1

    pairs = [{"word": w, "count": c} for w, c in counts.items()]
    sorted_pairs, _ = merge_sort(pairs, key_fn=lambda x: x["count"], descending=True)
    return sorted_pairs[:limit]


def highlight_skill_matches(text: str, matched: List[str], missing: List[str]) -> Dict[str, Any]:
    """Return structured token match counts for UI inspection."""
    norm = clean_text(text)
    tokens = norm.split(" ") if norm else []
    return {
        "word_count": len(tokens),
        "char_count": len(text or ""),
        "matched_count": len(matched),
        "missing_count": len(missing),
    }


# ---------------------------------------------------------------------------
# 2. RECURSION: Skill Roadmap Tree & Boolean Hiring-Rule Evaluation
# ---------------------------------------------------------------------------
def annotate_skill_tree(node: Dict[str, Any], user_skills_lower: Set[str]) -> Dict[str, Any]:
    """Recursively walk a nested skill prerequisite tree and mark have/missing."""
    children = node.get("children", [])
    if not children:
        # Leaf node = actual skill check
        label = node["name"]
        check_key = node.get("skill", label).lower()
        have = check_key in user_skills_lower
        return {
            "name": label,
            "skill": node.get("skill", label),
            "have": have,
            "children": [],
            "progress": 100 if have else 0,
        }

    annotated_children = [annotate_skill_tree(child, user_skills_lower) for child in children]
    avg_progress = round(sum(c["progress"] for c in annotated_children) / len(annotated_children))
    return {
        "name": node["name"],
        "have": avg_progress == 100,
        "progress": avg_progress,
        "children": annotated_children,
    }


def get_tree_depth(node: Dict[str, Any]) -> int:
    """Recursively compute maximum depth of a skill tree."""
    children = node.get("children", [])
    if not children:
        return 1
    return 1 + max(get_tree_depth(child) for child in children)


def collect_missing_skills_recursive(node: Dict[str, Any]) -> List[str]:
    """Recursively collect every missing leaf skill in dependency order."""
    children = node.get("children", [])
    if not children:
        if node.get("have") is False:
            return [node.get("skill", node["name"])]
        return []
    result: List[str] = []
    for child in children:
        result.extend(collect_missing_skills_recursive(child))
    return result


def evaluate_rule_tree(rule: Dict[str, Any], user_skills_lower: Set[str]) -> Tuple[bool, str]:
    """
    Recursively evaluate nested hiring rules, e.g.:
      {"op": "AND", "rules": [
          {"skill": "Python"},
          {"op": "OR", "rules": [{"skill": "MySQL"}, {"skill": "PHP"}]}
      ]}
    Returns (passed: bool, human_readable_trace: str).
    """
    if "skill" in rule:
        s = rule["skill"]
        ok = s.lower() in user_skills_lower
        return ok, f"{'✓' if ok else '✗'} {s}"

    op = rule.get("op", "AND").upper()
    sub_results = [evaluate_rule_tree(r, user_skills_lower) for r in rule.get("rules", [])]
    if not sub_results:
        return True, "TRUE"

    flags = [r[0] for r in sub_results]
    exprs = [r[1] for r in sub_results]
    passed = all(flags) if op == "AND" else any(flags)
    joined = f" {op} ".join(exprs)
    return passed, f"({joined})"


# ---------------------------------------------------------------------------
# 3. SORTING: Hand-Written Recursive Merge Sort O(n log n)
# ---------------------------------------------------------------------------
def merge_sort(
    arr: List[Any],
    key_fn: Callable[[Any], Any],
    descending: bool = True,
) -> Tuple[List[Any], Dict[str, Any]]:
    """
    Sort an array using recursive Merge Sort.
    Returns (sorted_array, metrics_dict with comparisons, merges, time_ms).
    """
    stats = {"comparisons": 0, "merges": 0}
    start = time.perf_counter()

    def _merge(left: List[Any], right: List[Any]) -> List[Any]:
        stats["merges"] += 1
        merged: List[Any] = []
        i = 0
        j = 0
        while i < len(left) and j < len(right):
            stats["comparisons"] += 1
            lv = key_fn(left[i])
            rv = key_fn(right[j])
            take_left = (lv >= rv) if descending else (lv <= rv)
            if take_left:
                merged.append(left[i])
                i += 1
            else:
                merged.append(right[j])
                j += 1
        merged.extend(left[i:])
        merged.extend(right[j:])
        return merged

    def _sort(items: List[Any]) -> List[Any]:
        if len(items) <= 1:
            return items[:]
        mid = len(items) // 2
        left_sorted = _sort(items[:mid])
        right_sorted = _sort(items[mid:])
        return _merge(left_sorted, right_sorted)

    sorted_arr = _sort(arr)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 3)
    return sorted_arr, {
        "algorithm": "Merge Sort",
        "complexity": "O(n log n)",
        "array_size": len(arr),
        "comparisons": stats["comparisons"],
        "merges": stats["merges"],
        "time_ms": elapsed_ms,
    }


# ---------------------------------------------------------------------------
# 4. BINARY SEARCH: O(log n) Threshold Cutoff + Exact Step Log
# ---------------------------------------------------------------------------
def binary_search_min_score(
    desc_sorted_jobs: List[Dict[str, Any]],
    threshold: int,
) -> Dict[str, Any]:
    """
    Given jobs sorted DESCENDING by match score, find how many jobs have
    score >= threshold using Binary Search in O(log n) time.
    """
    low = 0
    high = len(desc_sorted_jobs) - 1
    ans_index = -1
    steps: List[Dict[str, Any]] = []
    step_num = 0

    while low <= high:
        step_num += 1
        mid = (low + high) // 2
        mid_job = desc_sorted_jobs[mid]
        val = mid_job["score"]
        passed = val >= threshold
        steps.append({
            "step": step_num,
            "low": low,
            "high": high,
            "mid": mid,
            "job_title": mid_job["title"],
            "score": val,
            "threshold": threshold,
            "passed": passed,
            "decision": f"move low = {mid + 1}" if passed else f"move high = {mid - 1}",
        })
        if passed:
            ans_index = mid
            low = mid + 1
        else:
            high = mid - 1

    # Compare fairly against linear scan checks
    linear_steps = len(desc_sorted_jobs)
    return {
        "algorithm": "Binary Search",
        "complexity": "O(log n)",
        "threshold": threshold,
        "matched_count": ans_index + 1,
        "total_count": len(desc_sorted_jobs),
        "cutoff_index": ans_index,
        "binary_steps": step_num,
        "linear_steps": linear_steps,
        "saved_checks": max(0, linear_steps - step_num),
        "steps": steps,
    }


# ---------------------------------------------------------------------------
# 5. FULL MATCH PIPELINE (Arrays + Strings + Recursion + Sort + Binary Search)
# ---------------------------------------------------------------------------
def score_single_job(job: Dict[str, Any], user_skills: List[str]) -> Dict[str, Any]:
    """Compute exact string match, annotated recursive tree, and rule result."""
    user_lower = {s.strip().lower() for s in user_skills if s.strip()}
    required = job.get("required_skills", [])

    matched: List[str] = []
    missing: List[str] = []
    for req in required:
        if req.lower() in user_lower:
            matched.append(req)
        else:
            missing.append(req)

    # Also catch nice-to-have bonus skills
    bonus = [b for b in job.get("bonus_skills", []) if b.lower() in user_lower]
    base_score = (len(matched) / len(required)) * 90 if required else 0
    bonus_score = min(10, len(bonus) * 5)
    score = min(100, round(base_score + bonus_score))

    # Build/annotate recursive skill tree
    raw_tree = job.get("skill_tree") or {
        "name": job["title"],
        "children": [{"name": s, "skill": s} for s in required],
    }
    annotated_tree = annotate_skill_tree(raw_tree, user_lower)
    depth = get_tree_depth(annotated_tree)
    recursive_missing = collect_missing_skills_recursive(annotated_tree)

    # Recursively check hiring rule expression
    rule_tree = job.get("hiring_rule") or (
        {"op": "AND", "rules": [{"skill": s} for s in required[:2]]} if required else {"op": "AND", "rules": []}
    )
    rule_passed, rule_trace = evaluate_rule_tree(rule_tree, user_lower)

    return {
        **job,
        "score": score,
        "matched_skills": matched,
        "missing_skills": missing,
        "bonus_matched": bonus,
        "skill_tree_annotated": annotated_tree,
        "tree_depth": depth,
        "recursive_missing": recursive_missing,
        "rule_passed": rule_passed,
        "rule_trace": rule_trace,
        "linkedin_jobs_url": (
            f"https://www.linkedin.com/jobs/search/?keywords="
            f"{job['title'].replace(' ', '%20')}&location=India"
        ),
    }


def run_match_pipeline(
    jobs: List[Dict[str, Any]],
    user_skills: List[str],
    search_query: str = "",
    sort_by: str = "score",
    threshold: int = 60,
    only_above_threshold: bool = False,
) -> Dict[str, Any]:
    """Execute the full DSA pipeline and return results + live execution metrics."""
    # Step 1: Score every job (Arrays + Strings + Recursion)
    scored: List[Dict[str, Any]] = [score_single_job(j, user_skills) for j in jobs]

    # Step 2: Filter by search query (String matching)
    q = clean_text(search_query)
    if q:
        filtered = []
        for j in scored:
            haystack = clean_text(
                f"{j['title']} {j['company']} {j['location']} {j['description']} "
                + " ".join(j.get("required_skills", []))
            )
            if q in haystack:
                filtered.append(j)
    else:
        filtered = scored

    # Step 3: Merge Sort DESC by score (always required for valid Binary Search!)
    score_sorted, score_sort_metrics = merge_sort(
        filtered, key_fn=lambda x: x["score"], descending=True
    )

    # Step 4: Binary Search threshold lookup on score-sorted array
    bs_result = binary_search_min_score(score_sorted, threshold)

    # Step 5: Display sorting by user's chosen criterion (Merge Sort)
    if sort_by == "salary":
        display_jobs, display_sort_metrics = merge_sort(
            filtered, key_fn=lambda x: float(x.get("salary_lpa", 0)), descending=True
        )
    elif sort_by == "missing":
        display_jobs, display_sort_metrics = merge_sort(
            filtered, key_fn=lambda x: len(x["missing_skills"]), descending=False
        )
    elif sort_by == "title":
        display_jobs, display_sort_metrics = merge_sort(
            filtered, key_fn=lambda x: x["title"].lower(), descending=False
        )
    else:
        display_jobs, display_sort_metrics = score_sorted, score_sort_metrics

    if only_above_threshold:
        display_jobs = [j for j in display_jobs if j["score"] >= threshold]

    avg_score = round(sum(j["score"] for j in score_sorted) / len(score_sorted)) if score_sorted else 0
    max_depth = max((j["tree_depth"] for j in score_sorted), default=0)

    return {
        "jobs": display_jobs,
        "summary": {
            "total_jobs": len(filtered),
            "avg_score": avg_score,
            "matched_above_threshold": bs_result["matched_count"],
            "max_tree_depth": max_depth,
            "user_skill_count": len(user_skills),
        },
        "dsa_metrics": {
            "sort": display_sort_metrics,
            "binary_search": bs_result,
            "search_query": search_query,
            "string_tokens_checked": len(filtered),
            "recursion": {
                "algorithm": "Recursive Tree Traversal & Rule Eval",
                "max_depth": max_depth,
                "nodes_evaluated": sum(len(j["required_skills"]) for j in filtered),
            },
        },
    }
