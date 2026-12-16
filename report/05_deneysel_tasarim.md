# 5. Deneysel Tasarım

## 5.1 Karşılaştırılan kontrol yöntemleri

| Yöntem | Açıklama |
|---|---|
| Sabit zamanlı (`fixed`) | Ağın orijinal programı değiştirilmeden kullanılır: her kavşakta 39 sn yeşil, 6 sn sarı, iki yön, 90 sn çevrim. Komut tüketilmez. |
| Adaptif (`adaptive`) | Sim Runner, Kafka, Spark ve Karar Servisi ile kapalı çevrim kontrol. Planlar `A`, `B`, `C` arasında eşik kurallarına göre değişir (bkz. Bölüm 6). |

İki yöntem aynı ağ, aynı rota dosyaları ve aynı seed'lerle çalıştırılır. Adaptif kontrolde trafik düşükken `A` planı kullanılır ve bu plan sabit programla birebir aynıdır. Bu nedenle iki yöntem arasındaki fark yalnızca kontrol kararlarından kaynaklanır.

## 5.2 Deney matrisi

| Etken | Düzeyler |
|---|---|
| Senaryo | S1 Normal, S2 Yoğun, S3 Bozulma |
| Kontrol yöntemi | Sabit zamanlı, adaptif |
| Seed | 1, 2, 3 |

Toplam 3 × 2 × 3 = **18 koşu** yapılmıştır. Her senaryo ve yöntem için üç seed'in ortalaması ve standart sapması raporlanır. Seed değiştiğinde araçların ağa giriş anları değişir, ortalama talep aynı kalır. Böylece sonuçların tek bir rastgele gerçekleşmeye bağlı olmadığı gösterilir.

Kontrol parametrelerinin ayarında 4, 5 ve 6 numaralı seed'ler kullanılmıştır (bkz. Bölüm 6.6). Deney seed'leri ayar sürecinde hiç kullanılmamıştır.

## 5.3 Koşu prosedürü

Koşular `experiments/run_all.py` ile otomatik yürütülür:

```
python experiments/run_all.py                    # 9 sabit zamanlı koşu
python experiments/run_all.py --modes adaptive   # 9 adaptif koşu
```

| Ayar | Değer | Gerekçe |
|---|---|---|
| Simülasyon adımı | 1 sn | Sim Runner her adımda ölçüm gönderir |
| Durma koşulu | Ağdaki tüm araçlar yolculuğunu bitirdiğinde, en geç 3600 sn | Talep 900 sn'de kesilir. Koşu, son aracın ağdan çıkmasıyla biter. S2'de bu yaklaşık 1300 sn sürer |
| Simülasyon hızı (adaptif) | 2 (1 sn gerçek zaman = 2 simülasyon sn) | Spark pencereleri gerçek zamana göre çalışır. Hız 2'de 10 sn'lik pencere 20 simülasyon saniyesine karşılık gelir ve bir çevrimin dörtte birinden kısadır |
| Simülasyon hızı (sabit) | Sınırsız | Sabit kontrolde komut tüketilmediği için hız sonucu değiştirmez |
| Koşular arası bekleme | 15 sn | Bir önceki koşunun son pencereleri işlenip yeni koşu başlamadan önce hattın boşalması için |

Her koşunun çıktısı `results/<senaryo>-<yöntem>-seed<n>/` klasörüne yazılır:

| Dosya | İçerik |
|---|---|
| `tripinfo.xml` | Her aracın yolculuk süresi, bekleme süresi, zaman kaybı ve duruş sayısı |
| `summary.xml` | Her simülasyon saniyesinde ağdaki ve duran araç sayısı |
| `run.json` | Koşu kimliği, senaryo, yöntem, seed, hız, simülasyon süresi, gerçek süre, uygulanan komut sayısı |

Her koşu benzersiz bir kimlik (`run_id`) taşır, örneğin `s2_yogun-adaptive-seed1-20261215T142900`. Kafka mesajları, ClickHouse kayıtları ve Grafana panelleri bu kimlikle ilişkilendirildiği için bir koşunun tüm verisi diğer koşulardan ayrılabilir.

## 5.4 Ölçülen metrikler

**Trafik performansı.** SUMO çıktılarından `experiments/analysis/analyze.py` ile hesaplanır. S3'teki arıza aracı, planlı durağı olduğundan hesaba katılmaz.

| Metrik | Kaynak | Yön |
|---|---|---|
| Ortalama bekleme süresi (sn) | `tripinfo` | Düşük daha iyi |
| Ortalama seyahat süresi (sn) | `tripinfo` | Düşük daha iyi |
| Ortalama zaman kaybı (sn) | `tripinfo` | Düşük daha iyi |
| Araç başına duruş sayısı | `tripinfo` | Düşük daha iyi |
| Ortalama yolculuk hızı (km/sa) | `tripinfo` | Yüksek daha iyi |
| Throughput (araç/sa) | `tripinfo` | Yüksek daha iyi |
| Ortalama ve en yüksek duran araç sayısı | `summary` | Düşük daha iyi |

Zaman kaybı, aracın serbest akış hızıyla gidebileceği süreye göre fazladan harcadığı süredir. Sinyal kontrolünün etkisini hem duruşları hem yavaşlamaları kapsayarak en doğrudan yansıttığı için ana karşılaştırma ve ayar ölçütü olarak seçilmiştir.

Sonuçlar sabit zamanlı kontrole göre iyileşme yüzdesi olarak verilir:

```
iyileşme (%) = (sabit − adaptif) / sabit × 100        (düşük olanın iyi olduğu metrikler)
iyileşme (%) = (adaptif − sabit) / sabit × 100        (yüksek olanın iyi olduğu metrikler)
```

**Sistem performansı.** Adaptif koşularda ClickHouse'a yazılan zaman damgalarından `experiments/analysis/latency.py` ve `stream_metrics.py` ile hesaplanır:

| Metrik | Tanım |
|---|---|
| Uçtan uca gecikme | Komutu tetikleyen penceredeki en eski ham kaydın üretimi ile komutun simülasyonda uygulanması arası süre |
| Aşama gecikmeleri | Pencerenin kapanmasını bekleme, Spark işleme, karar ve komutun SUMO'da uygulanma süreleri |
| Akış sürekliliği | Beklenen ve alınan ham kayıt ile yazılan pencere oranı, geç kalan kayıt sayısı |
| Kaynak kullanımı | Servislerin CPU ve bellek kullanımı |

Gecikme ortalama, medyan ve p95 değerleriyle raporlanır.

## 5.5 Geçerlilik ve sınırlılıklar

- Talep sentetiktir ve gerçek sayımla kalibre edilmemiştir. Sonuçlar mutlak değer olarak değil, aynı koşullar altında iki yöntemin farkı olarak yorumlanmalıdır.
- Adaptif koşular gerçek zamanlı çalıştığından bilgisayarın o anki yükü kararların uygulandığı simülasyon anını birkaç saniye kaydırabilir. Bu etki koşular arasında rastgele dağılır ve seed tekrarıyla birlikte ortalamaya yansır. Bellek yetersizliğinde ise gecikme çok büyür ve komutlar hiç uygulanmayabilir. Bu durum 7,8 GB belleğe sahip bir bilgisayarda gözlenmiştir. Bu nedenle adaptif koşuların geçerliliği, `run.json` içindeki uygulanan komut sayısı ve gecikme ölçümleriyle kontrol edilmelidir.
- Üç seed, istatistiksel anlamlılık testi için sınırlı bir örneklemdir. Bu nedenle farklar standart sapmayla birlikte verilmiş, seed'ler arasında yönü değişen farklar "belirgin değil" olarak yorumlanmıştır.
- Eşik ve planlar tek bir koridor için ayarlanmıştır. Farklı ağlarda yeniden ayarlanmaları gerekir. Ayar aracı (`tune_control.py`) bunun için doğrudan kullanılabilir.
