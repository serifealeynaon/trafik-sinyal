# Veri Sözleşmesi

Servisler birbirini doğrudan çağırmaz, yalnızca Kafka topic'leri üzerinden haberleşir.
Bu dosya topic adlarını, mesaj alanlarını ve bağlantı adreslerini tanımlar.
Değişiklik yalnızca iki taraf da onaylayarak PR ile yapılır.

## Genel kurallar

- Mesaj formatı: JSON (UTF-8), tek mesaj = tek JSON nesnesi.
- Mesaj anahtarı (key): `junction_id`. Aynı kavşağın mesajları aynı partition'a düşer, sıra korunur.
- Zaman damgaları: epoch milisaniye, UTC, tam sayı (`*_ts_ms`).
- Simülasyon zamanı: `sim_time`, saniye, ondalıklı sayı.
- Alan adları `snake_case`. Yeni alan eklemek geriye uyumludur, alan silmek veya adını değiştirmek değildir.
- Topic adları kodda sabit yazılmaz, `.env` içindeki değişkenlerden okunur.

## Kafka bağlantı adresleri

| Nereden bağlanılıyor | Adres | `.env` değişkeni |
|---|---|---|
| Docker içindeki servisler | `kafka:9092` | `KAFKA_INTERNAL_BOOTSTRAP` |
| Bilgisayardaki Python script'leri | `localhost:9094` | `KAFKA_EXTERNAL_PORT` |

## Topic'ler

| Topic | `.env` değişkeni | Üreten | Tüketen |
|---|---|---|---|
| `traffic.raw` | `TOPIC_TRAFFIC_RAW` | Sim Runner | Spark, ClickHouse |
| `traffic.indicators` | `TOPIC_TRAFFIC_INDICATORS` | Spark | Karar Servisi, ClickHouse |
| `signal.commands` | `TOPIC_SIGNAL_COMMANDS` | Karar Servisi | Sim Runner, ClickHouse |
| `signal.applied` | `TOPIC_SIGNAL_APPLIED` | Sim Runner | ClickHouse |

## traffic.raw

Sim Runner her simülasyon adımında (1 sim-saniye) her sinyalize kavşak için bir mesaj üretir.

| Alan | Tip | Açıklama |
|---|---|---|
| `run_id` | string | Koşu kimliği, örn. `s2_yogun-adaptive-seed1-20261206T1400` |
| `scenario` | string | `s1_normal`, `s2_yogun`, `s3_bozulma` |
| `control_mode` | string | `fixed` veya `adaptive` |
| `seed` | int | Rastgele tohum |
| `sim_time` | float | Simülasyon zamanı (sn) |
| `event_ts_ms` | int64 | Mesajın üretildiği gerçek zaman |
| `junction_id` | string | Kısa kavşak adı (`J1`, `J2`, `J3`). SUMO TLS id eşlemesi `sim/config/junctions.json` içindedir |
| `queue_len` | int | Kavşağa gelen şeritlerde duran araç sayısı (hız < 0.1 m/s) |
| `vehicle_count` | int | Kavşağa gelen şeritlerdeki toplam araç sayısı |
| `mean_speed` | float | Gelen şeritlerdeki ortalama hız (m/s) |
| `waiting_time_sum` | float | Gelen şeritlerdeki araçların toplam bekleme süresi (sn) |
| `occupancy` | float | Gelen şeritlerin ortalama doluluğu (%, 0-100) |
| `current_plan` | string | O anda aktif sinyal planı (`signal_plans.yaml` içindeki id) |

```json
{"run_id": "s2_yogun-adaptive-seed1-20261206T1400", "scenario": "s2_yogun", "control_mode": "adaptive", "seed": 1, "sim_time": 312.0, "event_ts_ms": 1796551200123, "junction_id": "J1", "queue_len": 9, "vehicle_count": 17, "mean_speed": 3.42, "waiting_time_sum": 118.0, "occupancy": 38.5, "current_plan": "A"}
```

## traffic.indicators

Spark, `traffic.raw` mesajlarını `event_ts_ms` üzerinden 10 saniyelik tumbling pencerelerde,
`run_id` ve `junction_id` bazında gruplayarak üretir. Pencere süresi ve watermark `.env` içindedir
(`WINDOW_SECONDS`, `WATERMARK_SECONDS`). Spark karar vermez.

| Alan | Tip | Açıklama |
|---|---|---|
| `run_id` | string | |
| `junction_id` | string | |
| `window_start` | int64 | Pencere başlangıcı (epoch ms) |
| `window_end` | int64 | Pencere bitişi (epoch ms) |
| `avg_queue` | float | Penceredeki `queue_len` ortalaması |
| `avg_wait` | float | Penceredeki `waiting_time_sum` ortalaması (sn) |
| `avg_speed` | float | Penceredeki `mean_speed` ortalaması (m/s) |
| `avg_occupancy` | float | Penceredeki `occupancy` ortalaması (%) |
| `record_count` | int | Penceredeki kayıt sayısı |
| `min_event_ts_ms` | int64 | Penceredeki en eski kaydın `event_ts_ms` değeri |
| `max_event_ts_ms` | int64 | Penceredeki en yeni kaydın `event_ts_ms` değeri |
| `spark_out_ts_ms` | int64 | Spark'ın sonucu yazdığı an |

## signal.commands

Karar Servisi yalnızca plan değişikliği gerektiğinde komut üretir.

| Alan | Tip | Açıklama |
|---|---|---|
| `command_id` | string | Komut kimliği (UUID) |
| `run_id` | string | |
| `junction_id` | string | |
| `plan_id` | string | Uygulanacak plan (`signal_plans.yaml` içindeki id) |
| `level` | string | `LOW`, `MID`, `HIGH` |
| `reason` | string | Kısa gerekçe, örn. `avg_queue>12 for 3 windows` |
| `source_window_end` | int64 | Kararı tetikleyen pencerenin `window_end` değeri |
| `source_event_ts_ms` | int64 | Kararı tetikleyen pencerenin `min_event_ts_ms` değeri |
| `decision_ts_ms` | int64 | Kararın verildiği an |

## signal.applied

Sim Runner, komutu TraCI ile uyguladıktan sonra üretir. `control_mode=fixed` koşularında
komutlar uygulanmaz ve bu topic'e mesaj yazılmaz.

| Alan | Tip | Açıklama |
|---|---|---|
| `command_id` | string | Uygulanan komutun kimliği |
| `run_id` | string | |
| `junction_id` | string | |
| `plan_id` | string | Uygulanan plan |
| `source_event_ts_ms` | int64 | Komuttan aynen kopyalanır |
| `sim_time` | float | Uygulandığı simülasyon zamanı (sn) |
| `applied_ts_ms` | int64 | Planın SUMO'da uygulandığı an |

## Uçtan uca gecikme

```
gecikme_ms = applied_ts_ms - source_event_ts_ms
```

`source_event_ts_ms`, kararı tetikleyen penceredeki en eski ham kaydın üretim zamanıdır.
Böylece gecikme, verinin SUMO'dan çıkışından planın SUMO'da uygulanmasına kadar geçen
süreyi kapsar. Ara adımlar ayrıca ölçülebilir:

| Adım | Hesap |
|---|---|
| Spark işleme | `spark_out_ts_ms - max_event_ts_ms` |
| Karar | `decision_ts_ms - spark_out_ts_ms` |
| Uygulama | `applied_ts_ms - decision_ts_ms` |

## Trafik performans metrikleri

Deney sonuçları (bekleme, seyahat süresi, duruş sayısı, throughput) Kafka verisinden değil,
SUMO çıktı dosyalarından (`tripinfo`, `summary`, `queue`) hesaplanır. Kafka verisi gerçek
zamanlı kontrol ve dashboard içindir.
