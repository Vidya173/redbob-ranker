"""Behavioral-signal modifier and honeypot detection.

The JD is explicit: "a perfect-on-paper candidate who hasn't logged in for 6 months
and has a 5% response rate is, for hiring purposes, not actually available."

This module returns:
    multiplier in [0.3, 1.15]
    flags: list of short reason tags used by reasoning.py
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

# Use a fixed "today" pinned to the JD context so the ranker is reproducible
# regardless of when it's run. The dataset's signup/last_active dates cluster
# around mid-2026, so anchor here.
REFERENCE_DATE = date(2026, 6, 1)


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _days_since(d: date | None) -> int | None:
    if d is None:
        return None
    return max(0, (REFERENCE_DATE - d).days)


def behavioral_score(signals: dict[str, Any]) -> tuple[float, list[str]]:
    """Return (multiplier, flag_tags) for a candidate's redrob_signals dict."""
    flags: list[str] = []

    # Start neutral; penalties multiply down, boosts multiply up.
    mult = 1.0

    # -------- Availability: open to work + recent activity --------
    open_to_work = bool(signals.get("open_to_work_flag", False))
    last_active = _parse_date(signals.get("last_active_date"))
    days_inactive = _days_since(last_active)

    if not open_to_work:
        mult *= 0.75
        flags.append("not OTW")
    if days_inactive is not None:
        if days_inactive > 180:
            mult *= 0.55
            flags.append(f"inactive {days_inactive}d")
        elif days_inactive > 90:
            mult *= 0.80
            flags.append(f"inactive {days_inactive}d")
        elif days_inactive <= 14:
            mult *= 1.03

    # -------- Responsiveness --------
    rr = signals.get("recruiter_response_rate")
    if isinstance(rr, (int, float)):
        if rr < 0.10:
            mult *= 0.55
            flags.append(f"rr {rr:.2f}")
        elif rr < 0.25:
            mult *= 0.75
            flags.append(f"rr {rr:.2f}")
        elif rr >= 0.60:
            mult *= 1.05

    rt = signals.get("avg_response_time_hours")
    if isinstance(rt, (int, float)):
        if rt > 168:                # > 1 week
            mult *= 0.90
        elif 0 < rt <= 6:
            mult *= 1.02

    # -------- Interview / offer behavior --------
    icr = signals.get("interview_completion_rate")
    if isinstance(icr, (int, float)):
        if icr < 0.40:
            mult *= 0.70
            flags.append(f"icr {icr:.2f}")
        elif icr >= 0.85:
            mult *= 1.03

    oar = signals.get("offer_acceptance_rate")
    if isinstance(oar, (int, float)) and oar >= 0:
        if oar < 0.20:
            mult *= 0.85
        elif oar >= 0.70:
            mult *= 1.02

    # -------- Profile quality and verification --------
    pcs = signals.get("profile_completeness_score", 0)
    if isinstance(pcs, (int, float)):
        if pcs < 50:
            mult *= 0.85
            flags.append(f"pc {int(pcs)}")
        elif pcs >= 85:
            mult *= 1.02

    verifications = sum(
        bool(signals.get(k, False))
        for k in ("verified_email", "verified_phone", "linkedin_connected")
    )
    if verifications == 3:
        mult *= 1.03
    elif verifications == 0:
        mult *= 0.90
        flags.append("unverified")

    # -------- Demand signals (recruiters acting on them) --------
    saved = signals.get("saved_by_recruiters_30d", 0) or 0
    if saved >= 5:
        mult *= 1.03

    # -------- Honeypot sanity guard --------
    # Synthetic-looking patterns that suggest a planted decoy. The JD explicitly
    # warns that such traps exist in the dataset.
    assess = signals.get("skill_assessment_scores") or {}
    if isinstance(assess, dict) and len(assess) >= 3:
        scores = [v for v in assess.values() if isinstance(v, (int, float))]
        if scores and all(s >= 99 for s in scores):
            # Every assessment maxed — almost certainly synthetic
            mult *= 0.60
            flags.append("assess all-100")
        elif scores and (sum(scores) / len(scores)) >= 95 and len(scores) >= 5:
            mult *= 0.80
            flags.append("assess too clean")

    # Perfectly responsive + instant reply is suspicious
    if (isinstance(rr, (int, float)) and rr >= 0.99 and
            isinstance(rt, (int, float)) and 0 <= rt < 0.5):
        mult *= 0.70
        flags.append("rr/rt suspicious")

    # Clamp final multiplier to advertised range
    mult = max(0.30, min(1.15, mult))
    return mult, flags
