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
    stok.otomatik_tur(t + stok.HAFTA, fikir(True), denetim)
    assert cagri[-1] == "fikir"


def test_otomatik_fikir_kuyruga_gider(tmp_path, monkeypatch):
    monkeypatch.setattr(ayarlar, "VERI", tmp_path)
    monkeypatch.setattr(stok, "yollar", lambda: {"kuyruk": tmp_path / "k.jsonl"})
    f = {"konu": "a", "baslik": "Pastel eggs on linen", "prompt": "Soft studio scene with pastel eggs and empty space",
         "tur": "efekt", "oran": "1:1", "neden": "n"}
    rapor = stok.otomatik_fikir_bitti(["", json.dumps({"fikirler": [f]}), '{"elenenler": []}'])
    assert "otomatik üretime gönderildi" in rapor and "Onaylamak" not in rapor
    assert len((tmp_path / "k.jsonl").read_text(encoding="utf-8").splitlines()) == 1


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
