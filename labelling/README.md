# Labelling

Each cleaned post gets one language label: `roman_hu`, `mostly_en`, `other`
or `unclear`. The definitions are in [prompts/label_v1.txt](prompts/label_v1.txt).

| Step | Command | Output (git-ignored) |
|---|---|---|
| LLM labels, in batches of 25 | `python -m labelling.batches status` / `show N` / `add N ...` | `data/labels/llm_labels.jsonl` |
| Blind human review of 250 posts | `python -m streamlit run labelling/review/app.py` | `data/labels/human_labels.jsonl` |

The review app draws a fixed random sample (seed 42) and does not show the LLM
label until all 250 posts are labelled. Then it reports agreement and Cohen's kappa.

Label files contain post uris (author DIDs), so they stay out of git. Only
aggregate counts are committed (see [../analysis/README.md](../analysis/README.md)).
