"""Build the frozen golden evaluation set (synthetic, labeled 0 to 3)."""
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from matcher.taxonomy.normalizer import load_taxonomy

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "golden"
SEED = 42

# First alias of each skill, used to write natural-looking resumes
NAME = {skill: aliases[0] for skill, aliases in load_taxonomy().items()}
ROLE_NOUN = {
    "backend": "backend developer",
    "frontend": "frontend developer",
    "data": "data analyst",
    "ml": "AI engineer",
}

JOBS = [
    {"job_id": "J01", "family": "backend", "title": "Junior Python FastAPI Backend Developer",
     "description": "Build REST APIs and backend services for web applications",
     "required_skills": ["python", "fastapi", "sql"], "preferred_skills": ["pytest", "docker"],
     "wrong": ["java", "spring-boot"], "min_years": 1},
    {"job_id": "J02", "family": "backend", "title": "Node.js Backend Developer",
     "description": "Build server side services and APIs for web products",
     "required_skills": ["nodejs", "expressjs", "mongodb"], "preferred_skills": ["git", "docker"],
     "wrong": ["php", "laravel"], "min_years": 1},
    {"job_id": "J03", "family": "frontend", "title": "React Frontend Developer",
     "description": "Build responsive user interfaces for web applications",
     "required_skills": ["react", "javascript", "css"], "preferred_skills": ["redux", "typescript"],
     "wrong": ["php", "laravel"], "min_years": 1},
    {"job_id": "J04", "family": "frontend", "title": "Vue Frontend Developer",
     "description": "Create interactive web pages and user interfaces",
     "required_skills": ["vue", "javascript", "html"], "preferred_skills": ["css", "git"],
     "wrong": ["angular", "csharp"], "min_years": 1},
    {"job_id": "J05", "family": "data", "title": "Python Data Analyst",
     "description": "Analyze business data and prepare reports and dashboards",
     "required_skills": ["python", "pandas", "sql"], "preferred_skills": ["numpy", "git"],
     "wrong": ["tableau", "power-bi", "excel"], "min_years": 1},
    {"job_id": "J06", "family": "data", "title": "BI Reporting Analyst",
     "description": "Prepare business reports and dashboards for managers",
     "required_skills": ["sql", "power-bi", "excel"], "preferred_skills": ["tableau", "python"],
     "wrong": ["php", "mysql"], "min_years": 1},
    {"job_id": "J07", "family": "ml", "title": "Machine Learning Intern",
     "description": "Train and evaluate models on real datasets",
     "required_skills": ["python", "machine-learning", "scikit-learn"],
     "preferred_skills": ["pandas", "numpy"], "wrong": ["excel", "tableau"], "min_years": 0},
    {"job_id": "J08", "family": "ml", "title": "AI Engineer",
     "description": "Build and deploy intelligent features for products",
     "required_skills": ["python", "pytorch", "machine-learning"],
     "preferred_skills": ["docker", "git"], "wrong": ["php", "laravel"], "min_years": 1},
]


def show(skills):
    return ", ".join(NAME[s] for s in skills)


def make_candidates(job, rng):
    req, pref = job["required_skills"], job["preferred_skills"]
    noun = ROLE_NOUN[job["family"]]
    rows = []

    def add(kind, label, years, text, tags):
        rows.append({"kind": kind, "label": label, "years_exp": years,
                     "resume_text": text, "tags": tags})

    for _ in range(3):  # ideal: every required skill plus some preferred ones
        years = job["min_years"] + rng.randint(1, 3)
        extra = rng.sample(pref, k=rng.randint(1, len(pref)))
        add("ideal", 3, years,
            f"{years} years of experience as a {noun}. Built and deployed projects using {show(req + extra)}.",
            ["experienced"])
    for _ in range(3):  # strong: exactly one required skill is missing
        years = job["min_years"] + rng.randint(0, 2)
        dropped = rng.choice(req)
        kept = [s for s in req if s != dropped]
        add("strong", 2, years,
            f"{years} years of experience as a {noun}. Worked with {show(kept + rng.sample(pref, 1))}.",
            ["experienced"])
    add("fresh_grad", 2, 0, f"Fresh graduate. Skills: {show(rng.sample(req, 2))}.",
        ["fresh_grad", "sparse"])
    for _ in range(2):  # adjacent: only one required skill
        add("adjacent", 1, rng.randint(0, 2),
            f"Student projects with {show([rng.choice(req)])} and git.", ["sparse"])
    for _ in range(2):  # hard negative: right words, wrong tools
        years = rng.randint(3, 6)
        add("hard_negative", 0, years,
            f"{years} years of experience as a {noun}. {job['description']}. Main tools: {show(job['wrong'])}.",
            ["experienced", "hard_negative"])
    add("hard_negative", 0, 2,  # keyword stuffing: only role words, no skills
        f"Looking for a {noun} role. {noun.title()} {noun.title()} {noun.title()}. "
        f"{job['description']}. Seeking opportunities to grow as a {noun}.",
        ["hard_negative"])
    add("unrelated", 0, 0, "Fresh graduate. Skills: communication, teamwork, time management.",
        ["fresh_grad", "sparse"])
    return rows


def main():
    path = OUT_DIR / "golden_v1.jsonl"
    if path.exists():
        raise SystemExit("golden_v1.jsonl already exists and is frozen. Create v2 instead.")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    records = []
    for job in JOBS:
        job_fields = {k: job[k] for k in
                      ("job_id", "title", "description", "required_skills", "preferred_skills", "min_years")}
        for i, c in enumerate(make_candidates(job, rng), start=1):
            records.append({
                "pair_id": f"{job['job_id']}-{i:02d}",
                "job": job_fields,
                "candidate": {"candidate_id": f"{job['job_id']}-C{i:02d}",
                              "resume_text": c["resume_text"], "years_exp": c["years_exp"]},
                "label": c["label"],
                "kind": c["kind"],
                "slices": c["tags"] + [job["family"]],
            })

    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for record in records:
            f.write(json.dumps(record) + "\n")

    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    (OUT_DIR / "golden_v1.sha256").write_text(f"{digest}  golden_v1.jsonl\n", encoding="utf-8")

    print("pairs:", len(records))
    print("labels:", dict(sorted(Counter(r["label"] for r in records).items())))
    print("hard negatives:", sum(r["kind"] == "hard_negative" for r in records))
    print("sparse fresh grads:", sum("sparse" in r["slices"] and "fresh_grad" in r["slices"] for r in records))
    print("sha256:", digest)


if __name__ == "__main__":
    main()

    