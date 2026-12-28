"""Hybrid keyword + semantic matcher with an explainable result."""
import json
from pathlib import Path

from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from matcher.taxonomy.normalizer import extract_skills

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "ranking.json"
MODEL_VERSION = "hybrid-v1.0"


class Job(BaseModel):
    job_id: str
    title: str = ""
    description: str = ""
    required_skills: list[str]
    preferred_skills: list[str] = []
    min_years: float = 0


class Candidate(BaseModel):
    candidate_id: str
    resume_text: str
    years_exp: float = 0


class MatchResult(BaseModel):
    candidate_id: str
    job_id: str
    score: float = Field(ge=0, le=100)
    capped: bool
    matched_required: list[str]
    missing_required: list[str]
    matched_preferred: list[str]
    missing_preferred: list[str]
    breakdown: dict[str, float]
    model_version: str


def load_config(path: Path = CONFIG_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        config = json.load(f)
    total = sum(config["weights"].values())
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"Weights must add up to 1.0, got {total}")
    return config


def skill_coverage(have: set[str], wanted: list[str]) -> tuple[float, list[str], list[str]]:
    """Share of wanted skills the candidate has, plus matched and missing lists."""
    wanted_set = set(wanted)
    if not wanted_set:
        return 1.0, [], []
    matched = sorted(wanted_set & have)
    missing = sorted(wanted_set - have)
    return len(matched) / len(wanted_set), matched, missing


def text_similarity(resume_text: str, job_text: str) -> float:
    """TF-IDF cosine similarity between a resume and a job description (0 to 1)."""
    if not resume_text.strip() or not job_text.strip():
        return 0.0
    vectorizer = TfidfVectorizer(sublinear_tf=True, ngram_range=(1, 2), stop_words="english")
    try:
        matrix = vectorizer.fit_transform([job_text, resume_text])
    except ValueError:  # no usable words after cleaning
        return 0.0
    return float(min(1.0, max(0.0, cosine_similarity(matrix[0], matrix[1])[0, 0])))


def experience_alignment(years: float, min_years: float) -> float:
    if min_years <= 0:
        return 1.0
    return min(1.0, max(0.0, years / min_years))


class HybridMatcher:
    def __init__(self, config: dict | None = None) -> None:
        self.config = config or load_config()
        self.weights: dict[str, float] = self.config["weights"]
        guardrail = self.config["guardrail"]
        self.min_mandatory: float = guardrail["min_mandatory_coverage"]
        self.cap: float = guardrail["capped_max_score"]

    def score(self, candidate: Candidate, job: Job) -> MatchResult:
        have = set(extract_skills(candidate.resume_text)["canonical_skills"])
        mandatory, matched_req, missing_req = skill_coverage(have, job.required_skills)
        preferred, matched_pref, missing_pref = skill_coverage(have, job.preferred_skills)

        parts = {
            "mandatory_skill_coverage": mandatory,
            "preferred_skill_coverage": preferred,
            "text_similarity_cosine": text_similarity(
                candidate.resume_text, f"{job.title} {job.description}"
            ),
            "experience_alignment": experience_alignment(candidate.years_exp, job.min_years),
        }
        raw = sum(self.weights[name] * value for name, value in parts.items()) * 100

        capped = mandatory < self.min_mandatory and raw > self.cap
        final = self.cap if capped else raw
        final = max(0.0, min(100.0, final))

        return MatchResult(
            candidate_id=candidate.candidate_id,
            job_id=job.job_id,
            score=round(final, 2),
            capped=capped,
            matched_required=matched_req,
            missing_required=missing_req,
            matched_preferred=matched_pref,
            missing_preferred=missing_pref,
            breakdown={n: round(self.weights[n] * v * 100, 2) for n, v in parts.items()},
            model_version=MODEL_VERSION,
        )

    def rank(self, candidates: list[Candidate], job: Job, top_k: int | None = None) -> list[MatchResult]:
        results = [self.score(candidate, job) for candidate in candidates]
        # Highest score first; ties are broken by candidate id so results are repeatable
        results.sort(key=lambda r: (-r.score, r.candidate_id))
        return results[:top_k] if top_k else results

        