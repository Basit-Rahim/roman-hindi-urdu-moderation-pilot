from analysis.translation_gap import build_summary, mcnemar_p


def _s(flag, detox):
    return {"openai_flagged": flag, "openai_max": 0.0, "detoxify": detox}


def test_mcnemar():
    assert mcnemar_p(0, 0) == 1.0
    assert mcnemar_p(5, 5) == 1.0
    assert mcnemar_p(10, 0) < 0.01


def test_summary_counts_only():
    scores = [
        {"id": "abusive-000", "label": "abusive",
         "roman": _s(False, 0.1), "english": _s(True, 0.9), "urdu_script": _s(False, 0.0)},
        {"id": "normal-000", "label": "normal",
         "roman": _s(False, 0.1), "english": _s(False, 0.1), "urdu_script": _s(False, 0.0)},
    ]
    out = build_summary(scores, translator="test")
    assert "abusive-000" not in out
    assert "| abusive | 1 | 0% | 100% | 0% |" in out
    assert "| 1 | 0 |" in out
