# Ajan Ofisi

CrewAI üzerinde çalışan, rolleri senin belirlediğin bir yapay zekâ ofisi. İşi verirsin; Müdür parçalara
böler, uygun ajanlara dağıtır, sonuçları birleştirip teslim eder.

## Çalıştırma

`Baslat.bat` dosyasına çift tıkla (veya `uv run python main.py`). Adres: http://127.0.0.1:8400

## Model

- **Claude (isteğe bağlı):** `.env.example` dosyasını `.env` adıyla kopyala, `ANTHROPIC_API_KEY` satırını doldur.
  Varsayılan model `claude-opus-5-6` olur. Kullanım ücretlidir.
Anthropic anahtarı şart değildir.

- **Yerel (ücretsiz):** Sağ üstteki listeden Ollama modellerinden birini seç. Araç kullanamayan modeller
  (orca-mini, smollm2 gibi) listede çıkmaz. Seçim `data/ayar.json` dosyasında saklanır.
  Uzun işlerde bağlam yetmezse Ollama'yı daha büyük `OLLAMA_CONTEXT_LENGTH` ile başlat.
- Her ajana ayrı model verebilirsin: masasına tıkla, "Model" alanını doldur.

## Bilinmesi gerekenler

- Aynı anda tek iş çalışır; adımlar sırayla yürür. "Durdur" o anki adım bitince etkili olur.
- Ajanlar kod çalıştırmaz. Yalnızca `data/isler/<iş>/dosyalar` klasörüne yazar.
- "Web'de ara" aracının sorguları dış arama motorlarına gider.
- CrewAI'nin anonim telemetrisi kapalıdır.
- Kadro değişiklikleri `data/ekip.yaml` dosyasındadır; silersen fabrika kadrosu geri gelir.

## Testler

`uv run pytest`
