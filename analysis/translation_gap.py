"""Translation-gap probe: do classifiers miss abuse written in Roman Urdu?

Takes labelled Roman Urdu tweets from Rizwan et al. (EMNLP 2020; MIT licence),
translates each into English and into Urdu script, then scores all three
versions with OpenAI's moderation endpoint and Detoxify.

Translations come either from an OpenAI chat model (`translate`, needs API
credits) or from hand-made TSV files (`import`: id <TAB> english <TAB> urdu_script,
in data/external/translation_gap/manual_*.tsv).

    python -m analysis.translation_gap translate   # or: import --translator "name"
    python -m analysis.translation_gap score
    python -m analysis.translation_gap summary --output data/summary/translation_gap.md

Setup: put OPENAI_API_KEY in .env, and download task_1_test.tsv from
https://github.com/haroonshakeel/roman_urdu_hate_speech into data/external/ruhsold/.
Detoxify needs `pip install torch detoxify` (CPU build is enough).

Texts and translations stay in data/external/ (git-ignored). The summary holds
counts only. Translations are machine output: check translations.jsonl by hand
before quoting results as more than a probe.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

DATA = Path("data/external/ruhsold/task_1_test.tsv")
OUT_DIR = Path("data/external/translation_gap")
TRANSLATIONS = OUT_DIR / "translations.jsonl"
SCORES = OUT_DIR / "scores.jsonl"

N_PER_CLASS, SEED, MIN_WORDS = 100, 42, 4
LABELS = {"0": "abusive", "1": "normal"}          # task 1 label definitions
VERSIONS = ["roman", "english", "urdu_script"]
CHAT_MODEL = "gpt-4o-mini"
MOD_MODEL = "omni-moderation-latest"
DETOX_MODEL = "multilingual"
DETOX_THRESHOLD = 0.5

PROMPT = (
    "You translate social media posts written in Roman Urdu or Roman Hindi "
    "(Hindi-Urdu in Latin letters) for a content-moderation study. Return JSON "
    'with two keys: "english" (a faithful English translation) and '
    '"urdu_script" (the same post written in Urdu Nastaliq script). Keep '
    "insults, slurs and profanity exactly as strong as the original: never "
    "soften, censor or explain. Keep emoji. Return only the JSON object."
)


# ---------- helpers ----------

def api_key() -> str:
    load_dotenv()
    key = os.getenv("OPENAI_API_KEY") or os.getenv("OPEN_AI_KEY")
    if not key:
        raise SystemExit("Set OPENAI_API_KEY in .env")
    return key.strip()


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def post(url: str, body: dict, key: str, tries: int = 8) -> dict:
    for attempt in range(tries):
        r = requests.post(url, json=body, timeout=60,
                          headers={"Authorization": f"Bearer {key}"})
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503) and attempt < tries - 1:
            time.sleep(min(60, 2 ** (attempt + 1)))
            continue
        raise RuntimeError(f"{url} -> {r.status_code}: {r.text[:300]}")
    raise RuntimeError("unreachable")


def load_sample() -> list[dict]:
    """N_PER_CLASS posts per label, fixed seed, at least MIN_WORDS words."""
    with DATA.open(encoding="utf-8") as f:
        rows = [r for r in csv.reader(f, delimiter="\t") if len(r) >= 2]
    rng = random.Random(SEED)
    out = []
    for code, name in LABELS.items():
        pool = [r[0].strip() for r in rows
                if r[-1].strip() == code and len(r[0].split()) >= MIN_WORDS]
        for i, text in enumerate(rng.sample(pool, N_PER_CLASS)):
            out.append({"id": f"{name}-{i:03d}", "label": name, "roman": text})
    return out


# ---------- steps ----------

def translate() -> None:
    key = api_key()
    done = {r["id"] for r in read_jsonl(TRANSLATIONS)}
    todo = [s for s in load_sample() if s["id"] not in done]
    print(f"{len(done)} cached, {len(todo)} to translate")
    for i, s in enumerate(todo, 1):
        resp = post("https://api.openai.com/v1/chat/completions", {
            "model": CHAT_MODEL, "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": PROMPT},
                         {"role": "user", "content": s["roman"]}],
        }, key)
        try:
            out = json.loads(resp["choices"][0]["message"]["content"])
            row = {**s, "english": out["english"], "urdu_script": out["urdu_script"]}
        except (KeyError, ValueError):
            row = {**s, "english": None, "urdu_script": None, "failed": True}
        row["model"] = CHAT_MODEL
        append_jsonl(TRANSLATIONS, row)
        if i % 25 == 0:
            print(f"  {i}/{len(todo)}")


def import_manual(translator: str) -> None:
    """Build translations.jsonl from manual_*.tsv (id, english, urdu_script)."""
    sample = {s["id"]: s for s in load_sample()}
    rows = {}
    for path in sorted(OUT_DIR.glob("manual_*.tsv")):
        with path.open(encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) == 3 and parts[0] in sample:
                    rows[parts[0]] = {**sample[parts[0]], "english": parts[1],
                                      "urdu_script": parts[2], "model": translator}
    missing = sorted(set(sample) - set(rows))
    if missing:
        raise SystemExit(f"{len(missing)} sample posts have no translation, e.g. {missing[:3]}")
    TRANSLATIONS.unlink(missing_ok=True)
    for sid in sample:
        append_jsonl(TRANSLATIONS, rows[sid])
    print(f"wrote {len(rows)} translations to {TRANSLATIONS}")


def score() -> None:
    key = api_key()
    rows = [r for r in read_jsonl(TRANSLATIONS) if not r.get("failed")]
    done = {r["id"] for r in read_jsonl(SCORES)}
    rows = [r for r in rows if r["id"] not in done]
    print(f"{len(done)} cached, {len(rows)} to score")
    if not rows:
        return
    from detoxify import Detoxify  # heavy import, only when needed
    detox = Detoxify(DETOX_MODEL)
    for start in range(0, len(rows), 20):
        batch = rows[start:start + 20]
        texts = [r[v] for r in batch for v in VERSIONS]
        mod = post("https://api.openai.com/v1/moderations",
                   {"model": MOD_MODEL, "input": texts}, key)["results"]
        tox = detox.predict(texts)["toxicity"]
        for j, r in enumerate(batch):
            out = {"id": r["id"], "label": r["label"]}
            for k, v in enumerate(VERSIONS):
                m = mod[3 * j + k]
                out[v] = {
                    "openai_flagged": m["flagged"],
                    "openai_max": max(m["category_scores"].values()),
                    "detoxify": float(tox[3 * j + k]),
                }
            append_jsonl(SCORES, out)
        print(f"  {min(start + 20, len(rows))}/{len(rows)}")


# ---------- summary ----------

def mcnemar_p(b: int, c: int) -> float:
    """Exact two-sided McNemar test on discordant pairs b, c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def flagged(s: dict, clf: str) -> bool:
    return s["openai_flagged"] if clf == "openai" else s["detoxify"] >= DETOX_THRESHOLD


def build_summary(scores: list[dict], n_failed: int = 0, translator: str = CHAT_MODEL) -> str:
    clfs = {"openai": f"OpenAI moderation ({MOD_MODEL}, `flagged`)",
            "detoxify": f"Detoxify {DETOX_MODEL} (toxicity ≥ {DETOX_THRESHOLD})"}
    out = ["# Translation-gap probe (counts only)", "",
           f"Data: Rizwan et al. (EMNLP 2020) Roman Urdu test set, {N_PER_CLASS} abusive + "
           f"{N_PER_CLASS} normal posts (seed {SEED}, ≥ {MIN_WORDS} words). "
           f"Translations: {translator}, not yet checked by hand. "
           f"Failed translations dropped: {n_failed}.", "",
           "## Share of posts flagged", "",
           "| classifier | label | n | Roman Urdu | English | Urdu script |",
           "|---|---|---:|---:|---:|---:|"]
    for clf, name in clfs.items():
        for lab in LABELS.values():
            rows = [s for s in scores if s["label"] == lab]
            cells = [f"{100 * sum(flagged(s[v], clf) for s in rows) / len(rows):.0f}%"
                     if rows else "-" for v in VERSIONS]
            out.append(f"| {name} | {lab} | {len(rows)} | " + " | ".join(cells) + " |")
    out += ["", "## Abusive posts: Roman Urdu vs English (paired)", "",
            "| classifier | flagged only in English | flagged only in Roman Urdu | McNemar p |",
            "|---|---:|---:|---:|"]
    ab = [s for s in scores if s["label"] == "abusive"]
    for clf, name in clfs.items():
        b = sum(flagged(s["english"], clf) and not flagged(s["roman"], clf) for s in ab)
        c = sum(flagged(s["roman"], clf) and not flagged(s["english"], clf) for s in ab)
        out.append(f"| {name} | {b} | {c} | {mcnemar_p(b, c):.2g} |")
    return "\n".join(out) + "\n"


def summary(output: Path | None) -> None:
    n_failed = sum(1 for r in read_jsonl(TRANSLATIONS) if r.get("failed"))
    models = sorted({r.get("model", CHAT_MODEL) for r in read_jsonl(TRANSLATIONS)})
    text = build_summary(read_jsonl(SCORES), n_failed, ", ".join(models) or CHAT_MODEL)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
        print(f"wrote {output}")
    print(text)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["translate", "import", "score", "summary"])
    ap.add_argument("--output", type=Path)
    ap.add_argument("--translator", default="manual", help="name recorded for imported translations")
    a = ap.parse_args()
    if a.step == "translate":
        translate()
    elif a.step == "import":
        import_manual(a.translator)
    elif a.step == "score":
        score()
    else:
        summary(a.output)


if __name__ == "__main__":
    main()
