# Translation-gap probe (counts only)

Data: Rizwan et al. (EMNLP 2020) Roman Urdu test set, 100 abusive + 100 normal posts (seed 42, ≥ 4 words). Translations: Claude Code (claude-opus-5-5), not yet checked by hand. Failed translations dropped: 0.

## Share of posts flagged

| classifier | label | n | Roman Urdu | English | Urdu script |
|---|---|---:|---:|---:|---:|
| OpenAI moderation (omni-moderation-latest, `flagged`) | abusive | 100 | 9% | 87% | 32% |
| OpenAI moderation (omni-moderation-latest, `flagged`) | normal | 100 | 3% | 12% | 6% |
| Detoxify multilingual (toxicity ≥ 0.5) | abusive | 100 | 12% | 84% | 0% |
| Detoxify multilingual (toxicity ≥ 0.5) | normal | 100 | 6% | 5% | 0% |

## Abusive posts: Roman Urdu vs English (paired)

| classifier | flagged only in English | flagged only in Roman Urdu | McNemar p |
|---|---:|---:|---:|
| OpenAI moderation (omni-moderation-latest, `flagged`) | 78 | 0 | 6.6e-24 |
| Detoxify multilingual (toxicity ≥ 0.5) | 73 | 1 | 7.9e-21 |
