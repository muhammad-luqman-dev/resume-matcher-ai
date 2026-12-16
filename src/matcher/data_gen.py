"""Seeded synthetic data for the resume matcher."""
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

CITIES = ["Peshawar", "Kohat", "Lahore", "Karachi", "Islamabad", "Rawalpindi"]

# The same skill is written in different "messy" ways on purpose
SKILLS = {
    "python": ["Python", "python ", "PYTHON"],
    "nodejs": ["Node.js", "NodeJS", "node js"],
    "react": ["React", "ReactJS", "React.js "],
    "mongodb": ["MongoDB", "mongo db", "Mongo"],
    "sql": ["SQL", "sql", "Sql "],
    "ml": ["Machine Learning", "ML", "machine learning "],
    "git": ["Git", "git", "GIT "],
    "docker": ["Docker", "docker ", "DOCKER"],
}

TITLES = ["Python Developer", "MERN Stack Developer", "ML Intern",
          "Backend Developer", "Frontend Developer", "Data Analyst"]

# A fixed date, never datetime.now(), so every run gives the same result
START_DATE = datetime(2026, 1, 1)

# Maps every messy spelling back to one skill name
CANONICAL = {alias: name for name, aliases in SKILLS.items() for alias in aliases}


def make_candidates(rng, count=300):
    candidates = []
    for i in range(1, count + 1):
        years = rng.choice([0, 0, 1, 2, 3, 5, 8])
        # Fresh graduates get fewer skills (sparse profiles)
        how_many = rng.randint(1, 2) if years == 0 else rng.randint(3, 6)
        picked = rng.sample(list(SKILLS), how_many)
        raw_skills = [rng.choice(SKILLS[name]) for name in picked]
        candidates.append({
            "candidate_id": f"C{i:03d}",
            "city": rng.choice(CITIES),
            "years_exp": years,
            "raw_skills": raw_skills,
            "resume_text": f"{years} years of experience. Skills: {', '.join(raw_skills)}.",
        })
    return candidates


def make_jobs(rng, count=60):
    jobs = []
    for i in range(1, count + 1):
        required_count = rng.randint(2, 4)
        preferred_count = rng.randint(1, 2)
        # Sample together so a skill can't be both required and preferred
        picked = rng.sample(list(SKILLS), required_count + preferred_count)
        skills = [rng.choice(SKILLS[name]) for name in picked]
        created = START_DATE + timedelta(days=rng.randint(0, 150),
                                         hours=rng.randint(0, 23))
        jobs.append({
            "job_id": f"J{i:03d}",
            "title": rng.choice(TITLES),
            "required_skills": skills[:required_count],
            "preferred_skills": skills[required_count:],
            "created_at": created.isoformat(),
        })
    return jobs


def make_outcomes(rng, candidates, jobs, count=1200):
    outcomes = []
    # Each number is one unique candidate-job pair, so no duplicates
    for pair in rng.sample(range(len(candidates) * len(jobs)), count):
        c_index, j_index = divmod(pair, len(jobs))
        candidate, job = candidates[c_index], jobs[j_index]

        have = {CANONICAL[s] for s in candidate["raw_skills"]}
        need = {CANONICAL[s] for s in job["required_skills"]}
        # Better skill match means a better chance of being shortlisted
        chance = 0.1 + 0.7 * len(have & need) / len(need)

        applied = datetime.fromisoformat(job["created_at"]) + timedelta(
            days=rng.randint(0, 29), hours=rng.randint(1, 23))
        outcomes.append({
            "candidate_id": candidate["candidate_id"],
            "job_id": job["job_id"],
            "applied_at": applied.isoformat(),
            "shortlisted": int(rng.random() < chance),
        })
    return outcomes


def generate_dataset(seed=42):
    rng = random.Random(seed)
    candidates = make_candidates(rng)
    jobs = make_jobs(rng)
    outcomes = make_outcomes(rng, candidates, jobs)
    return {"candidates": candidates, "jobs": jobs, "outcomes": outcomes}


def write_jsonl(dataset, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in dataset.items():
        # Fixed newline so files are the same on Windows and Linux
        with open(folder / f"{name}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
        print(name, len(rows))


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    write_jsonl(generate_dataset(seed=42), root / "data" / "synthetic")
    