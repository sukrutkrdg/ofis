"""Kadro ve model ayarlari."""
import json
import os
import re
import urllib.request
from pathlib import Path

# CrewAI import edilmeden once: anonim telemetri ve iz gonderimi kapali.
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

KOK = Path(__file__).resolve().parent.parent
load_dotenv(KOK / ".env")
VERI = Path(os.environ.get("OFIS_VERI") or KOK / "data")

ARACLAR = {
    "web_ara": "Web'de ara",
    "dosya_yaz": "Dosya yaz",
    "dosya_oku": "Dosya oku",
    "dosya_listele": "Dosyaları listele",
}


class Kisi(BaseModel):
    ad: str = Field(min_length=1, max_length=40)
    simge: str = Field(default="🙂", max_length=16)
    rol: str = Field(min_length=1, max_length=120)
    hedef: str = Field(min_length=1, max_length=1000)
    gecmis: str = Field(min_length=1, max_length=4000)
    model: str = Field(default="", max_length=120)


class Ajan(Kisi):
    id: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    araclar: list[str] = []

    @field_validator("araclar")
    @classmethod
    def _bilinen_arac(cls, v):
        bilinmeyen = set(v) - set(ARACLAR)
        if bilinmeyen:
            raise ValueError(f"Bilinmeyen araç: {', '.join(sorted(bilinmeyen))}")
        return v


class Ekip(BaseModel):
    mudur: Kisi
    ajanlar: list[Ajan] = Field(min_length=1, max_length=30)

    @field_validator("ajanlar")
    @classmethod
    def _tekil(cls, v):
        for alan in ("id", "rol"):
            degerler = [getattr(a, alan).strip() for a in v]
            if len(set(degerler)) != len(degerler):
                raise ValueError(f"İki ajanın '{alan}' değeri aynı olamaz")
        return v


def ekip_oku() -> Ekip:
    kayitli = VERI / "ekip.yaml"
    dosya = kayitli if kayitli.exists() else KOK / "ekip.yaml"
    return Ekip.model_validate(yaml.safe_load(dosya.read_text(encoding="utf-8")))


def ekip_yaz(ekip: Ekip) -> None:
    VERI.mkdir(parents=True, exist_ok=True)
    gecici = VERI / "ekip.yaml.tmp"
    gecici.write_text(
        yaml.safe_dump(ekip.model_dump(), allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    gecici.replace(VERI / "ekip.yaml")


OLLAMA = "http://127.0.0.1:11434"


def _ollama(yol: str, govde: dict | None = None, sure: float = 4) -> dict:
    istek = urllib.request.Request(OLLAMA + yol, json.dumps(govde).encode() if govde else None,
                                   {"Content-Type": "application/json"})
    with urllib.request.urlopen(istek, timeout=sure) as c:
        return json.load(c)


def modeller() -> dict:
    """Secilebilir modeller. Arac kullanamayan yerel modeller ofiste ise yaramaz, elenir."""
    yerel, hata = [], ""
    try:
        for m in _ollama("/api/tags")["models"]:
            yetenek = _ollama("/api/show", {"model": m["name"]}).get("capabilities", [])
            if "tools" in yetenek:
                yerel.append({"id": f"ollama/{m['name']}", "ad": m["name"],
                              "boyut": round(m["size"] / 1e9, 1)})
    except (OSError, ValueError, KeyError):
        hata = "Ollama'ya ulaşılamadı. Ollama uygulamasının açık olduğundan emin ol."
    bulut = [{"id": f"anthropic/{k}", "ad": ad} for k, ad in (
        ("claude-opus-5-6", "Claude Opus 5.6"), ("claude-sonnet-5-6", "Claude Sonnet 5.6"),
        ("claude-haiku-5-5", "Claude Haiku 5.5"))] if os.environ.get("ANTHROPIC_API_KEY", "").strip() else []
    return {"yerel": sorted(yerel, key=lambda m: m["boyut"]), "bulut": bulut, "hata": hata}


def model_sec(ad: str) -> None:
    VERI.mkdir(parents=True, exist_ok=True)
    (VERI / "ayar.json").write_text(json.dumps({"model": ad}), encoding="utf-8")


def varsayilan_model() -> str:
    try:
        if secili := json.loads((VERI / "ayar.json").read_text(encoding="utf-8")).get("model"):
            return secili
    except (OSError, ValueError):
        pass
    if secili := os.environ.get("OFIS_MODEL", "").strip():
        return secili
    if os.environ.get("ANTHROPIC_API_KEY", "").strip():
        return "anthropic/claude-opus-5-6"
    return "ollama/qwen3-vl:8b-instruct"


def llm_yap(model: str = ""):
    from crewai import LLM

    ad = model.strip() or varsayilan_model()
    if re.match(r"(anthropic/)?claude-", ad):
        # Akissiz istekte daha buyuk max_tokens SDK zaman asimina takilir.
        return LLM(model=ad if "/" in ad else f"anthropic/{ad}", max_tokens=16000)
    if ad.startswith("ollama/"):
        # Dusunme acikken yerel modeller tum sureyi dusunerek harcayip bos cevap donebiliyor.
        return LLM(model=ad, reasoning_effort="none")
    return LLM(model=ad)
