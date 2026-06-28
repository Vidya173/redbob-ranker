"""Gradio sandbox for the Redrob Ranker.

Run locally:  python app.py
Deploy:       push this folder to a HuggingFace Space (SDK = gradio).
"""

from __future__ import annotations

import io
import json
import time
from pathlib import Path

import gradio as gr
import pandas as pd

from behavioral import behavioral_score
from features import coarse_score, fit_score
from rank import coarse_filter, finalize, iter_candidates, score_shortlist
from reasoning import summarize

SAMPLE_PATH = Path(__file__).parent / "sample_candidates.json"
DEFAULT_TOP_K = 20
MAX_TOP_K = 100
MAX_UPLOADED_CANDIDATES = 5000   # Spaces RAM budget — refuse the full 100K pool


# ---------------------------------------------------------------------------
# Core run function
# ---------------------------------------------------------------------------
def _run(candidates_path: Path, top_k: int) -> tuple[pd.DataFrame, str, str]:
    """Return (top-K dataframe, log markdown, downloadable CSV path)."""
    t0 = time.perf_counter()
    all_candidates = list(iter_candidates(candidates_path))
    n = len(all_candidates)
    if n == 0:
        raise gr.Error("No candidates found in the input file.")
    if n > MAX_UPLOADED_CANDIDATES:
        raise gr.Error(
            f"Sandbox accepts at most {MAX_UPLOADED_CANDIDATES} candidates "
            f"(received {n}). Run the full pipeline locally — see README."
        )
    t_load = time.perf_counter() - t0

    # Stage 1 — coarse filter (against the full uploaded pool, capped above)
    shortlist_size = min(n, max(top_k * 10, 200))
    shortlist = coarse_filter(iter(all_candidates), shortlist_size)
    t_coarse = time.perf_counter() - t0 - t_load

    # Stages 2 + 3 — fit + behavioral
    score_shortlist(shortlist)
    t_score = time.perf_counter() - t0 - t_load - t_coarse

    # Stage 4 — finalize top-K
    rows = finalize(shortlist, top_k=top_k)
    df = pd.DataFrame(rows, columns=["rank", "candidate_id", "score", "reasoning"])
    t_total = time.perf_counter() - t0

    # Write CSV for download
    out_path = Path("/tmp/submission_preview.csv")
    df.to_csv(out_path, index=False)

    log = (
        f"**Loaded** {n} candidates in {t_load:.2f}s  \n"
        f"**Stage 1** coarse-filter -> {len(shortlist)} shortlisted ({t_coarse:.2f}s)  \n"
        f"**Stage 2+3** fit_score + behavioral ({t_score:.2f}s)  \n"
        f"**Stage 4** top {top_k} ranked  \n"
        f"**Total** {t_total:.2f}s"
    )
    return df, log, str(out_path)


# ---------------------------------------------------------------------------
# Gradio handlers
# ---------------------------------------------------------------------------
def rank_uploaded(uploaded_file, top_k: int):
    if uploaded_file is None:
        raise gr.Error("Upload a .json or .jsonl file, or use the bundled sample.")
    path = Path(uploaded_file.name)
    if path.suffix.lower() not in (".json", ".jsonl"):
        raise gr.Error(f"Unsupported extension {path.suffix}. Use .json or .jsonl.")
    return _run(path, int(top_k))


def rank_sample(top_k: int):
    if not SAMPLE_PATH.exists():
        raise gr.Error(f"Bundled sample missing at {SAMPLE_PATH}")
    return _run(SAMPLE_PATH, int(top_k))


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
INTRO = """
# Redrob Ranker — Sandbox

Rule-based ranker for the *Senior AI Engineer — Founding Team* JD from the
Redrob Hackathon. Run it on the bundled 50-candidate sample, or upload your
own `.jsonl` / `.json` slice (up to **5,000 candidates** in the sandbox; the
full 100K pool is meant to run locally via `rank.py`).

The pipeline is **CPU-only, no network, no LLM calls** — see the README.
"""

EXPLAIN = """
### What you're seeing
- **score** — `fit_score × behavioral_multiplier`. Higher is better. Non-increasing by rank.
- **reasoning** — auto-generated from the candidate's actual numbers (years of
  experience, trusted core skills, response rate, behavioral red flags).
"""

with gr.Blocks(title="Redrob Ranker — Sandbox") as demo:
    gr.Markdown(INTRO)

    with gr.Row():
        with gr.Column(scale=1):
            top_k = gr.Slider(
                minimum=5, maximum=MAX_TOP_K, step=5, value=DEFAULT_TOP_K,
                label="Top-K to rank",
            )
            with gr.Row():
                btn_sample = gr.Button("Run on bundled sample (50 candidates)",
                                        variant="primary")
            gr.Markdown("**— or —**")
            upload = gr.File(
                label="Upload candidates (.jsonl or .json array)",
                file_types=[".jsonl", ".json"],
            )
            btn_upload = gr.Button("Run on uploaded file")

            log_md = gr.Markdown(label="Run log")
            csv_dl = gr.File(label="Download submission CSV", visible=True)

        with gr.Column(scale=2):
            table = gr.Dataframe(
                headers=["rank", "candidate_id", "score", "reasoning"],
                label="Ranked candidates",
                wrap=True,
                interactive=False,
            )
            gr.Markdown(EXPLAIN)

    btn_sample.click(rank_sample, inputs=[top_k],
                     outputs=[table, log_md, csv_dl])
    btn_upload.click(rank_uploaded, inputs=[upload, top_k],
                     outputs=[table, log_md, csv_dl])


if __name__ == "__main__":
    demo.launch()
