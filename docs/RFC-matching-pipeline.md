# RFC: Smart Resume-to-Job Matching Assistant

Author: Muhammad Luqman | Status: Draft | Scale: 50,000 candidates, 5,000 active jobs

## 1. Two-Stage Architecture

Scoring all 50,000 candidates with a careful model for every job would be
too slow. So the system works in two stages.

**Stage 1: fast recall (target under 25 ms).** A skill inverted index maps
each skill to the candidates who have it. For a job, we look up its required
skills, count how many each candidate matches, and keep the top 100.

**Stage 2: explainable re-ranking (target under 125 ms).** Only those 100
candidates are scored from 0 to 100. The score uses required-skill coverage,
preferred-skill coverage and years of experience, and lists the missing skills.
If a candidate is missing 50% or more of the required skills, the score is
capped, so good resume wording cannot hide missing skills.

Stage 1 is built for speed and Stage 2 for accuracy and explanation.
Total p95 target: under 150 ms.

## 2. Skill Taxonomy and API Contract

**Normalization.** Every skill from a resume or job is trimmed, lowercased and
looked up in an alias table, so different spellings count as one skill.
Skills that are not in the table are saved as "unmapped" and reviewed later.

| Raw text                 | Canonical skill  |
| ------------------------ | ---------------- |
| Node.js, NodeJS, node js | nodejs           |
| React.js, ReactJS        | react            |
| Vue3, Vue.js             | vue              |
| scikit-learn, sklearn    | scikit-learn     |
| Postgres, PostgreSQL     | postgresql       |
| Mongo, mongo db          | mongodb          |
| ML, Machine Learning     | machine-learning |
| Python3, py              | python           |

**Required vs nice-to-have.** Each job has required (mandatory) skills and
preferred (nice-to-have) skills. Score out of 100:

- 70 points: share of required skills matched
- 20 points: share of preferred skills matched
- 10 points: experience level fit

If a candidate is missing 50% or more of the required skills, the score is
capped at 40.

**Example API response (Week 3 FastAPI endpoint):**

```json
{
  "job_id": "J001",
  "candidate_id": "C017",
  "score": 67,
  "score_capped": false,
  "matched_required": ["python", "machine-learning"],
  "missing_required": ["docker"],
  "matched_preferred": ["git"],
  "missing_preferred": ["sql"],
  "score_breakdown": {
    "required_skills": 47,
    "preferred_skills": 10,
    "experience": 10
  },
  "model_version": "rules-v1.0",
  "upskilling_tip": "Learn Docker basics to cover the one missing required skill."
}
```

## 3. Anti-Leakage Split and Fairness

**Chronological split.** Applications are split by date, not randomly:

- Train: January to April 2026V
- Validation: May 2026
- Test: June 2026

A random split would put applications from the same period in both train and
test. The model could then learn patterns it would not have at prediction time.
Leakage makes test results look better than real results. With a time split,
we only test on the future, like in production. Candidates and jobs seen in
training are also tracked, so we can check how the system works on new ones.

**Excluded features.** These fields are never used for scoring:

- Direct: gender, age or date of birth, name, photo
- Proxies: city, university name, graduation year (it can reveal age),
  address or postal code

City is kept in the data only for reporting and fairness checks, not for ranking.

**Fairness check.** Before each release, we compare shortlist rates across
groups, such as city and experience level. If one group's rate is far lower
without a skills-based reason, the release is blocked and reviewed.

## 4. Speed Targets and Failure Plan

**Targets (design goals, not measured results yet):**

- Stage 1: under 25 ms
- Stage 2: under 125 ms
- Whole request: p95 under 150 ms, which means 95 out of 100 requests are
  faster than this

**Failure plan:**

| What fails                          | What the system does                                                                                              |
| ----------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| ML or embedding model does not load | Fall back to the rule-based scorer (`rules-v1.0`), which is deterministic, and report the version in the response |
| Stage 2 is too slow                 | Return the Stage 1 top results with a basic skill-count score                                                     |
| Skill is not in the taxonomy        | Log it as unmapped for review, and do not crash                                                                   |
| Resume has no recognizable skills   | Return score 0 with a clear message                                                                               |
| Invalid request                     | Return a clear 422 validation error                                                                               |

**Monitoring.** We track p95 latency, error rate, fallback rate and the number
of unmapped skills. If the fallback rate rises above an agreed limit, we roll
back to the previous model version.
