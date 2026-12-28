import copy
import json
from pathlib import Path

import pytest

from matcher.ranking.hybrid_matcher import (
    Candidate,
    HybridMatcher,
    Job,
    experience_alignment,
    load_config,
    skill_coverage,
    text_similarity,
)

GOLDEN = Path(__file__).resolve().parents[1] / "data" / "golden" / "golden_v1.jsonl"

JOB = Job(
    job_id="J1",
    title="Junior Python FastAPI Backend Developer",
    description="Build REST APIs with Python and FastAPI using SQL databases",
    required_skills=["python", "fastapi", "sql"],
    preferred_skills=["pytest", "docker"],
    min_years=1,
)
GOOD = Candidate(
    candidate_id="C1",
    years_exp=2,
    resume_text="Built REST APIs with Python, FastAPI and SQL. Wrote Pytest tests. Used Docker.",
)
WEAK = Candidate(
    candidate_id="C2",
    years_exp=5,
    resume_text="Java Spring Boot backend developer building REST APIs with Oracle.",
)


def cap_test_config(min_mandatory):
    """Weights that let preferred skills and experience push a score above the cap."""
    config = copy.deepcopy(load_config())
    config["weights"] = {
        "mandatory_skill_coverage": 0.10,
        "preferred_skill_coverage": 0.45,
        "text_similarity_cosine": 0.15,
        "experience_alignment": 0.30,
    }
    config["guardrail"]["min_mandatory_coverage"] = min_mandatory
    return config


def golden_pairs():
    with open(GOLDEN, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# ---------- config ----------

def test_config_weights_sum_to_one():
    assert abs(sum(load_config()["weights"].values()) - 1.0) < 1e-6


def test_config_rejects_weights_that_do_not_sum_to_one(tmp_path):
    bad = copy.deepcopy(load_config())
    bad["weights"]["mandatory_skill_coverage"] = 0.5
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError):
        load_config(path)


# ---------- single components ----------

def test_skill_coverage_lists_matched_and_missing():
    assert skill_coverage({"python"}, ["python", "sql"]) == (0.5, ["python"], ["sql"])


def test_skill_coverage_with_no_wanted_skills_is_full():
    assert skill_coverage({"python"}, []) == (1.0, [], [])


def test_experience_alignment_bounds():
    assert experience_alignment(0.5, 1) == 0.5
    assert experience_alignment(3, 1) == 1.0
    assert experience_alignment(0, 0) == 1.0


def test_text_similarity_empty_and_identical():
    assert text_similarity("", "python developer") == 0.0
    same = "python fastapi backend developer"
    assert text_similarity(same, same) > 0.99


# ---------- mandatory-skill cap ----------

def test_cap_limits_score_when_mandatory_skills_are_missing():
    candidate = Candidate(candidate_id="C3", years_exp=5, resume_text="Wrote Pytest tests. Used Docker.")
    config = cap_test_config(0.5)
    capped = HybridMatcher(config).score(candidate, JOB)
    uncapped = HybridMatcher(cap_test_config(0.0)).score(candidate, JOB)
    assert uncapped.score > 55 and not uncapped.capped
    assert capped.capped is True
    assert capped.score == config["guardrail"]["capped_max_score"]


def test_cap_not_applied_at_exactly_the_threshold():
    job = Job(job_id="J2", title="Python SQL developer", required_skills=["python", "sql"],
              preferred_skills=["pytest", "docker"], min_years=1)
    candidate = Candidate(candidate_id="C4", years_exp=3,
                          resume_text="Python projects. Wrote Pytest tests. Used Docker.")
    result = HybridMatcher(cap_test_config(0.5)).score(candidate, job)
    assert result.matched_required == ["python"]
    assert result.capped is False
    assert result.score > 55


# ---------- explainable output ----------

def test_good_candidate_beats_weak_candidate():
    matcher = HybridMatcher()
    good, weak = matcher.score(GOOD, JOB), matcher.score(WEAK, JOB)
    assert good.score > weak.score
    assert good.missing_required == []
    assert weak.missing_required == ["fastapi", "python", "sql"]


def test_breakdown_has_all_components_and_adds_up_to_score():
    result = HybridMatcher().score(GOOD, JOB)
    assert set(result.breakdown) == set(load_config()["weights"])
    assert not result.capped
    assert abs(sum(result.breakdown.values()) - result.score) <= 0.05


def test_empty_resume_scores_zero_and_lists_everything_missing():
    result = HybridMatcher().score(Candidate(candidate_id="C0", resume_text="", years_exp=0), JOB)
    assert result.score == 0.0
    assert result.missing_required == ["fastapi", "python", "sql"]
    assert result.model_version == "hybrid-v1.0"


# ---------- ranking ----------

def test_ranking_is_repeatable_and_ties_break_by_id():
    twin_a = Candidate(candidate_id="C9", years_exp=2, resume_text="Python and SQL")
    twin_b = Candidate(candidate_id="C5", years_exp=2, resume_text="Python and SQL")
    matcher = HybridMatcher()
    first = [r.candidate_id for r in matcher.rank([twin_a, twin_b, GOOD], JOB)]
    second = [r.candidate_id for r in matcher.rank([twin_b, GOOD, twin_a], JOB)]
    assert first == second
    assert first.index("C5") < first.index("C9")


def test_rank_top_k():
    top = HybridMatcher().rank([WEAK, GOOD], JOB, top_k=1)
    assert [r.candidate_id for r in top] == ["C1"]


# ---------- every golden pair stays inside 0 to 100 ----------

MATCHER = HybridMatcher()


@pytest.mark.parametrize("pair", golden_pairs(), ids=lambda p: p["pair_id"])
def test_every_golden_score_is_between_0_and_100(pair):
    result = MATCHER.score(Candidate(**pair["candidate"]), Job(**pair["job"]))
    assert 0.0 <= result.score <= 100.0
    weights = MATCHER.weights
    for name, points in result.breakdown.items():
        assert 0.0 <= points <= weights[name] * 100 + 0.01

        