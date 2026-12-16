import pytest
from fastapi.testclient import TestClient

from apps.api.main import create_app
from services.agent.llm import LLM


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app(LLM(enabled=False)))


def test_health(client):
    r = client.get("/api/v1/health").json()
    assert r["status"] == "ok" and r["llm"] is False and r["chunks"] > 0


def test_chat_dalam_materi_punya_sumber(client):
    r = client.post("/api/v1/chat", json={"message": "Jelaskan quicksort"}).json()
    assert r["citations"] and r["mode"] == "extractive" and r["verified"] is True


def test_chat_di_luar_materi_tidak_mengarang(client):
    r = client.post("/api/v1/chat", json={"message": "Siapa presiden Indonesia?"}).json()
    assert r["citations"] == [] and r["mode"] == "none"


def test_audit_hanya_admin(client):
    assert client.get("/api/v1/audit").status_code == 403
    r = client.get("/api/v1/audit", headers={"X-Role": "admin"})
    assert r.status_code == 200 and r.json()["events"]
    assert "event_type" in client.get("/api/v1/audit?format=csv", headers={"X-Role": "admin"}).text


def test_role_tidak_dikenal_ditolak(client):
    assert client.get("/api/v1/schedule", headers={"X-Role": "hacker"}).status_code == 400


def test_jadwal_read_only_dengan_timestamp(client):
    r = client.get("/api/v1/schedule").json()
    assert r["retrieved_at"] and r["items"]


def test_rencana_belajar(client):
    r = client.post("/api/v1/plan", json={"topics": ["Algoritma"], "days": 3, "minutes_per_day": 60})
    assert r.status_code == 200 and r.json()["plan"][-1]["aktivitas"] == "Simulasi ujian"


def test_kuis_alur_lengkap(client):
    q = client.post("/api/v1/quiz", json={"topic": "Jaringan Komputer", "count": 2}).json()
    res = client.post(f"/api/v1/quiz/{q['quiz_id']}/answer", json={"answers": [None, None]}).json()
    assert res["total"] == 2 and res["skor"] == 0



def test_halaman_web_disajikan(client):
    assert "NARASA" in client.get("/").text


def test_stats_untuk_dashboard(client):
    client.post("/api/v1/chat", json={"message": "Jelaskan quicksort"})
    s = client.get("/api/v1/stats").json()
    assert s["materi"]["potongan"] > 0 and s["chat"]["dijawab"] >= 1
    assert "per_jenis" in s["audit"]


def test_umpan_balik_dan_penguasaan_topik(client):
    assert client.post("/api/v1/feedback", json={"rating": "up", "excerpt": "uji"}).json()["ok"] is True
    assert client.post("/api/v1/feedback", json={"rating": "bagus"}).status_code == 422
    q = client.post("/api/v1/quiz", json={"topic": "Algoritma", "count": 2}).json()
    client.post(f"/api/v1/quiz/{q['quiz_id']}/answer", json={"answers": [None, None]})
    s = client.get("/api/v1/stats").json()
    assert s["umpan_balik"]["up"] >= 1
    assert s["penguasaan"]["Algoritma"] == 0.0

