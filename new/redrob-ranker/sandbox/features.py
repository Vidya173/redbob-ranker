"""Per-candidate fit-score components.

Each component returns a float in [0, 1]. fit_score() combines them with the
weights from the plan. The component dict is returned so reasoning.py can
explain *why* a candidate scored where they did.
"""

from __future__ import annotations

from typing import Any

import jd_spec as J

# Component weights — sum to 1.0
WEIGHTS = {
    "skill":     0.35,
    "title":     0.30,
    "experience": 0.15,
    "location":  0.10,
    "background": 0.10,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _lower(s: Any) -> str:
    return s.lower() if isinstance(s, str) else ""


def _any_in(haystack: str, needles: set[str]) -> bool:
    return any(n in haystack for n in needles)


def _count_groups_hit(haystack: str, groups: dict[str, set[str]]) -> int:
    """How many distinct skill groups appear in the text."""
    return sum(1 for terms in groups.values() if _any_in(haystack, terms))


def _candidate_text_blob(c: dict) -> str:
    """Lowercased concatenation of every text field we want to mine."""
    parts: list[str] = []
    profile = c.get("profile") or {}
    parts.extend([
        profile.get("headline", ""),
        profile.get("summary", ""),
        profile.get("current_title", ""),
        profile.get("current_industry", ""),
    ])
    for s in c.get("skills") or []:
        parts.append(s.get("name", ""))
    for h in c.get("career_history") or []:
        parts.extend([h.get("title", ""), h.get("description", ""),
                      h.get("industry", "")])
    for e in c.get("education") or []:
        parts.extend([e.get("degree", ""), e.get("field_of_study", "")])
    return " ".join(p for p in parts if isinstance(p, str)).lower()


# ---------------------------------------------------------------------------
# Skill component (trust-weighted)
# ---------------------------------------------------------------------------
def skill_component(c: dict) -> tuple[float, dict]:
    """Trust-weighted skill match against CORE_SKILLS (+ small NICE bump).

    A skill counts more if backed by endorsements, duration, OR a redrob
    assessment score >= 60. Otherwise it's a "claimed" skill — a keyword
    stuffer would have many of these.
    """
    skills = c.get("skills") or []
    signals = c.get("redrob_signals") or {}
    assess = signals.get("skill_assessment_scores") or {}

    trusted_groups: set[str] = set()
    claimed_groups: set[str] = set()
    nice_groups: set[str] = set()

    # 1. Check candidate's explicit skills list with trust check
    for s in skills:
        name = _lower(s.get("name"))
        if not name:
            continue
        endorsed = (s.get("endorsements") or 0) > 0
        long_use = (s.get("duration_months") or 0) >= 6
        assessed = any(
            a_score >= 60 for a_skill, a_score in assess.items()
            if isinstance(a_score, (int, float)) and a_skill.lower() == name
        )
        trusted = endorsed or long_use or assessed

        for group, terms in J.CORE_SKILLS.items():
            if any(t in name for t in terms):
                (trusted_groups if trusted else claimed_groups).add(group)
        for group, terms in J.NICE_SKILLS.items():
            if any(t in name for t in terms):
                nice_groups.add(group)

    # 2. Also reward skills demonstrated in summary/career descriptions
    #    (these are typically more credible than a skills-list keyword).
    summary_text = " ".join([
        _lower((c.get("profile") or {}).get("summary", "")),
        " ".join(_lower(h.get("description", "")) for h in (c.get("career_history") or [])),
    ])
    for group, terms in J.CORE_SKILLS.items():
        if _any_in(summary_text, terms):
            trusted_groups.add(group)
    for group, terms in J.NICE_SKILLS.items():
        if _any_in(summary_text, terms):
            nice_groups.add(group)

    n_core = len(J.CORE_SKILLS)
    core_trusted = len(trusted_groups) / n_core
    core_claimed_only = len(claimed_groups - trusted_groups) / n_core
    nice = min(1.0, len(nice_groups) / 4.0)

    # Trusted skills get full credit; claimed-only get a quarter.
    score = (0.85 * core_trusted) + (0.20 * core_claimed_only) + (0.15 * nice)
    score = max(0.0, min(1.0, score))

    return score, {
        "core_trusted": sorted(trusted_groups),
        "core_claimed": sorted(claimed_groups - trusted_groups),
        "nice": sorted(nice_groups),
    }


# ---------------------------------------------------------------------------
# Title + career relevance
# ---------------------------------------------------------------------------
def title_component(c: dict) -> tuple[float, dict]:
    """Allow-list rewards, deny-list crushes. Looks at current + recent titles."""
    profile = c.get("profile") or {}
    history = c.get("career_history") or []

    current_title = _lower(profile.get("current_title"))
    recent_titles = [_lower(h.get("title")) for h in history[:3]]
    all_titles = [current_title] + recent_titles
    all_titles = [t for t in all_titles if t]

    def has_allow(title: str) -> bool:
        return any(a in title for a in J.TITLE_ALLOW)

    def has_deny(title: str) -> bool:
        return any(d in title for d in J.TITLE_DENY)

    if has_deny(current_title):
        # Current title is on the explicit decoy list — JD's biggest red flag.
        return 0.05, {"verdict": "current title on deny-list",
                      "current_title": current_title}

    if has_allow(current_title):
        # Strong fit; small bump if recent titles also on allow-list.
        bonus = sum(0.05 for t in recent_titles if has_allow(t))
        return min(1.0, 0.85 + bonus), {"verdict": "current title on allow-list",
                                         "current_title": current_title}

    # Current title is neither allow nor deny. Look back at history.
    if any(has_allow(t) for t in recent_titles):
        return 0.55, {"verdict": "recent title on allow-list",
                      "current_title": current_title}

    if any(has_deny(t) for t in all_titles):
        return 0.15, {"verdict": "prior title on deny-list",
                      "current_title": current_title}

    return 0.30, {"verdict": "title neutral", "current_title": current_title}


# ---------------------------------------------------------------------------
# Experience years (triangular peak at JD band)
# ---------------------------------------------------------------------------
def experience_component(c: dict) -> tuple[float, dict]:
    yoe = (c.get("profile") or {}).get("years_of_experience")
    if not isinstance(yoe, (int, float)):
        return 0.0, {"yoe": None}
    yoe = float(yoe)
    lo, hi = J.EXPERIENCE_PEAK
    slo, shi = J.EXPERIENCE_SOFT

    if lo <= yoe <= hi:
        score = 1.0
    elif slo <= yoe < lo:
        score = (yoe - slo) / (lo - slo)
    elif hi < yoe <= shi:
        score = (shi - yoe) / (shi - hi)
    else:
        score = 0.0
    return max(0.0, min(1.0, score)), {"yoe": yoe}


# ---------------------------------------------------------------------------
# Location / relocation
# ---------------------------------------------------------------------------
def location_component(c: dict) -> tuple[float, dict]:
    profile = c.get("profile") or {}
    signals = c.get("redrob_signals") or {}
    loc = _lower(profile.get("location"))
    country = _lower(profile.get("country"))
    relocate = bool(signals.get("willing_to_relocate"))

    in_india = (J.PREFERRED_COUNTRY in country)

    if in_india and any(t in loc for t in J.LOCATION_TIER_1):
        return 1.00, {"location": loc, "verdict": "tier-1 (Pune/Noida)"}
    if in_india and any(t in loc for t in J.LOCATION_TIER_2):
        return 0.80, {"location": loc, "verdict": "tier-2 NCR/metro"}
    if in_india and any(t in loc for t in J.LOCATION_TIER_3):
        return 0.55, {"location": loc, "verdict": "tier-3 metro"}
    if in_india:
        return 0.40, {"location": loc, "verdict": "India, other"}
    if relocate:
        return 0.30, {"location": loc, "verdict": "outside India, will relocate"}
    return 0.05, {"location": loc, "verdict": "outside India"}


# ---------------------------------------------------------------------------
# Background — education + industry + career pattern
# ---------------------------------------------------------------------------
def background_component(c: dict) -> tuple[float, dict]:
    profile = c.get("profile") or {}
    history = c.get("career_history") or []
    education = c.get("education") or []
    score = 0.5  # neutral baseline

    # Industry: prefer product/AI-native over pure services.
    current_industry = _lower(profile.get("current_industry"))
    if any(h in current_industry for h in J.PRODUCT_INDUSTRY_HINTS):
        score += 0.15
    if "service" in current_industry or "consulting" in current_industry:
        score -= 0.10

    # Career-long services penalty (JD explicit deal-breaker for *entire* careers
    # in TCS/Infosys/Wipro/Accenture/Cognizant/Capgemini).
    if history:
        services_count = sum(
            1 for h in history
            if any(svc in _lower(h.get("company")) for svc in J.SERVICES_PENALTY_COMPANIES)
        )
        if services_count == len(history) and len(history) >= 2:
            score -= 0.30  # career-long consulting — JD says no
        elif services_count >= len(history) * 0.5:
            score -= 0.10

    # Job-hopper signal: average tenure across roles < 18 months.
    durations = [h.get("duration_months") for h in history
                 if isinstance(h.get("duration_months"), int)]
    if len(durations) >= 3:
        avg_tenure = sum(durations) / len(durations)
        if avg_tenure < 18:
            score -= 0.10

    # Education tier bump (small — JD doesn't lead with pedigree).
    if education:
        tiers = [e.get("tier") for e in education]
        if "tier_1" in tiers:
            score += 0.05
        elif "tier_2" in tiers:
            score += 0.02

    return max(0.0, min(1.0, score)), {"current_industry": current_industry}


# ---------------------------------------------------------------------------
# Top-level fit score
# ---------------------------------------------------------------------------
def fit_score(c: dict) -> tuple[float, dict]:
    """Combine components into a single fit score in [0, 1]."""
    s_skill, info_skill = skill_component(c)
    s_title, info_title = title_component(c)
    s_exp,   info_exp   = experience_component(c)
    s_loc,   info_loc   = location_component(c)
    s_bg,    info_bg    = background_component(c)

    score = (
        WEIGHTS["skill"]      * s_skill +
        WEIGHTS["title"]      * s_title +
        WEIGHTS["experience"] * s_exp   +
        WEIGHTS["location"]   * s_loc   +
        WEIGHTS["background"] * s_bg
    )
    return score, {
        "skill":      (s_skill, info_skill),
        "title":      (s_title, info_title),
        "experience": (s_exp,   info_exp),
        "location":   (s_loc,   info_loc),
        "background": (s_bg,    info_bg),
    }


# ---------------------------------------------------------------------------
# Coarse pre-filter score (cheap, used in Stage 1)
# ---------------------------------------------------------------------------
def coarse_score(c: dict) -> float:
    """Cheap keyword density over JD vocabulary, biased by title.

    Cheap enough to run on every one of 100K candidates.
    Returns a non-negative float; not normalized.
    """
    text = _candidate_text_blob(c)
    if not text:
        return 0.0

    # Count distinct CORE skill groups hit (cap each at 1 — avoid stuffing)
    core_hits = _count_groups_hit(text, J.CORE_SKILLS)
    nice_hits = _count_groups_hit(text, J.NICE_SKILLS)

    base = core_hits * 1.0 + nice_hits * 0.25

    profile = c.get("profile") or {}
    title = _lower(profile.get("current_title"))
    if any(a in title for a in J.TITLE_ALLOW):
        base += 1.5
    if any(d in title for d in J.TITLE_DENY):
        base *= 0.10   # deny-list current title — almost certainly a decoy

    # Years-of-experience quick check
    yoe = profile.get("years_of_experience")
    if isinstance(yoe, (int, float)) and J.EXPERIENCE_SOFT[0] <= yoe <= J.EXPERIENCE_SOFT[1]:
        base += 0.5

    # India bump
    country = _lower(profile.get("country"))
    if J.PREFERRED_COUNTRY in country:
        base += 0.5

    return base
