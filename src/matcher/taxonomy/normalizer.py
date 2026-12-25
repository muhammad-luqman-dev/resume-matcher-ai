"""Skill normalizer: turns messy resume text into canonical skills."""
import json
import re
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

TAXONOMY_PATH = Path(__file__).resolve().parents[3] / "data" / "taxonomy.json"

# A skill must not touch letters, digits or + # _ . on either side.
# A full stop is allowed at the end of a sentence ("I know Python.")
LEFT_GUARD = r"(?<![A-Za-z0-9_+#.])"
RIGHT_GUARD = r"(?![A-Za-z0-9_+#])(?!\.[A-Za-z0-9])"


class ExtractionResult(BaseModel):
    canonical_skills: list[str]
    matched_aliases: list[str]


def load_taxonomy(path: Path = TAXONOMY_PATH) -> dict[str, list[str]]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def _build_matcher() -> tuple[re.Pattern[str], dict[str, str]]:
    alias_to_skill: dict[str, str] = {}
    for skill, aliases in load_taxonomy().items():
        for alias in aliases:
            alias_to_skill[alias.lower()] = skill
    # Longest aliases first, so "vue 3" is tried before "vue"
    ordered = sorted(alias_to_skill, key=len, reverse=True)
    body = "|".join(re.escape(alias) for alias in ordered)
    pattern = re.compile(f"{LEFT_GUARD}(?:{body}){RIGHT_GUARD}", re.IGNORECASE)
    return pattern, alias_to_skill


def extract_skills(text: str) -> dict[str, list[str]]:
    """Return unique sorted canonical skills and the aliases that matched."""
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return ExtractionResult(canonical_skills=[], matched_aliases=[]).model_dump()

    pattern, alias_to_skill = _build_matcher()
    found = {match.group(0).lower() for match in pattern.finditer(cleaned)}
    result = ExtractionResult(
        canonical_skills=sorted({alias_to_skill[alias] for alias in found}),
        matched_aliases=sorted(found),
    )
    return result.model_dump()