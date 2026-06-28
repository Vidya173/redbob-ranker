"""Build the 1-2 sentence reasoning string per ranked candidate.

The reasoning column is judged at Stage 4 (manual review) and defended at
Stage 5 (interview). It must be:
- short (1-2 sentences)
- specific (cite actual numbers from the candidate)
- explain why this candidate is at this rank, in plain English
"""

from __future__ import annotations

from typing import Any

_GROUP_LABELS = {
    "embeddings_retrieval": "embeddings/retrieval",
    "vector_db": "vector DB",
    "python": "Python",
    "ranking_search": "ranking/search",
    "evaluation": "eval frameworks",
    "llm_finetune": "LLM fine-tuning",
    "ltr_models": "LTR",
    "hrtech": "HR-tech",
    "distributed": "distributed/scaling",
    "oss": "OSS",
    "llm_general": "LLM",
}


def _label(group_keys: list[str], limit: int = 3) -> str:
    if not group_keys:
        return ""
    pretty = [_GROUP_LABELS.get(g, g) for g in group_keys[:limit]]
    extra = len(group_keys) - limit
    if extra > 0:
        pretty.append(f"+{extra} more")
    return ", ".join(pretty)


def summarize(c: dict, components: dict, behavioral_flags: list[str]) -> str:
    """Compose a 1-2 sentence reasoning line for the CSV.

    `components` is the dict returned by features.fit_score.
    """
    profile = c.get("profile") or {}
    signals = c.get("redrob_signals") or {}

    title = profile.get("current_title") or "Candidate"
    yoe = profile.get("years_of_experience")
    yoe_s = f"{yoe:.1f} yrs" if isinstance(yoe, (int, float)) else "exp n/a"

    skill_info = components["skill"][1]
    n_trusted = len(skill_info.get("core_trusted") or [])
    n_total_core = 5  # from jd_spec.CORE_SKILLS
    skill_blurb = f"{n_trusted}/{n_total_core} core skills trusted"
    trusted_label = _label(skill_info.get("core_trusted") or [])

    loc_info = components["location"][1]
    loc_blurb = loc_info.get("verdict", "")
    location_str = loc_info.get("location") or ""

    rr = signals.get("recruiter_response_rate")
    rr_s = f"response rate {rr:.2f}" if isinstance(rr, (int, float)) else ""

    title_verdict = components["title"][1].get("verdict", "")

    # First sentence: who they are.
    parts = [f"{title.strip()}, {yoe_s}"]
    if location_str:
        parts.append(location_str)
    sent1 = "; ".join(parts) + "."

    # Second sentence: why this rank — skills + behavior.
    why_bits = [skill_blurb]
    if trusted_label:
        why_bits.append(f"({trusted_label})")
    if rr_s:
        why_bits.append(rr_s)
    if "deny-list" in title_verdict or "neutral" in title_verdict:
        why_bits.append(title_verdict)
    if behavioral_flags:
        why_bits.append("flags: " + ", ".join(behavioral_flags[:3]))

    sent2 = " ".join(why_bits) + "."

    # Trim to a reasonable length for CSV safety.
    out = f"{sent1} {sent2}"
    if len(out) > 280:
        out = out[:277] + "..."
    return out
