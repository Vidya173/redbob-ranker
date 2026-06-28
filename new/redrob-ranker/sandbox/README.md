---
title: Redrob Ranker Sandbox
sdk: gradio
sdk_version: 4.44.0
app_file: app.py
pinned: false
license: mit
---

# Redrob Ranker — Sandbox

Hosted demo of the rule-based ranker for the Redrob Hackathon's
*Senior AI Engineer — Founding Team* JD.

The Space lets reviewers run the ranker on:
- the bundled 50-candidate sample (`sample_candidates.json`), or
- an uploaded `.jsonl` / `.json` slice of up to **5,000 candidates**.

The full 100K pool is meant to run locally via `rank.py` (it streams the
JSONL and finishes in ~20 s on a laptop CPU).

## Pipeline (CPU-only, no network, no LLM)

```
candidates (stream)
   │
   ▼  Stage 1 — coarse_filter()      cheap keyword + title check
shortlist (~5K)
   │
   ▼  Stage 2 — fit_score()          5 weighted components
scored shortlist
   │
   ▼  Stage 3 — behavioral_score()   multiplicative honeypot defense
final scores
   │
   ▼  Stage 4 — finalize()           top-K + monotonic + reasoning
ranked table  +  downloadable CSV
```

## Files in this Space

```
app.py                Gradio interface
rank.py               CLI entrypoint (mirrors the local ranker)
jd_spec.py            JD-derived constants
features.py           coarse_score + 5 fit components
behavioral.py         behavioral multiplier + honeypot detection
reasoning.py          per-row reasoning string
sample_candidates.json bundled 50-candidate sample
requirements.txt      pinned deps (gradio, pandas, numpy, sklearn, PyYAML)
```

## Deploying to a HuggingFace Space

```bash
# 1. Create a Space at huggingface.co/new-space (SDK = Gradio, hardware = CPU basic)
# 2. Clone it locally
git clone https://huggingface.co/spaces/<your-username>/redrob-ranker
cd redrob-ranker

# 3. Copy this folder's contents into it
cp -R /path/to/ranker/sandbox/. .

# 4. Push
git add . && git commit -m "Initial sandbox" && git push
```

The Space will build automatically from `requirements.txt` and serve `app.py`.

## Running locally

```bash
pip install -r requirements.txt
python app.py
# open http://127.0.0.1:7860
```
