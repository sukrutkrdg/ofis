"""Ajanlarin araclari. Dosya araclari yalnizca o isin klasorunde calisir."""
from pathlib import Path

from crewai.tools import tool

UZANTILAR = {".md", ".txt", ".csv", ".json", ".yaml", ".yml", ".html", ".css",
             ".js", ".ts", ".tsx", ".jsx", ".py", ".sql", ".xml", ".svg"}
EN_BUYUK = 1_000_000


def guvenli_yol(klasor: Path, ad: str) -> Path:
    kok = klasor.resolve()
    yol = (kok / ad.strip()).resolve()
    if yol == kok or not yol.is_relative_to(kok) or ":" in ad:
        raise ValueError("Dosya adı iş klasörünün dışına çıkamaz")
    if yol.suffix.lower() not in UZANTILAR:
        raise ValueError(f"İzin verilen uzantılar: {', '.join(sorted(UZANTILAR))}")
    return yol


def arac_yap(klasor: Path) -> dict:
    @tool("web_ara")
    def web_ara(sorgu: str) -> str:
        """Web'de arama yapar; başlık, adres ve özet döndürür. Sorguya kişisel veri yazma."""
        from ddgs import DDGS

        try:
            sonuc = DDGS(timeout=15).text(sorgu, max_results=6)
        except Exception as e:
            return f"Arama başarısız: {e}. Bilgiyi uydurma, bulunamadığını yaz."
        return "\n\n".join(f"{s['title']}\n{s['href']}\n{s['body']}" for s in sonuc) or "Sonuç yok."

    @tool("dosya_yaz")
    def dosya_yaz(ad: str, icerik: str) -> str:
        """İş klasörüne metin dosyası yazar. ad: örn. 'rapor.md'. icerik: dosyanın tamamı."""
        try:
            yol = guvenli_yol(klasor, ad)
            if len(icerik.encode()) > EN_BUYUK:
                raise ValueError("Dosya çok büyük (en fazla 1 MB)")
            yol.parent.mkdir(parents=True, exist_ok=True)
            yol.write_text(icerik, encoding="utf-8")
        except (ValueError, OSError) as e:
            return f"Yazılamadı: {e}"
        return f"Kaydedildi: {yol.relative_to(klasor.resolve()).as_posix()}"

    @tool("dosya_oku")
    def dosya_oku(ad: str) -> str:
        """İş klasöründeki bir metin dosyasını okur."""
        try:
            return guvenli_yol(klasor, ad).read_text(encoding="utf-8")
        except (ValueError, OSError) as e:
            return f"Okunamadı: {e}"

    @tool("dosya_listele")
    def dosya_listele() -> str:
        """İş klasöründeki dosyaları listeler."""
        return "\n".join(dosyalar(klasor)) or "Klasör boş."

    return {t.name: t for t in (web_ara, dosya_yaz, dosya_oku, dosya_listele)}


def dosyalar(klasor: Path) -> list[str]:
    return sorted(p.relative_to(klasor).as_posix() for p in klasor.rglob("*") if p.is_file())
