from analysis.summary import BSKY_MOD, build, kappa, tag_group, wilson


def test_tag_group():
    assert tag_group(None) == "none"
    assert tag_group([]) == "none"
    assert tag_group(["en", "en-US"]) == "en"
    assert tag_group(["en", "ur"]) == "hi/ur"
    assert tag_group(["hi-Latn"]) == "hi/ur"
    assert tag_group(["pt"]) == "other"


def test_wilson_and_kappa():
    lo, hi = wilson(203, 254)
    assert round(lo, 3) == 0.746 and round(hi, 3) == 0.844
    assert kappa([("a", "a"), ("b", "b")]) == 1.0


def test_build_counts_only():
    posts = [
        {"uri": "u1", "text": "SECRET TEXT", "langs": ["en"],
         "labels": [{"src": BSKY_MOD, "val": "porn"}]},
        {"uri": "u2", "text": "x", "langs": []},
        {"uri": "u3", "text": "y", "langs": ["ur"]},
    ]
    llm = [{"uri": "u1", "label": "roman_hu"}, {"uri": "u2", "label": "roman_hu"},
           {"uri": "u3", "label": "mostly_en"}]
    out = build(posts, llm, [{"uri": "u1", "label": "roman_hu"}])
    assert "SECRET" not in out and "u1" not in out
    assert "| roman_hu | 2 | 66.7% |" in out
    assert "1 of 2 (50.0%)" in out
    assert "Reviewed: 1" in out
