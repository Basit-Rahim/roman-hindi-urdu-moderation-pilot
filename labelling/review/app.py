"""Blind human review: label a random sample of posts, then compare with Claude's labels.

    python -m streamlit run labelling/review/app.py

The sample is 250 uris drawn from llm_labels.jsonl (file order) with
random.Random(42), saved once to review_sample_250.jsonl. Your labels are saved
after every click to human_labels.jsonl (one row per uri), so closing the page
and reopening it continues where you stopped. Claude's labels are only read on
the results page, which opens once all 250 posts are labelled.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import random
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
POSTS = ROOT / "data/raw/posts_clean.jsonl"
LLM = ROOT / "data/labels/llm_labels.jsonl"
SAMPLE = ROOT / "data/labels/review_sample_250.jsonl"
HUMAN = ROOT / "data/labels/human_labels.jsonl"
DEFS = ROOT / "labelling/prompts/label_v1.txt"

N, SEED = 250, 42
LABELS = ["roman_hu", "mostly_en", "unclear", "other"]  # keys 1-4
LABELLER = "basit"


# ---------- files ----------

def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, path)  # never leaves a half-written file


@st.cache_data
def load_sample() -> list[str]:
    if not SAMPLE.exists():
        uris = [r["uri"] for r in read_jsonl(LLM)]  # uris only: no labels here
        chosen = random.Random(SEED).sample(uris, N)
        write_jsonl(SAMPLE, [{"uri": u} for u in chosen])
    return [r["uri"] for r in read_jsonl(SAMPLE)]


@st.cache_data
def load_texts(uris: tuple[str, ...]) -> dict[str, str]:
    wanted = set(uris)
    return {r["uri"]: r["text"] for r in read_jsonl(POSTS) if r["uri"] in wanted}


@st.cache_data
def load_definitions() -> str:
    text = DEFS.read_text(encoding="utf-8")
    start, end = text.find("\nLabels\n"), text.find("\nOutput\n")
    return text[start:end].strip() if start != -1 and end != -1 else text


def load_human() -> dict[str, dict]:
    return {r["uri"]: r for r in read_jsonl(HUMAN)}


# ---------- labelling actions ----------

def save_label(uri: str, label: str) -> None:
    human = load_human()
    human[uri] = {
        "uri": uri,
        "label": label,
        "note": st.session_state.get(f"note_{uri}", "").strip(),
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "labeller": LABELLER,
    }
    sample = load_sample()
    write_jsonl(HUMAN, [human[u] for u in sample if u in human])
    st.session_state.idx += 1


def go_back() -> None:
    st.session_state.idx = max(0, st.session_state.idx - 1)


# ---------- pages ----------

def labelling_page(sample: list[str], human: dict[str, dict]) -> None:
    texts = load_texts(tuple(sample))
    done = sum(u in human for u in sample)
    idx = st.session_state.idx

    st.progress(done / N, text=f"**{done} / {N}** labelled")

    with st.expander("Label definitions (label_v1.txt)", expanded=False):
        st.text(load_definitions())

    if idx >= N:
        st.success(f"All {N} posts are labelled. Open **Results** in the sidebar.")
        st.button("← Back", on_click=go_back)
        return

    uri = sample[idx]
    existing = human.get(uri)
    st.caption(f"Post {idx + 1} of {N}" + (f" · your current label: **{existing['label']}**" if existing else ""))

    text = texts.get(uri, "(text not found in posts_clean.jsonl)")
    st.markdown(
        f'<div style="font-size:1.55rem;line-height:1.5;padding:1.1rem 1.3rem;'
        f'border:1px solid rgba(128,128,128,.35);border-radius:.6rem;'
        f'white-space:pre-wrap;overflow-wrap:anywhere;">{html.escape(text)}</div>',
        unsafe_allow_html=True,
    )
    st.write("")

    note_key = f"note_{uri}"
    if note_key not in st.session_state:
        st.session_state[note_key] = existing.get("note", "") if existing else ""

    cols = st.columns(4)
    for i, (col, label) in enumerate(zip(cols, LABELS), 1):
        col.button(
            f"{i} · {label}",
            key=f"btn_{label}",
            on_click=save_label,
            args=(uri, label),
            shortcut=str(i),
            type="primary" if existing and existing["label"] == label else "secondary",
            use_container_width=True,
        )

    st.text_input("Note (optional)", key=note_key, max_chars=200,
                  placeholder="Saved with your label when you click a button")
    st.button("← Back", on_click=go_back, disabled=idx == 0)


def kappa(pairs: list[tuple[str, str]]) -> float:
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    me, cl = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(me[l] * cl[l] for l in LABELS) / (n * n)
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def results_page(sample: list[str], human: dict[str, dict]) -> None:
    llm = {r["uri"]: r["label"] for r in read_jsonl(LLM)}
    texts = load_texts(tuple(sample))
    rows = [(u, human[u]["label"], llm[u], human[u].get("note", "")) for u in sample]
    pairs = [(me, cl) for _, me, cl, _ in rows]
    n = len(pairs)
    agree = sum(a == b for a, b in pairs)

    st.header("Results: your labels vs Claude's")
    c1, c2, c3 = st.columns(3)
    c1.metric("Agreement", f"{agree / n:.1%}", f"{agree} of {n}", delta_color="off")
    c2.metric("Cohen's kappa", f"{kappa(pairs):.3f}")
    c3.metric("Disagreements", n - agree)

    # The specific question: are Claude's mostly_en posts roman_hu to you?
    st.subheader("Claude's mostly_en → your roman_hu?")
    cl_en = sum(cl == "mostly_en" for _, cl in pairs)
    en_to_hu = sum(p == ("roman_hu", "mostly_en") for p in pairs)
    cl_hu = sum(cl == "roman_hu" for _, cl in pairs)
    hu_to_en = sum(p == ("mostly_en", "roman_hu") for p in pairs)
    share = f" ({en_to_hu / cl_en:.0%})" if cl_en else ""
    st.markdown(
        f"- Claude labelled **{cl_en}** sample posts `mostly_en`; you labelled **{en_to_hu}** of them `roman_hu`{share}.\n"
        f"- The opposite direction: Claude labelled **{cl_hu}** posts `roman_hu`; you labelled **{hu_to_en}** of them `mostly_en`."
    )
    if en_to_hu > hu_to_en:
        st.warning(f"Yes: {en_to_hu} posts moved mostly_en → roman_hu, against {hu_to_en} the other way. "
                   "You draw the line further towards roman_hu than Claude does.")
    elif en_to_hu == 0:
        st.success("No: none of Claude's mostly_en posts got roman_hu from you.")
    else:
        st.info(f"No clear one-way shift: {en_to_hu} mostly_en → roman_hu, {hu_to_en} roman_hu → mostly_en.")

    me_c, cl_c = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    st.dataframe(
        pd.DataFrame({"You": [me_c[l] for l in LABELS], "Claude": [cl_c[l] for l in LABELS]}, index=LABELS).T,
        use_container_width=True,
    )

    st.subheader("Confusion matrix")
    st.caption("Rows = your label, columns = Claude's label. The diagonal is agreement.")
    cm = pd.DataFrame(0, index=[f"you: {l}" for l in LABELS], columns=[f"Claude: {l}" for l in LABELS])
    for me, cl in pairs:
        cm.loc[f"you: {me}", f"Claude: {cl}"] += 1

    def shade(df: pd.DataFrame) -> pd.DataFrame:
        style = pd.DataFrame("", index=df.index, columns=df.columns)
        for i in range(len(LABELS)):
            style.iloc[i, i] = "background-color: rgba(46,160,67,.25); font-weight: 600"
        r, c = LABELS.index("roman_hu"), LABELS.index("mostly_en")
        if df.iloc[r, c]:
            style.iloc[r, c] = "background-color: rgba(210,153,34,.35); font-weight: 600"
        return style

    st.dataframe(cm.style.apply(shade, axis=None), use_container_width=True)

    st.subheader("Disagreements")
    dis = [r for r in rows if r[1] != r[2]]
    pair_counts = Counter((me, cl) for _, me, cl, _ in dis)
    options = ["All"] + [f"you = {me} · Claude = {cl} ({k})" for (me, cl), k in pair_counts.most_common()]
    keys = [None] + [p for p, _ in pair_counts.most_common()]
    choice = st.selectbox("Filter by label pair", range(len(options)), format_func=lambda i: options[i])
    shown = [r for r in dis if keys[choice] is None or (r[1], r[2]) == keys[choice]]
    st.caption(f"{len(shown)} post(s)")
    for uri, me, cl, note in shown:
        with st.container(border=True):
            st.markdown(f"you: `{me}` · Claude: `{cl}`" + (f" · note: _{html.escape(note)}_" if note else ""))
            st.text(texts.get(uri, "(text not found)"))


# ---------- main ----------

st.set_page_config(page_title="Label review", page_icon="🏷️", layout="centered")
sample = load_sample()
human = load_human()
done = sum(u in human for u in sample)

if "idx" not in st.session_state:  # resume at the first unlabelled post
    st.session_state.idx = next((i for i, u in enumerate(sample) if u not in human), N)

page = st.sidebar.radio("Page", ["Label", "Results"])
st.sidebar.caption(f"{done} / {N} labelled · labeller: {LABELLER}")

if page == "Label":
    labelling_page(sample, human)
elif done < N:
    st.info(f"Results open after all {N} posts are labelled ({N - done} to go).")
else:
    results_page(sample, human)
