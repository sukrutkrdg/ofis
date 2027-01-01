import importlib.machinery
import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from ofis import ayarlar, stok

y = importlib.machinery.SourceFileLoader("bekci", str(Path(__file__).parent.parent / "bekci.pyw"))
bekci = importlib.util.module_from_spec(importlib.util.spec_from_loader("bekci", y))
y.exec_module(bekci)


def test_haftalik_dongu(tmp_path, monkeypatch):
    monkeypatch.setattr(ayarlar, "VERI", tmp_path)
    cagri = []
    fikir = lambda sonuc: (lambda: (cagri.append("fikir"), sonuc)[1])
    denetim = lambda: (cagri.append("denetim"), True)[1]
    t = 1_800_000_000
    stok.otomatik_tur(t, fikir(True), denetim)
    assert cagri == []  # kapaliyken bir sey yapmaz
    stok.otomatik_yaz(acik=True)
    stok.otomatik_tur(t, fikir(False), denetim)  # ofis mesgul
    stok.otomatik_tur(t, fikir(True), denetim)
    stok.otomatik_tur(t + 60, fikir(True), denetim)
    stok.otomatik_tur(t + 120, fikir(True), denetim)
    assert cagri == ["fikir", "fikir", "denetim"]
    stok.otomatik_tur(t + stok.FIKIR_ARASI, fikir(True), denetim)
    assert cagri[-1] == "fikir"


def test_onay_muduru(tmp_path, monkeypatch):
    monkeypatch.setattr(ayarlar, "VERI", tmp_path)
    monkeypatch.setattr(stok, "yollar", lambda: {"kuyruk": tmp_path / "k.jsonl"})
    monkeypatch.setattr(stok, "konu_anahtari", lambda b: b)
    ham = [{"konu": f"k{i}", "baslik": f"{ad} still life {i}", "prompt": f"Soft studio scene {i} with pastel eggs and empty space",
            "tur": "efekt", "oran": "1:1", "neden": "n", "puan": 10} for i, ad in enumerate("Teapot Lantern Basket Compass Feather Kettle Pinecone Seashell Typewriter Umbrella".split(), 1)]
    puan = [7, 9, 6, 8, 10, 7, 8, 9]  # 9. fikre puan yok, 10. fikrin puani gecersiz; yazarin kendi puani sayilmaz
    puanlar = [{"no": i, "puan": p, "gerekce": "g"} for i, p in enumerate(puan, 1)] + [{"no": 10, "puan": 99}]
    adimlar = ["", json.dumps({"fikirler": ham}), '{"elenenler": [{"no": 5, "sebep": "klişe"}]}', json.dumps({"puanlar": puanlar})]

    assert "onayını bekliyor" in stok.fikir_bitti(adimlar)  # otomatik kapali: onay kullanicida
    assert not (tmp_path / "k.jsonl").exists()
    (tmp_path / "stok" / "fikirler.json").unlink()

    stok.otomatik_yaz(acik=True)
    rapor = stok.fikir_bitti(adimlar)
    kuyruk = [json.loads(x)["baslik"][-1] for x in (tmp_path / "k.jsonl").read_text(encoding="utf-8").splitlines()]
    assert kuyruk == ["2", "8", "4", "7", "1", "6"]
    assert rapor.startswith("## 6 fikir onaylandı") and "puansız" in rapor and stok.otomatik()["son_fikir"] > 0
    assert not [f for f in stok._oku("fikirler.json", []) if f["durum"] == "bekliyor"]


def test_onay_yoksa_ertesi_gun_yeniden_dener(tmp_path, monkeypatch):
    monkeypatch.setattr(ayarlar, "VERI", tmp_path)
    t = 1_800_000_000
    stok.otomatik_yaz(acik=True, son_denetim=t + 9 * stok.GUN)
    cagri = []
    baslat = lambda: (cagri.append(1), True)[1]
    stok.otomatik_tur(t, baslat, None)
    with pytest.raises(ValueError):  # is "hata" ile biter, son_fikir ilerlemez
        stok.fikir_bitti(["", "bozuk", "bozuk", "bozuk"])
    stok.otomatik_tur(t + 600, baslat, None)
    assert len(cagri) == 1
    stok.otomatik_tur(t + stok.YENIDEN_DENE, baslat, None)
    assert len(cagri) == 2


def test_benzer_konular_elenir():
    f = lambda b: {"konu": "k", "baslik": b, "prompt": "Soft studio scene with empty space and gentle light", "tur": "efekt", "oran": "1:1"}
    yeni = ["Green Prism Light Effect on Dark Background", "Water Droplet on White Background", "Handmade Linen Envelope on Oak",
            "Linen Envelope with Oak Leaf", "Soft Purple Gradient Background", "Copper Kettle on Slate"]
    iyi, notlar = stok.fikir_suz([f(b) for b in yeni], {}, set(), ["Prism Light Effect on Dark Green", "Single Crystal Water Drop on White"],
                                 ["Copper pot with steam and slate board on wooden kitchen table"])
    assert [x["baslik"] for x in iyi] == ["Handmade Linen Envelope on Oak", "Copper Kettle on Slate"] and len(notlar) == 4


def test_bozuk_json_satiri_isi_dusurmez():
    iyi = '{"no": 1, "puan": 8, "gerekce": "iyi"}'
    tirnak = """{"no": 2, "puan": 5, "gerekce": 'Altın çerçeve' ve 'bej zemin' klişe.'}"""
    v = stok.json_bul('{"puanlar": [' + iyi + "," + tirnak + ',{"no": 3, "puan": },' + iyi + "]}", "puanlar")
    assert [x and x["puan"] for x in v] == [8, 5, None, 8] and "bej zemin" in v[1]["gerekce"]
    for kotu in ("", "bozuk", '{"baska": [}'):
        with pytest.raises(ValueError):
            stok.json_bul(kotu, "puanlar")


@pytest.mark.parametrize("son,saat,beklenen", [
    ("", "08:00", None), ("", "09:20", "2027-01-05 09:17"), ("2027-01-05 09:17", "12:00", None),
    ("2027-01-04 18:17", "23:00", "2027-01-05 18:17")])
def test_vakti_gelen(son, saat, beklenen):
    assert bekci.vakti_gelen(["09:17", "18:17"], son, datetime.fromisoformat(f"2027-01-05 {saat}")) == beklenen


def test_bekci_baslatir_ve_dur_dosyasina_uyar(tmp_path, monkeypatch):
    monkeypatch.setattr(bekci, "VERI", tmp_path)
    komut = lambda ad: [sys.executable, "-c", f"open(r'{tmp_path / ad}', 'a').write('x')"]
    (tmp_path / "dur").touch()
    (tmp_path / "bekci.json").write_text(json.dumps({
        "programlar": [{"ad": "p1", "port": 1, "komut": komut("p1.txt")},
                       {"ad": "p2", "port": 1, "komut": komut("p2.txt"), "dur_dosyasi": str(tmp_path / "dur")}],
        "saatli": [{"ad": "s1", "saatler": ["00:00"], "komut": komut("s1.txt")}]}), encoding="utf-8")
    durum, isler = {}, {}
    bekci.tur(durum, isler, datetime.now())
    isler["s1"][0].wait(20)
    for _ in range(3):
        bekci.tur(durum, isler, datetime.now())
    bitis = bekci.time.time() + 10
    while not (tmp_path / "p1.txt").exists() and bekci.time.time() < bitis:
        bekci.time.sleep(.2)
    assert (tmp_path / "p1.txt").read_text() == "x" and (tmp_path / "s1.txt").read_text() == "x"
    assert not (tmp_path / "p2.txt").exists() and isler == {}
