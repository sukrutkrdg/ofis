# Ajan Ofisi

CrewAI üzerinde çalışan, rolleri senin belirlediğin bir yapay zekâ ofisi. İşi verirsin; Müdür parçalara
böler, uygun ajanlara dağıtır, sonuçları birleştirip teslim eder.

## Çalıştırma

`Baslat.bat` dosyasına çift tıkla (veya `uv run python main.py`). Adres: http://127.0.0.1:8400

## Model

Anthropic anahtarı şart değildir.

- **Claude (isteğe bağlı):** `.env.example` dosyasını `.env` adıyla kopyala, `ANTHROPIC_API_KEY` satırını doldur.
  Varsayılan model `claude-opus-5-6` olur. Kullanım ücretlidir.
- **Yerel (ücretsiz):** Sağ üstteki listeden Ollama modellerinden birini seç. Araç kullanamayan modeller
  (orca-mini, smollm2 gibi) listede çıkmaz. Seçim `data/ayar.json` dosyasında saklanır.
  Uzun işlerde bağlam yetmezse Ollama'yı daha büyük `OLLAMA_CONTEXT_LENGTH` ile başlat.
- Her ajana ayrı model verebilirsin: masasına tıkla, "Model" alanını doldur.

## Art Stock

Üst menüdeki "Art Stock" ekranı Adobe Stock üretimini yönetir (http://127.0.0.1:8400/stok).

1. **Ajanlardan fikir iste:** Trend Avcısı, Fikir Yazarı ve Kural Denetçisi (`ekip_stok.yaml`) sırayla çalışır.
   Onayladığın fikirler üretim kuyruğuna (`onayli_fikirler.jsonl`) yazılır; üretim betiği yeni partide önce bunları alır.
2. **Klasörü denetle:** Yükleme klasöründeki görselleri ölçer; aynı konunun tekrarlarını, daha önce yüklenenleri ve
   net olmayanları ayırır. Kalanlara `qwen3-vl:8b-instruct` ile görsele bakarak başlık ve etiket yazar.
3. **Onayla, sonra paketle:** Onaylananlar CSV'siyle birlikte `Masaüstü/Adobe_Onayli` klasörüne kopyalanır.
   İnsan görünenler ayrı klasördedir.

4. **Adobe'a yükledim:** Paketi yükledikten sonra bas. Paket ve orijinalleri `Masaüstü/Adobe_Yuklendi` klasörüne
   taşınır; aynı konunun kopyaları da bir daha önerilmez.

Program Adobe'a kendisi dosya göndermez ve hiçbir görseli silmez. Yüklerken "Created using generative AI tools"
kutusunu her dosyada işaretle; `insan_var` paketinde "People and Property are fictional" kutusunu da işaretle.
Adobe sayıları (`data/stok/adobe.json`) elle alınmış bir kopyadır, kendiliğinden güncellenmez.
Klasör yolları `data/stok/ayar.json` ile değiştirilebilir (`yukleme`, isteğe bağlı ikinci kaynak `yukleme2`, `onayli`, `arsiv`, `kuyruk`).

## Otomatik düzen

`bekci.pyw`, `data/bekci.json` dosyasında yazan programları ayakta tutar ve saatli işleri çalıştırır. Kapanan programı en geç
2,5 dakikada yeniden açar. Windows Görev Zamanlayıcı'daki `AjanOfisi-Bekci` görevi bekçiyi 5 dakikada bir yoklar.

- `HER_SEYI_BASLAT.bat`: her şeyi elle ayağa kaldırır. `OTOMATIGI_DURDUR.bat`: yeni program açılmasını durdurur.
- Art Stock ekranındaki "Otomatik" kutusu açıkken ofis her gün trend araştırır ve klasörü denetler.
  Onay Müdürü fikirleri puanlar; 7 ve üzeri alan en iyi 6 fikir kuyruğa girer. Önceki fikirlere veya arşive benzeyen
  konular elenir. Hiçbiri onaylanmazsa 6 saat sonra yeniden denenir.
- Kayıtlar: `data/bekci.log`.

```json
{"programlar": [{"ad": "ofis", "port": 8400, "komut": [".venv/Scripts/python.exe", "main.py", "--sessiz"]},
                {"ad": "baska", "surec": "betik\\.py", "komut": ["pythonw", "betik.py"], "klasor": "C:/yol", "dur_dosyasi": "C:/yol/DUR.txt"}],
 "saatli": [{"ad": "gorev", "saatler": ["09:17"], "komut": ["cmd", "/c", "..."], "pencere": true, "en_cok_dakika": 60}]}
```

## Bilinmesi gerekenler

- Aynı anda tek iş çalışır; adımlar sırayla yürür. "Durdur" o anki adım bitince etkili olur.
- Ajanlar kod çalıştırmaz. Yalnızca `data/isler/<iş>/dosyalar` klasörüne yazar.
- "Web'de ara" aracının sorguları dış arama motorlarına gider.
- CrewAI'nin anonim telemetrisi kapalıdır.
- Kadro değişiklikleri `data/ekip.yaml` dosyasındadır; silersen fabrika kadrosu geri gelir.

## Testler

`uv run pytest`
