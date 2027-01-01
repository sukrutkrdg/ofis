import csv
import json
from datetime import date

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from ofis import ayarlar, stok, sunucu


@pytest.fixture
def ortam(tmp_path, monkeypatch):
    monkeypatch.setattr(ayarlar, "VERI", tmp_path / "data")
    y = {"yukleme": tmp_path / "gorsel", "onayli": tmp_path / "onayli", "arsiv": tmp_path / "arsiv", "kuyruk": tmp_path / "uretim" / "k.jsonl"}
    y["yukleme"].mkdir(); y["kuyruk"].parent.mkdir()
    monkeypatch.setattr(stok, "yollar", lambda: y)
    basliklar = {"a.jpg": "Red silk ribbon on green backdrop", "b.jpg": "Red silk ribbon on green table at dawn",
                 "c.jpg": "Blue paper boats floating", "d.jpg": "Woman holding white tulips", "e.jpg": "Golden dust swirl",
                 "f.jpg": "Yellow lemons pattern", "g.jpg": "Tiny seashell"}
    r = np.random.default_rng(1)
    for i, ad in enumerate(basliklar):
        kaba = r.integers(0, 255, (9, 9, 3), dtype=np.uint8)
        im = Image.fromarray(kaba).resize((800, 600) if ad == "g.jpg" else (2600, 1800), Image.Resampling.BICUBIC)
        if ad != "f.jpg":  # f bulanik kalir
            g = {"a.jpg": 40}.get(ad, 20)
            a = np.asarray(im).astype(int) + r.integers(-g, g, (im.height, im.width, 1))
            im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
        im.save(y["yukleme"] / ad, quality=95)
    with open(y["yukleme"] / "adobe_upload.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["Filename", "Title", "Keywords", "Category", "Releases"])
        w.writerows([a, b, "design", 11, ""] for a, b in basliklar.items())
    stok._yaz("adobe.json", {"kabul": 1, "yuklenen": ["c"], "ret": [{"id": "x", "sebep": "benzer", "nis": "n"}] * 3})
    monkeypatch.setattr(stok, "gorsel_sor", lambda p: {"baslik": "T " + p.stem, "etiketler": ["k1", "k2"], "kategori": 8,
                                                       "insan": p.stem == "d", "supheli": ""})
    d = stok.Denetim(); d.olcum(); d.metadata()
    return y


def test_denetim(ortam):
    durum = {a: k["durum"] for a, k in stok._oku("denetim.json", {}).items()}
    assert durum == {"a.jpg": "aday", "b.jpg": "benzer", "c.jpg": "yuklendi", "d.jpg": "aday", "e.jpg": "aday",
                     "f.jpg": "teknik", "g.jpg": "teknik"}
    assert stok.ozet()["kabul_orani"] == 25


def test_onay_ve_paket(ortam):
    c = TestClient(sunucu.app)
    assert c.post("/api/stok/paketle").status_code == 422
    for ad in ("a.jpg", "d.jpg"):
        assert c.post("/api/stok/karar", json={"ad": ad, "karar": "onay"}).status_code == 200
    assert c.post("/api/stok/karar", json={"ad": "../x", "karar": "onay"}).status_code == 404
    s = c.post("/api/stok/paketle").json()
    assert s["sayi"] == {"insansiz": 1, "insan_var": 1}
    satir = list(csv.DictReader(open(next(ortam["onayli"].glob("*/insansiz/*.csv")), encoding="utf-8")))
    assert satir == [{"Filename": "a.jpg", "Title": "T a", "Keywords": "k1, k2", "Category": "8", "Releases": ""}]
    assert (ortam["yukleme"] / "a.jpg").exists()  # kaynak yerinde
    assert c.post("/api/stok/paketle").status_code == 422  # iki kez paketlenmez
    assert [a["ad"] for a in c.get("/api/stok/adaylar").json()] == ["e.jpg"]
    assert c.get("/api/stok/kucuk/a.jpg").status_code == 200
    assert c.get("/api/stok/kucuk/..%2Fkarar.json").status_code == 404


def test_yuklenen_arsive_gider_ve_kopyasi_aday_olmaz(ortam):
    c = TestClient(sunucu.app)
    c.post("/api/stok/karar", json={"ad": "a.jpg", "karar": "onay"})
    c.post("/api/stok/paketle")
    ad = c.get("/api/stok").json()["paketler"][0]["ad"]
    assert c.post("/api/stok/yuklendi", json={"ad": "../x"}).status_code == 404
    assert c.post("/api/stok/yuklendi", json={"ad": ad}).json() == {"tasinan": 1}
    assert not (ortam["yukleme"] / "a.jpg").exists() and (ortam["arsiv"] / "gorsel" / "a.jpg").exists()
    assert (ortam["arsiv"] / ad / "insansiz" / "a.jpg").exists() and not (ortam["onayli"] / ad).exists()
    stok.Denetim().olcum()
    durum = {a: k["durum"] for a, k in stok._oku("denetim.json", {}).items()}
    assert durum["a.jpg"] == "yuklendi" and durum["b.jpg"] == "benzer"
    assert stok.eski_yuklenenleri_arsivle() == 1  # c.jpg
    assert stok.eski_yuklenenleri_arsivle() == 0


def test_ikinci_klasor(ortam, tmp_path):
    ikinci = tmp_path / "ikinci"
    ikinci.mkdir()
    (ortam["yukleme"] / "e.jpg").rename(ikinci / "z.jpg")
    (ikinci / "adobe_upload.csv").write_text("Filename,Title\nz.jpg,Green jade stone\n", encoding="utf-8")
    ortam["yukleme2"] = ikinci
    d = stok.Denetim(); d.olcum(); d.metadata()
    stok.karar("z.jpg", "onay")
    stok.paketle()
    assert stok.yuklendi(stok._oku("paketler.json", [])[0]["ad"]) == 1
    assert not (ikinci / "z.jpg").exists() and (ortam["arsiv"] / "gorsel" / "z.jpg").exists()


def test_fikirler_ve_kuyruk(ortam):
    f = lambda b, p="A single clean studio scene with soft light and empty space on the left": {
        "konu": b, "baslik": b, "prompt": p, "tur": "efekt", "oran": "1:1", "neden": "n"}
    ham = [f("Pastel eggs on linen"), f("Pastel eggs on linen again"), f("Blue paper boats floating"),
           f("Marble swirl"), f("Shoes", "A Nike shoe on a plain studio backdrop with soft light and space"), f("Kisa", "x")]
    rapor = stok.fikir_ekle(["tema", json.dumps({"fikirler": ham}), '{"elenenler": [{"no": 4, "sebep": "klişe"}]}'])
    fikirler = stok._oku("fikirler.json", [])
    assert [x["baslik"] for x in fikirler] == ["Pastel eggs on linen", "Pastel eggs on linen again"][:len(fikirler)]
    assert "klişe" in rapor and "daha önce" in rapor and "marka" in rapor
    c = TestClient(sunucu.app); k = fikirler[0]["id"]
    assert c.post(f"/api/stok/fikir/{k}", json={"onay": True}).status_code == 200
    assert c.post(f"/api/stok/fikir/{k}", json={"onay": True}).status_code == 404
    assert json.loads(ortam["kuyruk"].read_text(encoding="utf-8"))["baslik"] == "Pastel eggs on linen"


def test_yardimcilar(ortam, monkeypatch):
    assert stok.temiz_baslik("Linen eye pillow dried lavender sachet and herbal balm on") == "Linen eye pillow dried lavender sachet and herbal balm"
    assert stok.temiz_etiket(["Design", "Red silk", "red silk", "bow."]) == ["red silk", "bow"]
    assert stok.paskalya(2027) == date(2027, 3, 28)
    t = {x["ad"]: x["tarih"] for x in stok.takvim(date(2026, 12, 30))}
    assert t["Anneler Günü"] == "2027-05-09" and t["Babalar Günü"] == "2027-06-20" and "Sevgililer Günü" not in t
    monkeypatch.setattr(stok, "_ara", lambda tur, sorgu: [{"sorgu": sorgu, "baslik": "Blacksmithing revival", "ozet": "o", "adres": ""}])
    ekip, plan = stok.ekip_plani()
    assert "Blacksmithing revival" in plan[0]["gorev"] and len(stok._oku("trend.json", {})["sonuclar"]) == 5
    monkeypatch.setattr(stok, "_ara", lambda tur, sorgu: [])
    assert "Arama sonuç vermedi" in stok.ekip_plani()[1][0]["gorev"]
    assert {p["ajan"] for p in plan} == {a.id for a in ekip.ajanlar}
