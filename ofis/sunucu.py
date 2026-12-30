"""Yerel web sunucusu: http://127.0.0.1:8400"""
import asyncio
import json
import re

from . import ayarlar
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .ayarlar import ARACLAR, KOK, Ekip, ekip_oku, ekip_yaz, model_sec, modeller, varsayilan_model
from .motor import Ofis

app = FastAPI(title="Ajan Ofisi")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
app.mount("/static", StaticFiles(directory=KOK / "static"), name="static")
ofis = Ofis()


@app.middleware("http")
async def ayni_kaynak(istek: Request, devam):
    # Baska bir web sitesi tarayici uzerinden ofise is veremesin.
    kaynak = istek.headers.get("origin")
    if istek.method != "GET" and kaynak and kaynak.split("://")[-1] != istek.headers.get("host"):
        return JSONResponse({"detail": "Farklı kaynaktan istek reddedildi"}, 403)
    return await devam(istek)


class YeniIs(BaseModel):
    istek: str = Field(min_length=3, max_length=20000)


@app.get("/")
def anasayfa():
    return FileResponse(KOK / "static" / "index.html")


@app.get("/api/ofis")
def durum():
    return {"ekip": ekip_oku(), "araclar": ARACLAR, "model": varsayilan_model(),
            "aktif": ofis.aktif.id if ofis.mesgul() else None}


class ModelSecimi(BaseModel):
    model: str = Field(pattern=r"^(ollama|anthropic)/\S{1,100}$")


@app.get("/api/modeller")
def model_listesi():
    return modeller()


@app.put("/api/model")
def model_degistir(secim: ModelSecimi):
    liste = modeller()
    if secim.model not in {m["id"] for m in liste["yerel"] + liste["bulut"]}:
        raise HTTPException(422, "Bu model kullanılamıyor")
    model_sec(secim.model)
    return {"model": secim.model}


@app.put("/api/ekip")
def ekip_guncelle(ekip: Ekip):
    ekip_yaz(ekip)
    return ekip


@app.post("/api/isler")
def is_ver(yeni: YeniIs):
    if not yeni.istek.strip():
        raise HTTPException(422, "İş tanımı boş")
    i = ofis.baslat(yeni.istek.strip(), ekip_oku())
    if not i:
        raise HTTPException(409, "Ofis şu an başka bir iş üzerinde çalışıyor")
    return {"id": i.id}


@app.post("/api/isler/{kimlik}/durdur")
def durdur(kimlik: str):
    if not (ofis.mesgul() and ofis.aktif.id == kimlik):
        raise HTTPException(404, "Çalışan böyle bir iş yok")
    ofis.aktif.dur.set()
    return {"tamam": True}


def _klasor(kimlik: str):
    if not re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{4}", kimlik):
        raise HTTPException(404, "İş bulunamadı")
    return ayarlar.VERI / "isler" / kimlik


@app.get("/api/isler")
def gecmis():
    liste = []
    for f in sorted((ayarlar.VERI / "isler").glob("*/is.json"), reverse=True)[:30]:
        v = json.loads(f.read_text(encoding="utf-8"))
        liste.append({k: v[k] for k in ("id", "istek", "durum")})
    return liste


@app.get("/api/isler/{kimlik}/olaylar")
async def olaylar(kimlik: str):
    i = ofis.aktif if ofis.aktif and ofis.aktif.id == kimlik else None
    dosya = _klasor(kimlik) / "is.json"
    if not i and not dosya.exists():
        raise HTTPException(404, "İş bulunamadı")

    async def akis():
        kayit = i.olaylar if i else json.loads(dosya.read_text(encoding="utf-8"))["olaylar"]
        n = 0
        while True:
            while n < len(kayit):
                o = kayit[n]
                n += 1
                yield f"data: {json.dumps(o, ensure_ascii=False)}\n\n"
                if o["tur"] == "son":
                    return
            await asyncio.sleep(0.3)

    return StreamingResponse(akis(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache"})


@app.get("/api/isler/{kimlik}/dosya/{ad:path}")
def dosya_indir(kimlik: str, ad: str):
    kok = (_klasor(kimlik) / "dosyalar").resolve()
    yol = (kok / ad).resolve()
    if not yol.is_relative_to(kok) or not yol.is_file():
        raise HTTPException(404, "Dosya bulunamadı")
    # Ajanin yazdigi HTML bu sayfanin yetkisiyle calismasin diye hep indirilir.
    return FileResponse(yol, filename=yol.name, media_type="application/octet-stream")
