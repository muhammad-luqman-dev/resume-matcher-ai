# Resume Matcher AI

Week 1 project setup for the Smart Resume-to-Job Matching Assistant.
It generates a reproducible synthetic dataset: the same seed always gives
exactly the same data, on any laptop, with no paid API keys.

## Setup (3 steps)

1. Create and activate a virtual environment
   - Windows (PowerShell): `python -m venv .venv` then `.venv\Scripts\Activate.ps1`
   - macOS/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
2. Install the pinned dependencies: `pip install -r requirements.txt`
3. Generate the data: `python src/matcher/data_gen.py`

## Run the tests

```
pytest
```

Expected result: `4 passed`.

## Sample output

```
candidates 300
jobs 60
outcomes 1200
```

The files are saved as JSONL in `data/synthetic/`:
`candidates.jsonl`, `jobs.jsonl` and `outcomes.jsonl`.

## About the data

- Fixed seed (`seed=42`): two runs produce identical files.
- Fixed start date instead of the current time, so timestamps never change.
- Messy on purpose: mixed casing ("Python", "python "), aliases
  ("Node.js", "NodeJS"), and fresh graduates with very few skills.
- 300 candidates, 60 jobs and 1,200 application outcomes over 6 months.

## Project layout

```
src/matcher/   data_gen.py plus folders for later weeks
tests/         reproducibility tests
data/synthetic generated JSONL files
```

## Safety

`.env.example` has placeholders only. Never commit real keys or a `.env` file.
