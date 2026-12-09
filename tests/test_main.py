import os

# Harus diatur sebelum main diimpor
os.environ["API_KEY"] = "rahasia-test"

import pytest
from fastapi.testclient import TestClient
import main

client = TestClient(main.app)
H = {"X-API-Key": "rahasia-test"}
BARU = {"judul": "Belajar deploy", "isi": "Vercel", "tag": ["Deploy", "python "]}


@pytest.fixture(autouse=True)
def bersihkan_data():
    main.db.clear()
    main._next_id = 1


# 1. Cek health
def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# 2. Buat dan baca catatan + normalisasi tag
def test_buat_dan_baca():
    r = client.post("/catatan", json=BARU, headers=H)
    assert r.status_code == 201
    data = r.json()
    assert data["id"] == 1
    assert data["tag"] == ["deploy", "python"]

    r = client.get("/catatan/1")
    assert r.status_code == 200
    assert r.json()["judul"] == "Belajar deploy"


# 3. POST tanpa API key ditolak (401)
def test_tanpa_api_key_ditolak():
    r = client.post("/catatan", json=BARU)
    assert r.status_code == 401


# 4. POST dengan API key salah ditolak (401)
def test_api_key_salah_ditolak():
    r = client.post("/catatan", json=BARU, headers={"X-API-Key": "kunci-ngawur"})
    assert r.status_code == 401


# 5. Server tanpa API_KEY terkonfigurasi membalas 503
def test_server_tanpa_api_key_terkonfigurasi(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    r = client.post("/catatan", json=BARU, headers=H)
    assert r.status_code == 503


# 6. Validasi judul terlalu pendek (422)
def test_validasi_judul_terlalu_pendek():
    r = client.post("/catatan", json={"judul": "ab"}, headers=H)
    assert r.status_code == 422


# 7. Catatan tidak ditemukan (404)
def test_catatan_tidak_ada():
    r = client.get("/catatan/99")
    assert r.status_code == 404


# 8. Ubah catatan dengan PUT
def test_ubah_catatan():
    client.post("/catatan", json=BARU, headers=H)
    r = client.put(
        "/catatan/1",
        json={"judul": "Judul Baru", "isi": "Isi baru", "tag": ["update"]},
        headers=H,
    )
    assert r.status_code == 200
    assert r.json()["id"] == 1
    assert r.json()["judul"] == "Judul Baru"


# 9. Hapus catatan dengan DELETE lalu cek GET (204 lalu 404)
def test_hapus_catatan():
    client.post("/catatan", json=BARU, headers=H)
    r = client.delete("/catatan/1", headers=H)
    assert r.status_code == 204

    r_cek = client.get("/catatan/1")
    assert r_cek.status_code == 404


# 10. Filter tag dan pencarian q
def test_filter_tag_dan_pencarian():
    client.post("/catatan", json={"judul": "Catatan Python", "isi": "FastAPI", "tag": ["python"]}, headers=H)
    client.post("/catatan", json={"judul": "Catatan Deploy", "isi": "Vercel", "tag": ["deploy"]}, headers=H)

    r = client.get("/catatan", params={"tag": "python", "q": "fastapi"})
    assert r.status_code == 200
    hasil = r.json()
    assert len(hasil) == 1
    assert hasil[0]["judul"] == "Catatan Python"


# 11. Pagination (skip=1&limit=1 pada 3 catatan)
def test_pagination():
    for i in range(1, 4):
        client.post("/catatan", json={"judul": f"Catatan {i}"}, headers=H)

    r = client.get("/catatan", params={"skip": 1, "limit": 1})
    assert r.status_code == 200
    hasil = r.json()
    assert len(hasil) == 1
    assert hasil[0]["judul"] == "Catatan 2"