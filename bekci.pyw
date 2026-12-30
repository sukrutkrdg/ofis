"""Bekci: data/bekci.json'daki programlari ayakta tutar, saatli isleri calistirir.

Windows Gorev Zamanlayici bunu her 5 dakikada bir acar; zaten calisiyorsa ikinci kopya hemen kapanir.
data/BEKCI_DUR dosyasi varken hicbir sey baslatmaz.
"""
import json
import re
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parent
VERI = KOK / "data"
GIZLI = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def log(m: str) -> None:
    yol = VERI / "bekci.log"
    if yol.exists() and yol.stat().st_size > 1_000_000:
        yol.replace(VERI / "bekci.eski.log")
    with open(yol, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {m}\n")


def oku(yol: Path, yoksa):
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return yoksa


def port_acik(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(2)
        return s.connect_ex(("127.0.0.1", port)) == 0


def surecler() -> str:
    # ConvertTo-Json degil duz metin: tek satirda bir komut satiri yeter
    return subprocess.run(["powershell", "-NoProfile", "-Command",
                           "Get-CimInstance Win32_Process | ForEach-Object { $_.CommandLine }"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          creationflags=GIZLI, timeout=60).stdout


def ayakta(p: dict, komutlar: str) -> bool:
    return port_acik(p["port"]) if p.get("port") else bool(re.search(p["surec"], komutlar))


def ac(komut: list[str], klasor: str | None, ad: str, pencere: bool = False) -> subprocess.Popen:
    if pencere:  # etkilesimli program kendi konsolunda acilir
        return subprocess.Popen(komut, cwd=klasor or KOK, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    with open(VERI / f"{ad}.log", "ab") as cikti:
        return subprocess.Popen(komut, cwd=klasor or KOK, stdin=subprocess.DEVNULL, stdout=cikti, stderr=cikti,
                                creationflags=GIZLI)


def vakti_gelen(saatler: list[str], son: str, simdi: datetime) -> str | None:
    """Bugun gecmis ve henuz calismamis en son saat. Bilgisayar kapaliyken kacan is acilista telafi edilir."""
    gecen = [f"{simdi:%Y-%m-%d} {s}" for s in sorted(saatler) if s <= f"{simdi:%H:%M}"]
    return gecen[-1] if gecen and gecen[-1] > son else None


def tur(durum: dict, isler: dict, simdi: datetime) -> None:
    ayar = oku(VERI / "bekci.json", {})
    programlar = ayar.get("programlar", [])
    komutlar = surecler() if any(p.get("surec") for p in programlar) else ""
    for p in programlar:
        if p.get("dur_dosyasi") and Path(p["dur_dosyasi"]).exists():
            continue
        if not ayakta(p, komutlar) and time.time() - durum.setdefault("acilis", {}).get(p["ad"], 0) > 120:
            durum["acilis"][p["ad"]] = time.time()
            ac(p["komut"], p.get("klasor"), p["ad"])
            log(f"{p['ad']} kapaliydi, baslatildi")
    for i in ayar.get("saatli", []):
        ad, calisan = i["ad"], isler.get(i["ad"])
        if calisan:
            surec, basladi = calisan
            if surec.poll() is not None:
                log(f"{ad} bitti (kod {surec.returncode})")
                del isler[ad]
            elif time.time() - basladi > 60 * i.get("en_cok_dakika", 60):
                subprocess.run(["taskkill", "/PID", str(surec.pid), "/T", "/F"], creationflags=GIZLI, capture_output=True)
                log(f"{ad} suresini asti, kapatildi")
                del isler[ad]
            continue
        vakit = vakti_gelen(i["saatler"], durum.setdefault("saatli", {}).get(ad, ""), simdi)
        if vakit:
            durum["saatli"][ad] = vakit  # once kaydet: hata olursa ayni is art arda acilmasin
            (VERI / "bekci_durum.json").write_text(json.dumps({"saatli": durum["saatli"]}), encoding="utf-8")
            isler[ad] = (ac(i["komut"], i.get("klasor"), ad, i.get("pencere", False)), time.time())
            log(f"{ad} basladi ({vakit})")


def main() -> None:
    VERI.mkdir(exist_ok=True)
    kilit = socket.socket()  # tek kopya kilidi
    try:
        kilit.bind(("127.0.0.1", 8399))
    except OSError:
        return
    log("Bekci basladi")
    if sys.platform == "win32":
        import ctypes
        acik_ms = ctypes.windll.kernel32.GetTickCount64()
        if acik_ms < 600_000:  # Windows yeni acildi: Baslangic klasorundeki programlar once yerlessin, cift acilmasin
            time.sleep(90)
    durum, isler = {"saatli": oku(VERI / "bekci_durum.json", {}).get("saatli", {})}, {}
    while True:
        try:
            if not (VERI / "BEKCI_DUR").exists():
                tur(durum, isler, datetime.now())
        except Exception as e:
            log(f"HATA {type(e).__name__}: {e}")
        time.sleep(30)


if __name__ == "__main__":
    sys.exit(main())
