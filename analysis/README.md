# Analysis

`python -m analysis.summary --output data/summary/pilot_summary.md`

This joins the cleaned posts with the language labels and writes counts only:
- the label distribution
- `langs` tags per label (en / none / hi-ur / other, with a Wilson 95% CI for "en or none")
- Bluesky moderation labels on `roman_hu` posts
- agreement with the blind human review, once `human_labels.jsonl` exists

The output contains no text, uris, DIDs or handles, so it is committed.
Current figures: [data/summary/pilot_summary.md](../data/summary/pilot_summary.md).
