"""Pilot summary: language tags and moderation labels by language label (counts only).

Joins posts_clean.jsonl with the language labels and reports, for each label,
how posts are tagged (`langs`) and which Bluesky moderation labels they carry.
If human_labels.jsonl exists (blind review sample), it also reports agreement
with the LLM labels.

    python -m analysis.summary                    # print to terminal
    python -m analysis.summary --output data/summary/pilot_summary.md

The output holds aggregate counts only: no text, uris, DIDs or handles, so it
is safe to commit.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path

POSTS = Path("data/raw/posts_clean.jsonl")
LLM = Path("data/labels/llm_labels.jsonl")
HUMAN = Path("data/labels/human_labels.jsonl")
PREVALENCE = Path("data/prevalence/prevalence_7d.json")

BSKY_MOD = "did:plc:ar7c4by46qjdydhdevvrndac"
LABELS = ["roman_hu", "mostly_en", "unclear", "other"]
TAG_GROUPS = ["en", "none", "hi/ur", "other"]


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def tag_group(langs: list[str] | None) -> str:
    """en = only English tags; hi/ur = any Hindi or Urdu tag; none = no tag."""
    base = [x.split("-")[0].lower() for x in (langs or [])]
    if not base:
        return "none"
    if any(b in ("hi", "ur") for b in base):
        return "hi/ur"
    if all(b == "en" for b in base):
        return "en"
    return "other"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def kappa(pairs: list[tuple[str, str]]) -> float:
    n = len(pairs)
    if n == 0:
        return float("nan")
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def pct(k: int, n: int) -> str:
    return f"{100 * k / n:.1f}%" if n else "-"


def build(posts: list[dict], llm: list[dict], human: list[dict]) -> str:
    by_uri = {p["uri"]: p for p in posts}
    label = {r["uri"]: r["label"] for r in llm if r["uri"] in by_uri}
    out: list[str] = ["# Pilot summary (counts only)", ""]

    out += ["## 1. Language labels", "",
            f"Posts in posts_clean.jsonl: {len(posts):,}; with an LLM label: {len(label):,}", "",
            "| label | posts | % |", "|---|---:|---:|"]
    counts = Counter(label.values())
    for lb in LABELS:
        out.append(f"| {lb} | {counts[lb]:,} | {pct(counts[lb], len(label))} |")

    out += ["", "## 2. `langs` tags by label", "",
            "| label | " + " | ".join(TAG_GROUPS) + " | en or none |",
            "|---|" + "---:|" * (len(TAG_GROUPS) + 1)]
    for lb in LABELS:
        rows = [by_uri[u] for u, v in label.items() if v == lb]
        c = Counter(tag_group(r.get("langs")) for r in rows)
        cells = [f"{c[g]:,} ({pct(c[g], len(rows))})" for g in TAG_GROUPS]
        k = c["en"] + c["none"]
        lo, hi = wilson(k, len(rows))
        cells.append(f"{k:,} ({pct(k, len(rows))}; 95% CI {100*lo:.1f}–{100*hi:.1f}%)")
        out.append(f"| {lb} | " + " | ".join(cells) + " |")

    out += ["", "## 3. Bluesky moderation labels on roman_hu posts", ""]
    ru = [by_uri[u] for u, v in label.items() if v == "roman_hu"]
    vals: Counter = Counter()
    n_mod = 0
    for r in ru:
        mod = [x.get("val") for x in r.get("labels") or [] if x.get("src") == BSKY_MOD]
        n_mod += bool(mod)
        vals.update(set(mod))
    out.append(f"roman_hu posts with at least one Bluesky moderation post label: "
               f"{n_mod:,} of {len(ru):,} ({pct(n_mod, len(ru))})")
    for v, k in vals.most_common():
        out.append(f"- {v}: {k:,}")
    out += ["", "Taken-down posts never appear in search results, so removals are not counted here."]

    out += ["", "## 4. Human review (blind sample)", ""]
    pairs = [(h["label"], label[h["uri"]]) for h in human if h.get("uri") in label and h.get("label")]
    if pairs:
        agree = sum(a == b for a, b in pairs)
        out.append(f"Reviewed: {len(pairs):,}; agreement {pct(agree, len(pairs))}; "
                   f"Cohen's kappa {kappa(pairs):.3f}")
    else:
        out.append("No human labels yet (run `python -m streamlit run labelling/review/app.py`).")

    if PREVALENCE.exists():
        prev = json.loads(PREVALENCE.read_text(encoding="utf-8"))
        scanned = prev.get("totals", {}).get("scanned")
        matched = prev.get("totals", {}).get("matched")
        if scanned and matched:
            out += ["", "## 5. Prevalence (from prevalence_7d.json)", "",
                    f"Matched {matched:,} of {scanned:,} scanned "
                    f"({100000 * matched / scanned:.2f} per 100,000). "
                    "Full breakdown: data/prevalence/summary_7d.md."]
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--output", type=Path, help="write markdown here instead of printing")
    args = ap.parse_args()
    text = build(read_jsonl(POSTS), read_jsonl(LLM), read_jsonl(HUMAN))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(text)


if __name__ == "__main__":
    main()
