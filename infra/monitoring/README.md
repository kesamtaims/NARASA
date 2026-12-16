# Monitoring (rencana)

Pada prototipe, observability masih berupa **audit log** (menu Audit Log di web, endpoint
`GET /api/v1/audit`, dan opsi file JSONL lewat `NARASA_AUDIT_FILE`).

Rencana tahap berikutnya (sesuai Bab 4.4): Prometheus + Grafana untuk metrik latency (P50/P95/P99),
error rate, dan penggunaan LLM; serta OpenTelemetry untuk tracing. Tambahkan `prometheus.yml`
dan dashboard Grafana di folder ini ketika endpoint `/metrics` sudah tersedia.
