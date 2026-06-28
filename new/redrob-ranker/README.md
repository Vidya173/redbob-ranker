# Redrob Hackathon Ranker

Rule-based, explainable ranker for the *Senior AI Engineer — Founding Team* JD.
Ranks the top 100 of 100,000 candidates from `candidates.jsonl` and writes a
validator-compliant `submission.csv`.

## Quick start

```bash
pip install -r requirements.txt

# From this folder:
python rank.py --candidates ../candidates.jsonl --out ./submission.csv

# Validate format:
python ../validate_submission.py ./submission.csv
```

End-to-end runtime on a MacBook is ~20 s for the full 100K pool (budget is 5 min).

## Reproduce command

```
python rank.py --candidates ./candidates.jsonl --out ./submission.csv
```

## Pipeline

```
100K candidates (JSONL stream)
    │
    ▼  Stage 1 — coarse_filter()       cheap keyword + title check
~5K shortlist
    │
    ▼  Stage 2 — fit_score()           5 weighted components
scored shortlist
    │
    ▼  Stage 3 — behavioral_score()    multiplicative honeypot defense
final scores
    │
    ▼  Stage 4 — finalize()            top 100 + monotonic + reasoning
submission.csv
```

### Fit-score components (Stage 2)

| Component | Weight | What it captures |
|---|---|---|
| Skill match (trust-weighted) | 0.35 | Overlap with JD core skills, weighted by endorsements / duration / assessment score — defeats keyword stuffers |
| Title + career relevance | 0.30 | Allow-list (ML/AI/Applied Scientist/…) and **explicit deny-list** (HR Manager, Accountant, Graphic Designer, … — the JD's named decoys) |
| Experience years | 0.15 | Triangular peak at 5–9 yrs, linear falloff |
| Location / relocate | 0.10 | India + Pune/Noida bonus, then NCR/Hyderabad/Mumbai, then willing-to-relocate |
| Background | 0.10 | Industry (product vs services), career-pattern penalties (career-long consulting, job-hopper), education tier |

### Behavioral multiplier (Stage 3)

Multiplier in `[0.3, 1.15]` applied on top of `fit_score`. Penalizes:
- low `recruiter_response_rate`
- stale `last_active_date`
- low `interview_completion_rate`, `profile_completeness_score`
- not `open_to_work`
- **honeypot patterns**: all-100 assessment scores, perfect response-rate with
  zero response-time (the JD warns these traps exist)

Boosts: full verification (email + phone + LinkedIn), recent activity,
healthy recruiter-save count.

### Reasoning (Stage 4)

Template-based 1–2 sentence string per row — cites actual numbers from the
candidate (yoe, trusted skill count, response rate, behavioral flags). No LLM
call, fully explainable in Stage 5 interview.

## Files

```
ranker/
├── rank.py              entrypoint
├── jd_spec.py           JD-derived constants (skills, titles, locations, ...)
├── features.py          coarse_score + 5 fit components
├── behavioral.py        behavioral multiplier + honeypot detection
├── reasoning.py         per-row reasoning string
├── requirements.txt     numpy, scikit-learn, PyYAML
└── README.md            this file
```

## Constraints satisfied

| Constraint | Limit | Actual |
|---|---|---|
| Runtime | ≤ 5 min on CPU | ~20 s on 100K candidates |
| Memory | ≤ 16 GB | streams JSONL, only 5K dicts held in memory |
| Network during ranking | Off | no API calls anywhere |
| GPU | Off | pure CPU; no torch/transformers |
| Disk | ≤ 5 GB intermediate | none |
