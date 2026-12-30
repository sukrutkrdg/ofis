import json
import time

import pytest
from crewai import BaseLLM
from fastapi.testclient import TestClient

from ofis import ayarlar, motor, sunucu
from ofis.araclar import arac_yap, guvenli_yol
from ofis.ayarlar import Ekip, ekip_oku

PLAN = {"adimlar": [{"ajan": "arastirmaci", "gorev": "Topla", "girdiler": []},
                    {"ajan": "yazar", "gorev": "Yaz", "girdiler": [1]}]}


class SahteLLM(BaseLLM):
    """Ag kullanmadan gercek CrewAI akisini surer."""
    def call(self, messages, *a, **k):
        metin = messages if isinstance(messages, str) else json.dumps(messages, ensure_ascii=False)
        KAYIT.append(metin)
        if "Yalnızca şu biçimde JSON" in metin:
            return PLANLAR.pop(0)
        if "son teslimi" in metin:
            return "SON TESLIM"
        if BEKLE:
            time.sleep(BEKLE[0])
        return "Final Answer: YAZI-SONUCU" if "İçerik Yazarı" in metin else "Final Answer: ARASTIRMA-SONUCU"


KAYIT, PLANLAR, BEKLE = [], [], []


@pytest.fixture
def istemci(tmp_path, monkeypatch):
    monkeypatch.setattr(ayarlar, "VERI", tmp_path)
    monkeypatch.setattr(motor, "llm_yap", lambda m="": SahteLLM(model="sahte"))
    KAYIT.clear(); BEKLE.clear(); PLANLAR[:] = [json.dumps(PLAN)]
    return TestClient(sunucu.app)


def olaylar(c, kimlik):
    metin = c.get(f"/api/isler/{kimlik}/olaylar").text
    return [json.loads(s[6:]) for s in metin.splitlines() if s.startswith("data: ")]


def test_is_uctan_uca(istemci):
    kimlik = istemci.post("/api/isler", json={"istek": "Bir yazı hazırla"}).json()["id"]
    o = olaylar(istemci, kimlik)
    assert [x["tur"] for x in o if x["tur"].startswith("adim")] == ["adim_basladi", "adim_bitti"] * 2, o
    assert o[-1]["durum"] == "bitti" and o[-1]["rapor"] == "SON TESLIM"
    assert any("İçerik Yazarı" in k and "ARASTIRMA-SONUCU" in k for k in KAYIT)  # sonuc devredildi
    assert istemci.get("/api/isler").json()[0]["id"] == kimlik


def test_bozuk_plan_bir_kez_duzeltilir(istemci):
    PLANLAR[:] = ["plan yok", json.dumps(PLAN)]
    kimlik = istemci.post("/api/isler", json={"istek": "Bir yazı"}).json()["id"]
    assert olaylar(istemci, kimlik)[-1]["durum"] == "bitti"
    PLANLAR[:] = ["x", "y"]
    kimlik = istemci.post("/api/isler", json={"istek": "Bir yazı"}).json()["id"]
    assert olaylar(istemci, kimlik)[-1]["durum"] == "hata"


def test_durdur_ve_mesgul(istemci):
    BEKLE.append(1.0)
    kimlik = istemci.post("/api/isler", json={"istek": "Uzun iş"}).json()["id"]
    assert istemci.post("/api/isler", json={"istek": "İkinci iş"}).status_code == 409
    time.sleep(0.4)
    assert istemci.post(f"/api/isler/{kimlik}/durdur").status_code == 200
    o = olaylar(istemci, kimlik)
    assert o[-1]["durum"] == "durduruldu"
    assert not any(x["tur"] == "adim_basladi" and x["ajan"] == "yazar" for x in o)


@pytest.mark.parametrize("adim", [
    {"ajan": "yok", "gorev": "x"}, {"ajan": "yazar", "gorev": ""}])
def test_gecersiz_plan(adim):
    with pytest.raises(motor.PlanHatasi):
        motor.plan_coz(json.dumps({"adimlar": [adim]}), ekip_oku())


@pytest.mark.parametrize("girdi", [[3], ["1"], [0], [9], "1", [True]])
def test_hatali_girdi_tum_oncekileri_verir(girdi):
    a = {"ajan": "yazar", "gorev": "x"}
    p = motor.plan_coz(json.dumps({"adimlar": [a, a, {**a, "girdiler": girdi}]}), ekip_oku())
    assert [x["girdiler"] for x in p] == [[], [], [1, 2]]


def test_dosya_araclari(tmp_path):
    for ad in ("../x.md", "C:/x.md", "..\\x.md", "a.md:gizli.md", "x.bat", ""):
        with pytest.raises(ValueError):
            guvenli_yol(tmp_path, ad)
    a = arac_yap(tmp_path)
    assert "Kaydedildi" in a["dosya_yaz"].run(ad="alt/ığü.md", icerik="şey")
    assert a["dosya_oku"].run(ad="alt/ığü.md") == "şey"
    assert "Yazılamadı" in a["dosya_yaz"].run(ad="../x.md", icerik="x")


def test_ekip_ve_koruma(istemci):
    e = istemci.get("/api/ofis").json()["ekip"]
    e["ajanlar"].append({**e["ajanlar"][0], "id": "yeni", "rol": "Yeni Rol"})
    assert istemci.put("/api/ekip", json=e).status_code == 200
    assert istemci.get("/api/ofis").json()["ekip"]["ajanlar"][-1]["id"] == "yeni"
    e["ajanlar"][-1]["rol"] = e["ajanlar"][0]["rol"]
    assert istemci.put("/api/ekip", json=e).status_code == 422
    assert istemci.post("/api/isler", json={"istek": "abc"}, headers={"Origin": "http://kotu.example"}).status_code == 403
    assert istemci.get("/api/ofis", headers={"Host": "kotu.example"}).status_code == 400


def test_model_secimi(istemci, monkeypatch):
    def sahte(yol, govde=None):
        if yol == "/api/tags":
            return {"models": [{"name": "iyi:8b", "size": 6e9}, {"name": "aracsiz:3b", "size": 2e9}]}
        return {"capabilities": ["completion"] + (["tools"] if govde["model"] == "iyi:8b" else [])}
    monkeypatch.setattr(ayarlar, "_ollama", sahte)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    m = istemci.get("/api/modeller").json()
    assert [x["id"] for x in m["yerel"]] == ["ollama/iyi:8b"] and m["bulut"] == []
    assert istemci.put("/api/model", json={"model": "ollama/iyi:8b"}).status_code == 200
    assert istemci.get("/api/ofis").json()["model"] == "ollama/iyi:8b"
    assert istemci.put("/api/model", json={"model": "ollama/aracsiz:3b"}).status_code == 422
    monkeypatch.setattr(ayarlar, "_ollama", lambda *a: (_ for _ in ()).throw(OSError()))
    assert "Ollama" in istemci.get("/api/modeller").json()["hata"]


def test_claude_istegi(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("OFIS_MODEL", "")
    monkeypatch.setattr(ayarlar, "VERI", tmp_path)
    llm = ayarlar.llm_yap()
    assert type(llm).__name__ == "AnthropicCompletion"
    p = llm._prepare_completion_params([{"role": "user", "content": "x"}])
    assert p["model"] == "claude-opus-5-6" and p["max_tokens"] == 16000
    assert not {"temperature", "top_p", "thinking", "tool_choice"} & set(p)
