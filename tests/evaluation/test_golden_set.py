from eval_rag import evaluate


def test_recall_dan_penolakan_memenuhi_target():
    r = evaluate()
    assert r["recall_at_k"] >= 0.9, r
    assert r["refusal_rate"] == 1.0, r
