# Rapor

Proje raporunun bölümleri bu klasörde Markdown olarak tutulur. Son rapor bu dosyalardan derlenir.

| Bölüm | Dosya |
|---|---|
| 1. Giriş | [01_giris.md](01_giris.md) |
| 2. Problem tanımı ve amaç | [02_problem_tanimi.md](02_problem_tanimi.md) |
| 3. Seçilen konum ve yol ağı | [03_konum.md](03_konum.md) |
| 4. Veri ve senaryo hazırlama | [04_senaryolar.md](04_senaryolar.md) |
| 5. Deneysel tasarım | [05_deneysel_tasarim.md](05_deneysel_tasarim.md) |
| 6. Eşik tabanlı kontrol mantığı | [06_esik_mantigi.md](06_esik_mantigi.md) |
| 7. Sistem mimarisi ve akış işleme | [07_mimari.md](07_mimari.md) |
| 8. Sonuçlar ve değerlendirme | [08_sonuclar.md](08_sonuclar.md) |
| 9. Sonuç | [09_sonuc.md](09_sonuc.md) |
| Kaynaklar | [10_kaynaklar.md](10_kaynaklar.md) |

Bölümlerdeki sayılar repodaki betiklerden ve `results/` altındaki çıktılardan alınmıştır. Görseller ilgili klasörlere göreli bağlantıyla eklenir.

## Rapor ve sunumun üretilmesi

Rapor ve sunum bu klasördeki dosyalardan tek komutla üretilir:

```bash
pip install -r report/requirements.txt
python report/build.py
```

| Kaynak | Çıktı |
|---|---|
| `NN_*.md` bölüm dosyaları, `figures/` | `build/rapor.docx` (içindekiler tablosuyla) ve `build/rapor.md` |
| `sunum.pptx` | `build/sunum.pptx` |

- Bölümlerdeki Mermaid diyagramları `figures/<bölüm>_diagramN.png` olarak çizilir. Görsel varsa yeniden çizilmez, diyagram değişirse ilgili PNG silinir. Çizim için Node.js (`npx`) ve Chrome gerekir.
- Sunumdaki "Deney sonuçları" tablosu ve "Sistem performansı" slaytı `results/analysis/` altındaki çıktılardan doldurulur. Slaytların metni ve tasarımı `sunum.pptx` üzerinde düzenlenir, sayılar elle yazılmaz.
- `build/` klasörü depoya eklenmez.
