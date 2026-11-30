# Analysis

`python -m analysis.summary --output data/summary/pilot_summary.md`

This joins the cleaned posts with the language labels and writes counts only:
- the label distribution
- `langs` tags per label (en / none / hi-ur / other, with a Wilson 95% CI for "en or none")
- Bluesky moderation labels on `roman_hu` posts
- agreement with the blind human review, once `human_labels.jsonl` exists

The output contains no text, uris, DIDs or handles, so it is committed.
Current figures: [data/summary/pilot_summary.md](../data/summary/pilot_summary.md).

## Translation-gap probe

Do classifiers miss abuse written in Roman Urdu? `analysis.translation_gap`
takes 100 abusive and 100 normal posts from the Roman Urdu dataset of Rizwan et
al. (EMNLP 2020, MIT licence), translates each into English and Urdu script,
and scores all three versions with OpenAI moderation and Detoxify.

```bash
python -m analysis.translation_gap translate          # OpenAI chat (needs credits), or:
python -m analysis.translation_gap import --translator "name"   # from manual_*.tsv
python -m analysis.translation_gap score
python -m analysis.translation_gap summary --output data/summary/translation_gap.md
```

Needs `OPENAI_API_KEY` in `.env` and `task_1_test.tsv` from
https://github.com/haroonshakeel/roman_urdu_hate_speech in `data/external/ruhsold/`.
Texts and translations stay in `data/external/` (git-ignored); only counts are
committed. Results: [data/summary/translation_gap.md](../data/summary/translation_gap.md).
The current translations were made by Claude Code and are not yet checked by hand.
