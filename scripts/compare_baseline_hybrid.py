"""Compare a pure keyword baseline with the hybrid matcher on the frozen golden set."""
import hashlib
import json
import math
import re
from collections import defaultdict
from pathlib import Path

from matcher.ranking.hybrid_matcher import Candidate, HybridMatcher, Job

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "data" / "golden" / "golden_v1.jsonl"
CHECKSUM = ROOT / "data" / "golden" / "golden_v1.sha256"
REPORT = ROOT / "docs" / "benchmark_results.md"
WORD = re.compile(r"[a-z0-9+#]+")


def verify_frozen() -> None:
    """Refuse to run if the golden set was changed after it was frozen."""
    expected = CHECKSUM.read_text(encoding="utf-8").split()[0]
    actual = hashlib.sha256(GOLDEN.read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f"Golden set changed! expected {expected}, got {actual}")


def load_pairs() -> list[dict]:
    with open(GOLDEN, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def words(text: str) -> set[str]:
    return set(WORD.findall(text.lower()))


def baseline_score(resume_text: str, job: Job) -> float:
    """Pure keyword overlap: share of the job's words that appear in the resume."""
    skills = " ".join(s.replace("-", " ") for s in job.required_skills + job.preferred_skills)
    job_words = words(f"{job.title} {job.description} {skills}")
    return len(words(resume_text) & job_words) / len(job_words)


def precision_at_k(labels: list[int], k: int = 5, relevant: int = 2) -> float:
    return sum(1 for label in labels[:k] if label >= relevant) / k


def dcg(labels: list[int], k: int) -> float:
    return sum((2**label - 1) / math.log2(i + 2) for i, label in enumerate(labels[:k]))


def ndcg_at_k(labels: list[int], k: int = 10) -> float:
    ideal = dcg(sorted(labels, reverse=True), k)
    return dcg(labels, k) / ideal if ideal else 0.0


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def evaluate(pairs: list[dict]) -> dict:
    matcher = HybridMatcher()
    by_job = defaultdict(list)
    for pair in pairs:
        by_job[pair["job"]["job_id"]].append(pair)

    stats = {name: defaultdict(list) for name in ("baseline", "hybrid")}
    hard_total = sum(1 for p in pairs if p["kind"] == "hard_negative")
    hard_in_top5 = {"baseline": 0, "hybrid": 0}

    for _, items in sorted(by_job.items()):
        job = Job(**items[0]["job"])
        family = items[0]["slices"][-1]
        scored = {"baseline": [], "hybrid": []}
        for pair in items:
            cand = Candidate(**pair["candidate"])
            scored["baseline"].append((baseline_score(cand.resume_text, job), cand.candidate_id, pair))
            scored["hybrid"].append((matcher.score(cand, job).score, cand.candidate_id, pair))
        for name, rows in scored.items():
            rows.sort(key=lambda r: (-r[0], r[1]))  # best first; ties broken by id
            labels = [r[2]["label"] for r in rows]
            stats[name]["p5"].append(precision_at_k(labels))
            stats[name]["ndcg10"].append(ndcg_at_k(labels))
            stats[name][f"p5_{family}"].append(precision_at_k(labels))
            hard_in_top5[name] += sum(1 for r in rows[:5] if r[2]["kind"] == "hard_negative")
    return {"stats": stats, "hard_in_top5": hard_in_top5, "hard_total": hard_total}


def build_table(result: dict) -> str:
    s, hard, total = result["stats"], result["hard_in_top5"], result["hard_total"]
    lines = ["| Metric | Baseline (keywords) | Hybrid matcher |", "|---|---|---|"]
    for label, key in [("Precision@5", "p5"), ("NDCG@10", "ndcg10")]:
        lines.append(f"| {label} | {mean(s['baseline'][key]):.3f} | {mean(s['hybrid'][key]):.3f} |")
    for family in ("backend", "frontend", "data", "ml"):
        key = f"p5_{family}"
        lines.append(f"| Precision@5 ({family} jobs) | {mean(s['baseline'][key]):.3f} | {mean(s['hybrid'][key]):.3f} |")
    lines.append(f"| Hard negatives in top 5 (out of {total}) | {hard['baseline']} | {hard['hybrid']} |")
    return "\n".join(lines)


def main() -> None:
    verify_frozen()
    pairs = load_pairs()
    table = build_table(evaluate(pairs))
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(table + "\n", encoding="utf-8")
    print(f"Golden set verified ({len(pairs)} pairs)\n")
    print(table)


if __name__ == "__main__":
    main()

    