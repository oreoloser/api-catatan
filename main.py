from datetime import datetime, timezone
import os
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(
    title="API Catatan Belajar",
    description="Project latihan deploy: CRUD catatan dengan API key untuk operasi tulis.",
    version="1.0.0",
)

ALLOWED_ORIGINS = [
    o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["X-API-Key", "Content-Type"],
)


class CatatanIn(BaseModel):
    judul: str = Field(min_length=3, max_length=100, examples=["Belajar deploy"])
    isi: str = Field(default="", max_length=1000, examples=["Deploy API ke Vercel"])
    tag: list[str] = Field(
        default_factory=list, max_length=10, examples=[["python", "deploy"]]
    )


class Catatan(CatatanIn):
    id: int
    dibuat: datetime


db: dict[int, Catatan] = {}
_next_id = 1


def _normalisasi_tag(tag: list[str]) -> list[str]:
    """Huruf kecil, tanpa spasi tepi, tanpa tag kosong."""
    return [t.strip().lower() for t in tag if t.strip()]


def cek_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Dependency untuk melindungi endpoint tulis."""
    kunci_server = os.getenv("API_KEY", "")
    if not kunci_server:
        raise HTTPException(status_code=503, detail="API_KEY belum diatur di server")
    if not x_api_key or not secrets.compare_digest(
        x_api_key.encode(), kunci_server.encode()
    ):
        raise HTTPException(status_code=401, detail="API key salah atau tidak ada")


@app.get("/", tags=["umum"])
def beranda():
    return {
        "nama": "API Catatan Belajar",
        "versi": app.version,
        "dokumentasi": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["umum"])
def health():
    return {
        "status": "ok",
        "jumlah_catatan": len(db),
        "api_key_terkonfigurasi": bool(os.getenv("API_KEY")),
    }


@app.post(
    "/catatan",
    response_model=Catatan,
    status_code=201,
    dependencies=[Depends(cek_api_key)],
    tags=["catatan"],
)
def buat_catatan(data: CatatanIn):
    global _next_id
    isi = data.model_dump()
    isi["tag"] = _normalisasi_tag(data.tag)
    catatan = Catatan(id=_next_id, dibuat=datetime.now(timezone.utc), **isi)
    db[_next_id] = catatan
    _next_id += 1
    return catatan


@app.get("/catatan", response_model=list[Catatan], tags=["catatan"])
def daftar_catatan(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    tag: str | None = None,
    q: str | None = None,
):
    hasil = list(db.values())
    if tag:
        t = tag.strip().lower()
        hasil = [c for c in hasil if t in c.tag]
    if q:
        kata = q.strip().lower()
        hasil = [
            c for c in hasil if kata in c.judul.lower() or kata in c.isi.lower()
        ]
    return hasil[skip : skip + limit]


@app.get("/catatan/{catatan_id}", response_model=Catatan, tags=["catatan"])
def baca_catatan(catatan_id: int):
    if catatan_id not in db:
        raise HTTPException(status_code=404, detail="Catatan tidak ditemukan")
    return db[catatan_id]


@app.put(
    "/catatan/{catatan_id}",
    response_model=Catatan,
    dependencies=[Depends(cek_api_key)],
    tags=["catatan"],
)
def ubah_catatan(catatan_id: int, data: CatatanIn):
    if catatan_id not in db:
        raise HTTPException(status_code=404, detail="Catatan tidak ditemukan")
    isi = data.model_dump()
    isi["tag"] = _normalisasi_tag(data.tag)
    lama = db[catatan_id]
    db[catatan_id] = Catatan(id=catatan_id, dibuat=lama.dibuat, **isi)
    return db[catatan_id]


@app.delete(
    "/catatan/{catatan_id}",
    status_code=204,
    dependencies=[Depends(cek_api_key)],
    tags=["catatan"],
)
def hapus_catatan(catatan_id: int):
    if catatan_id not in db:
        raise HTTPException(status_code=404, detail="Catatan tidak ditemukan")
    del db[catatan_id]