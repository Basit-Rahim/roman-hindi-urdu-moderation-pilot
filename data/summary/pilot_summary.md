# Pilot summary (counts only)

## 1. Language labels

Posts in posts_clean.jsonl: 2,890; with an LLM label: 2,890

| label | posts | % |
|---|---:|---:|
| roman_hu | 2,041 | 70.6% |
| mostly_en | 481 | 16.6% |
| unclear | 257 | 8.9% |
| other | 111 | 3.8% |

## 2. `langs` tags by label

| label | en | none | hi/ur | other | en or none |
|---|---:|---:|---:|---:|---:|
| roman_hu | 1,680 (82.3%) | 238 (11.7%) | 94 (4.6%) | 29 (1.4%) | 1,918 (94.0%; 95% CI 92.9–94.9%) |
| mostly_en | 246 (51.1%) | 221 (45.9%) | 10 (2.1%) | 4 (0.8%) | 467 (97.1%; 95% CI 95.2–98.3%) |
| unclear | 178 (69.3%) | 62 (24.1%) | 7 (2.7%) | 10 (3.9%) | 240 (93.4%; 95% CI 89.7–95.8%) |
| other | 13 (11.7%) | 78 (70.3%) | 0 (0.0%) | 20 (18.0%) | 91 (82.0%; 95% CI 73.8–88.0%) |

## 3. Bluesky moderation labels on roman_hu posts

roman_hu posts with at least one Bluesky moderation post label: 18 of 2,041 (0.9%)
- porn: 12
- sexual: 7
- nudity: 1

Taken-down posts never appear in search results, so removals are not counted here.

## 4. Human review (blind sample)

No human labels yet (run `python -m streamlit run labelling/review/app.py`).

## 5. Prevalence (from prevalence_7d.json)

Matched 254 of 23,214,223 scanned (1.09 per 100,000). Full breakdown: data/prevalence/summary_7d.md.
