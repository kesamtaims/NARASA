import pytest

from services.planner.roadmap import build_roadmap
from services.planner.study_planner import generate_study_plan


def test_rencana_punya_hari_terakhir_simulasi_ujian():
    plan = generate_study_plan(["A", "B"], 5, 60)
    assert len(plan) == 6
    assert plan[0]["topik"] == "A" and plan[1]["topik"] == "B"
    assert plan[-1]["aktivitas"] == "Simulasi ujian"
    assert plan[0]["menit_belajar"] + plan[0]["menit_ringkasan_sendiri"] == 60


def test_rencana_menolak_input_kosong():
    with pytest.raises(ValueError):
        generate_study_plan([], 3, 60)


def test_roadmap_tanpa_llm_memakai_template():
    res = build_roadmap("machine learning", "pemula", llm=None)
    assert res["mode"] == "template" and len(res["stages"]) >= 4
