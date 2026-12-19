# Gerçek Zamanlı Büyük Veri Tabanlı Adaptif Trafik Sinyal Kontrol Sistemi

Gerçek bir kentsel yol ağında (OpenStreetMap → SUMO) en az üç bağlantılı sinyalize kavşağın trafik verisini gerçek zamanlı işleyip sinyal planını eşik tabanlı olarak uyarlayan prototip sistem.

## Mimari

```mermaid
flowchart LR
    SUMO[SUMO + TraCI<br/>Sim Runner] -- traffic.raw --> K[(Apache Kafka)]
    K -- traffic.raw --> SP[Spark Structured Streaming]
    SP -- traffic.indicators --> K
    K -- traffic.indicators --> DS[Karar Servisi]
    DS -- signal.commands --> K
    K -- signal.commands --> SUMO
    SUMO -- signal.applied --> K
    K -- tüm topic'ler --> CH[(ClickHouse)]
    CH --> G[Grafana]
```

Servisler birbirini doğrudan çağırmaz, yalnızca Kafka üzerinden haberleşir. Spark yalnızca gösterge üretir, karar ayrı serviste verilir.

## Dizin yapısı

| Dizin | İçerik |
|---|---|
| `sim/` | SUMO ağı, senaryolar, TraCI runner |
| `control/` | Eşik tabanlı karar servisi |
| `stream/` | Spark Structured Streaming işi |
| `infra/` | Kafka, ClickHouse, Grafana |
| `experiments/` | Deney otomasyonu ve analiz |
| `report/` | Proje raporu |

## Gereksinimler

- Docker (Compose v2.20+)
- Python 3.12 (yalnızca yerel geliştirme ve analiz için)

## Çalıştırma

```bash
cp .env.example .env
docker compose up -d
docker compose ps
```

İlk çalıştırmada imajlar indirildiği için birkaç dakika sürebilir. Servisler ayağa kalkınca:

| Servis | Adres | Not |
|---|---|---|
| Kafka (Docker içi) | `kafka:9092` | Container'lar bu adresi kullanır |
| Kafka (bilgisayardan) | `localhost:9094` | Yerel Python script'leri bu adresi kullanır |
| Kafka UI | http://localhost:8080 | Topic ve mesajları görmek için |
| Spark UI | http://localhost:4040 | Çalışan streaming işinin durumu |
| ClickHouse | http://localhost:8123 | Kullanıcı/şifre `.env` içinde |
| Grafana | http://localhost:3000 | Kullanıcı/şifre `.env` içinde, ClickHouse veri kaynağı hazır gelir |

Kafka topic'leri (`traffic.raw`, `traffic.indicators`, `signal.commands`, `signal.applied`) `kafka-init` servisi tarafından otomatik oluşturulur.

### Altyapı testi

```bash
python -m venv .venv
.venv/Scripts/activate            # Mac/Linux: source .venv/bin/activate
pip install -r stream/tools/requirements.txt
python stream/tools/kafka_smoke_test.py
```

Çıktıda `Kafka testi BAŞARILI` görünmelidir.

### Sahte veri üreticisi

SUMO bağlanmadan önce veri hattını denemek için `traffic.raw` topic'ine 3 kavşaklı (`J1`, `J2`, `J3`) sentetik veri gönderir. Mesaj formatı [CONTRACTS.md](CONTRACTS.md) ile aynıdır.

```bash
python stream/tools/fake_producer.py --scenario s2_yogun --duration 600 --speed 5
```

| Parametre | Varsayılan | Açıklama |
|---|---|---|
| `--scenario` | `.env` → `SCENARIO` | `s1_normal`, `s2_yogun`, `s3_bozulma` |
| `--control-mode` | `.env` → `CONTROL_MODE` | `fixed` veya `adaptive` |
| `--seed` | `.env` → `SEED` | Aynı tohum aynı veriyi üretir |
| `--duration` | `600` | Üretilecek simülasyon süresi (sn) |
| `--speed` | `1` | Hız çarpanı, `5` → 1 sim-saniye 0,2 gerçek saniyede |
| `--run-id` | otomatik | Koşu kimliği |

Mesajlar Kafka UI'da (http://localhost:8080) `traffic.raw` topic'inde görülebilir.

### Spark gösterge işi

`spark` servisi `docker compose up` ile otomatik başlar. `traffic.raw` mesajlarını `event_ts_ms` zamanına göre 10 saniyelik pencerelerde, koşu (`run_id`) ve kavşak (`junction_id`) bazında gruplar ve sonuçları `traffic.indicators` topic'ine yazar. Spark yalnızca gösterge hesaplar, karar vermez.

| Gösterge | Hesap |
|---|---|
| `avg_queue` | Penceredeki ortalama kuyruk uzunluğu |
| `avg_wait` | Ortalama toplam bekleme süresi (sn) |
| `avg_speed` | Ortalama hız (m/s) |
| `avg_occupancy` | Ortalama şerit doluluğu (%) |
| `record_count` | Penceredeki kayıt sayısı |

Ayarlar `.env` içindedir:

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `WINDOW_SECONDS` | `10` | Pencere süresi |
| `WATERMARK_SECONDS` | `5` | Geç gelen veri için bekleme payı |
| `SPARK_TRIGGER_SECONDS` | `2` | Mikro-batch aralığı |
| `SPARK_STARTING_OFFSETS` | `latest` | `earliest` verilirse topic'teki eski veriler de işlenir |

Bir pencerenin sonucu, pencere bittikten sonra watermark süresi kadar yeni veri geldiğinde yazılır. Bu yüzden veri akışı durduğunda son pencere, yeni veri gelene kadar bekler.

Hızlı deneme:

```bash
python stream/tools/fake_producer.py --scenario s3_bozulma --duration 120 --speed 2
docker exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic traffic.indicators --from-beginning
```

### ClickHouse tabloları

Kafka topic'leri ClickHouse'a otomatik aktarılır. Her topic için bir Kafka engine tablosu mesajları okur, bir materialized view bunları kalıcı tabloya yazar. Tablolar ClickHouse ilk kez başlatılırken `infra/clickhouse/` altındaki script'lerle oluşturulur.

| Tablo | Kaynak topic | İçerik |
|---|---|---|
| `traffic_raw` | `traffic.raw` | Her sim-saniye, her kavşak için ham ölçüm |
| `traffic_indicators` | `traffic.indicators` | Spark'ın 10 sn'lik pencere göstergeleri |
| `signal_commands` | `signal.commands` | Karar servisinin plan değişikliği komutları |
| `signal_applied` | `signal.applied` | SUMO'da uygulanan komutlar |
| `v_latency` | (view) | Komut başına uçtan uca ve adım adım gecikme |

`v_latency` sütunları:

| Sütun | Hesap |
|---|---|
| `e2e_latency_ms` | `applied_ts_ms - source_event_ts_ms` |
| `spark_latency_ms` | `spark_out_ts_ms - max_event_ts_ms` |
| `decision_latency_ms` | `decision_ts_ms - spark_out_ts_ms` |
| `apply_latency_ms` | `applied_ts_ms - decision_ts_ms` |

Örnek sorgu:

```bash
docker exec clickhouse clickhouse-client --user traffic --password change_me --database traffic   --query "SELECT junction_id, count(), avg(queue_len) FROM traffic_raw GROUP BY junction_id"
```

Tablo tanımları değiştiğinde script'lerin yeniden çalışması için ClickHouse verisinin silinmesi gerekir: `docker compose down -v`.

### Grafana dashboard

http://localhost:3000 → **Dashboards → Trafik → Adaptif Trafik Sinyal Kontrolü**. Dashboard `infra/grafana/dashboards/trafik.json` dosyasından otomatik yüklenir ve 5 saniyede bir yenilenir. Üstteki **Koşu** ve **Kavşak** seçicileriyle görüntülenen veri filtrelenir.

| Bölüm | Paneller |
|---|---|
| Trafik durumu | Son 10 sn ortalama kuyruk, hız, bekleme, doluluk; simülasyon zamanı; aktif plan; kavşak bazında kuyruk (ham ve Spark penceresi), bekleme, hız ve doluluk grafikleri |
| Sinyal kontrolü ve gecikme | Komut ve uygulanan komut sayısı; uçtan uca gecikme (ortalama, p95); Spark ve karar + uygulama gecikmesi; gecikme adımları grafiği; son 20 komut tablosu |
| Sistem metrikleri | `traffic.raw` mesaj hızı, Kafka → ClickHouse aktarım gecikmesi, Spark işleme gecikmesi |

Uygulanan her plan değişikliği zaman grafiklerinde mor dikey çizgiyle işaretlenir; çizginin üzerine gelince kavşak ve yeni plan görünür. İşaretler üstteki **Plan değişikliği** düğmesiyle kapatılabilir.

Paneller boş görünüyorsa veri gelmiyordur: sahte veri üreticisini çalıştırıp Koşu seçicisinden en yeni koşuyu seçin.

### Sistem metrikleri

`system-metrics` servisi Docker API üzerinden projedeki tüm container'ların (simülasyon çalışırken `sim-runner` dahil) CPU, bellek ve ağ kullanımını ölçer ve ClickHouse'taki `system_metrics` tablosuna yazar. Ölçüm aralığı `.env` içindeki `METRICS_INTERVAL_SECONDS` ile ayarlanır (varsayılan 5 sn). Kayıtlar 14 gün saklanır.

| Sütun | Açıklama |
|---|---|
| `service` | Compose servis adı |
| `cpu_percent` | CPU kullanımı; 100 bir çekirdeğin tamamıdır, çok çekirdekte 100'ü geçebilir |
| `mem_bytes`, `mem_percent` | Önbellek hariç bellek kullanımı ve sınıra oranı |
| `net_rx_bytes`, `net_tx_bytes` | Container açıldığından beri alınan ve gönderilen toplam bayt |

Grafana dashboard'undaki **Kaynak kullanımı** bölümü bu tabloyu servis bazında gösterir. Örnek sorgu:

```bash
docker exec clickhouse clickhouse-client --user traffic --password change_me --database traffic   --query "SELECT service, avg(cpu_percent), formatReadableSize(avg(mem_bytes)) FROM system_metrics GROUP BY service"
```

### Simülasyon

SUMO runner (`sim-runner`) `sim` profilindedir. `docker compose up` ile başlamaz, altyapı ayaktayken ayrıca çalıştırılır. Runner İzmit ağını headless SUMO ile koşturur ve her sim-saniyede `J1`, `J2`, `J3` kavşakları için `traffic.raw` topic'ine mesaj gönderir.

```bash
docker compose --profile sim run --rm sim-runner python sim/runner.py --scenario s2_yogun --speed 5
```

| Parametre | Varsayılan | Açıklama |
|---|---|---|
| `--scenario` | `.env` → `SCENARIO` | `s1_normal`, `s2_yogun`, `s3_bozulma` |
| `--control` | `.env` → `CONTROL_MODE` | `fixed` veya `adaptive` |
| `--seed` | `.env` → `SEED` | Rastgele tohum |
| `--end` | `3600` | En uzun simülasyon süresi (sn) |
| `--speed` | `.env` → `SIM_SPEED` | Gerçek zamana göre hız çarpanı, `0` beklemesiz |
| `--sink` | `kafka` | `stdout` verilirse mesajlar ekrana yazılır |
| `--output-dir` | yok | Verilirse SUMO `tripinfo.xml`, `summary.xml` ve koşu bilgisi `run.json` bu klasöre yazılır |

Koşu, ağdaki tüm araçlar yolculuğunu bitirdiğinde (`getMinExpectedNumber() == 0`) veya `--end` süresine ulaşıldığında durur. Sabit zamanlı baseline koşuları da aynı kuralla biter, böylece iki kontrol modu aynı araç kümesi üzerinden karşılaştırılır.

Spark pencereleri gerçek saate göre kurulur. `--speed 5` ile 10 saniyelik bir pencere 50 sim-saniyeyi kapsar.

`--control adaptive` ile runner `signal.commands` topic'ini dinler, kendi `run_id` değerine ait komutları TraCI ile uygular ve her uygulamayı `signal.applied` topic'ine yazar. `fixed` modda komutlar dinlenmez, ağdaki orijinal sinyal programı değişmeden çalışır. Adaptif koşularda pencerelerin anlamlı kalması için hız 1–2 önerilir:

```bash
docker compose --profile sim run --rm sim-runner python sim/runner.py --scenario s2_yogun --control adaptive --speed 2
```

### Sinyal planları

Planlar `sim/config/signal_plans.yaml` içinde tanımlıdır. Her kavşakta iki yeşil faz vardır, planlar ana yöne ve yan yöne verilen yeşil süresini belirler. Sarı süresi tüm planlarda 6 sn'dir.

| Plan | Seviye | Ana yön / yan yön yeşil (J1, J3) | Ana yön / yan yön yeşil (J2) |
|---|---|---|---|
| `A` | `LOW` | 39 / 39 sn (90 sn çevrim) | 39 / 39 sn |
| `B` | `MID` | 54 / 24 sn (90 sn çevrim) | 45 / 33 sn |
| `C` | `HIGH` | 69 / 24 sn (105 sn çevrim) | 39 / 39 sn |

`A`, ağın sabit zamanlı programıyla aynıdır. Bir planın süreleri kavşak bazında `junctions` altında ayrıca tanımlanabilir. J2'de iki yön de yoğun trafikte doygunluğa ulaştığından ana yöne güçlü ağırlık zarar verir: ayar sonucunda (bkz. [Kontrol parametrelerinin ayarı](#kontrol-parametrelerinin-ayarı)) J2 için `B`'de hafif ağırlık (45 / 33), `C`'de dengeli bölüşüm en iyi sonucu vermiştir. Bu yüzden J2'ye `HIGH` komutu geldiğinde süreler `A` ile aynı kalır. Ana yön, kavşaktan geçen akışların hangi yeşil fazda toplandığına göre belirlenmiştir (`main_phase`: J1 ve J2'de faz 0, J3'te faz 2). Plan değişikliği faz ortasında yapılır: aktif faz korunur, kalan süresi yeni planın faz süresine göre ayarlanır. Böylece sarı faz atlanmaz.

### Karar servisi

`decision-service`, `docker compose up` ile başlar. `traffic.indicators` göstergelerini okur, her kavşağı `LOW`, `MID` veya `HIGH` olarak sınıflandırır ve seviye değiştiğinde `signal.commands` topic'ine komut yazar. Kurallar `control/config/thresholds.yaml` içindedir:

| Ayar | Değer | Anlamı |
|---|---|---|
| `metric` | `avg_queue` | Sınıflandırmada kullanılan gösterge |
| `levels.MID` | giriş 6, çıkış 4 | `avg_queue` 6 ve üstüyse `MID`, `MID`'den çıkmak için 4'ün altına inmeli |
| `levels.HIGH` | giriş 10, çıkış 7 | `avg_queue` 10 ve üstüyse `HIGH`, `HIGH`'tan çıkmak için 7'nin altına inmeli |
| `consecutive_windows` | 3 | Seviye değişikliği için art arda aynı yönde kaç pencere gerektiği |
| `min_control_interval_s` | 60 | Aynı kavşakta iki komut arasındaki en kısa süre (pencere zamanı) |
| `level_plans` | `LOW→A`, `MID→B`, `HIGH→C` | Seviyenin uygulayacağı plan |

Giriş ve çıkış eşiklerinin farklı olması (hysteresis), eşik çevresinde dalgalanan kuyruğun planı sürekli değiştirmesini önler. Ardışık sayılan pencereler arasında boşluk olursa sayaç sıfırlanır.

Karar servisini SUMO olmadan denemek için sahte gösterge üreticisi:

```bash
pip install -r control/requirements-dev.txt
python control/tools/fake_indicators.py --windows 50 --interval 0.5
docker compose logs -f decision-service
```

Sinyal planı ve karar kurallarının birim testleri:

```bash
python -m pytest
```

### Deney koşuları

`experiments/run_all.py` her koşunun SUMO çıktılarını `results/<senaryo>-<mod>-seed<n>/` klasörüne yazar. Sabit zamanlı baseline koşuları (3 senaryo × 3 seed):

```bash
docker compose --profile sim run --rm -v ./results:/app/results -v ./experiments:/app/experiments sim-runner python experiments/run_all.py
```

Adaptif koşular gerçek zamanlı hattın tamamını kullanır (Kafka → Spark → karar servisi → SUMO), bu yüzden önce `docker compose up -d` ile altyapı ayağa kaldırılır. Koşular gerçek saate bağlı olduğu için hız varsayılan olarak 2'dir:

```bash
python experiments/run_all.py --modes adaptive
```

| Parametre | Varsayılan | Açıklama |
|---|---|---|
| `--modes` | `fixed` | `fixed`, `adaptive` veya ikisi |
| `--scenarios` | üç senaryo | Çalıştırılacak senaryolar |
| `--seeds` | `1 2 3` | Rastgele tohumlar |
| `--speed` | `2` | Adaptif koşularda gerçek zamana göre hız |
| `--pause` | `15` | Adaptif koşular arasında bekleme (sn), önceki koşunun son pencereleri işlensin diye |
| `--skip-existing` | kapalı | Çıktısı hazır koşuları atlar, yarıda kalan seriye devam etmek için |

Adaptif koşuların klasöründe ayrıca `run.json` bulunur. Bu dosyadaki `run_id`, ClickHouse'taki gecikme kayıtlarını koşuyla eşleştirmek için kullanılır.

### Kontrol parametrelerinin ayarı

`experiments/tune_control.py`, plan sürelerini ve eşikleri Kafka ve Spark olmadan, SUMO içinde hızlıca değerlendirir. Gerçek hattaki davranış taklit edilir: göstergeler `WINDOW_SECONDS × hız` sim-saniyelik pencerelerde hesaplanır, kararlar karar servisinin kendi kodu (`DecisionPolicy`) ile verilir ve pencere sonundan `--delay × hız` sim-saniye sonra uygulanır. Ölçüt, sabit zamanlı kontrole göre ortalama zaman kaybındaki (`mean_time_loss_s`) yüzde değişimdir.

```bash
pip install -r sim/requirements.txt -r control/requirements.txt pandas==2.2.3
python experiments/tune_control.py plans        # kavşak bazında B ve C plan süreleri
python experiments/tune_control.py thresholds   # eşik, hysteresis ve ardışık pencere sayısı
```

Ayar, deneylerde kullanılan seed'lerden (1, 2, 3) bağımsız olsun diye varsayılan olarak 4, 5 ve 6 numaralı seed'lerle yapılır. Sonuçlar `results/tuning/` altına yazılır. Mevcut değerler bu ayarın sonucudur:

| Aşama | Sonuç |
|---|---|
| Plan süreleri | Tüm kavşaklarda ana yöne ağırlık veren başlangıç planları zaman kaybını ortalamada %24, S2'de %53 artırdı. J2'de `C` dengeli (39 / 39) yapılınca fark %−0,6'ya indi (S2'de %−1,9). J2'de `B` 45 / 33 yapılınca S3'te de etki oluştu: toplam %−0,8 (S2 %−1,8, S3 %−0,6). `C`'de J2'yi 69 / 24 bırakmak S2'de zaman kaybını %45 artırıyor |
| Eşikler | 52 aday içinde en iyisi mevcut ayarla aynı sonucu verdi (MID 6/4, HIGH 10/7–8, 3 pencere). MID eşiği 3–4'e indirildiğinde veya 2 ardışık pencere yeterli sayıldığında S1 ve S3'te gereksiz plan değişiklikleri zaman kaybını %4–5 artırdı. MID eşiği 8 olduğunda S2'de kazanç kalmadı |

Ardından metrikler ve grafikler için [Deney analizi](#deney-analizi) bölümündeki adımlar çalıştırılır.

### Deney analizi

Trafik performans metrikleri Kafka verisinden değil, deney koşularının SUMO çıktılarından (`results/<senaryo>-<mod>-seed<n>/tripinfo.xml`, `summary.xml`) hesaplanır.

Repoda her koşunun `tripinfo.xml` ve `run.json` dosyaları ile `results/` altındaki CSV özetleri tutulur. Koşu başına yaklaşık 1 MB olan `summary.xml` repoya alınmaz; duran araç metrikleri `metrics_runs.csv` içinde yer alır. Analizi sıfırdan üretmek için koşular `run_all.py` ile yeniden çalıştırılır.

```bash
pip install -r experiments/analysis/requirements.txt
python experiments/analysis/analyze.py
python experiments/analysis/plots.py
```

| Metrik | Kaynak | Açıklama |
|---|---|---|
| `mean_waiting_s` | tripinfo | Araç başına ortalama bekleme süresi |
| `mean_travel_s` | tripinfo | Ortalama seyahat süresi |
| `mean_time_loss_s` | tripinfo | Serbest akışa göre ortalama zaman kaybı |
| `mean_stops` | tripinfo | Araç başına duruş sayısı |
| `mean_speed_kmh` | tripinfo | Araç başına ortalama yolculuk hızı (rota uzunluğu / yolculuk süresi) |
| `throughput_vph` | tripinfo | Saatte yolculuğunu tamamlayan araç sayısı |
| `mean_halting`, `max_halting` | summary | Ağda duran araç sayısının ortalaması ve en yükseği |

Planlı durağı olan araçlar (S3'teki arıza aracı) hesaba katılmaz.

Çıktılar `results/analysis/` altına yazılır:

| Dosya | İçerik |
|---|---|
| `metrics_runs.csv` | Koşu bazında metrikler |
| `metrics_summary.csv` | Senaryo × kontrol modu bazında ortalama ve standart sapma |
| `comparison.csv` | Sabit zamanlıya göre adaptifin iyileşme yüzdesi (`improvement_pct`) |
| `figures/*.png` | Metrik sütun grafikleri ve duran araç zaman serisi |

İyileşme yüzdesi her metrikte artı değer adaptifin daha iyi olduğunu gösterecek şekilde hesaplanır:

- Düşük olması istenen metrikler (bekleme, seyahat süresi, zaman kaybı, duruş, duran araç): `(sabit − adaptif) / sabit × 100`
- Yüksek olması istenen metrikler (hız, throughput): `(adaptif − sabit) / sabit × 100`

### Gecikme ve kaynak analizi

Adaptif koşulardan sonra, servisler ayaktayken ClickHouse'taki ölçümlerden gecikme ve kaynak özeti çıkarılır:

```bash
python experiments/analysis/latency.py                     # results/ altındaki adaptif koşular
python experiments/analysis/latency.py --runs "s2_yogun-%"  # yalnızca S2
```

Desen verilmezse koşular `results/*-adaptive-*/run.json` dosyalarındaki `run_id` değerleriyle seçilir, böylece eski deneme koşuları sonuçlara karışmaz. `run.json` yoksa tüm adaptif koşular kullanılır.

| Çıktı | İçerik |
|---|---|
| `latency_summary.csv` | Uçtan uca gecikme ve adımları, tüm Spark pencereleri ve Kafka → ClickHouse aktarımı için ortalama, p50, p95, en yüksek |
| `latency_commands.csv` | Komut bazında gecikmeler |
| `resources_summary.csv` | Koşular süresince servis bazında ortalama ve en yüksek CPU/bellek |
| `figures/latency_breakdown.png` | Uçtan uca gecikmenin adımlara dağılımı |
| `figures/latency_distribution.png` | Adım bazında gecikme dağılımı |

Uçtan uca gecikmenin büyük kısmı tasarım gereğidir: kararı tetikleyen penceredeki ilk kayıt pencere süresi kadar (`WINDOW_SECONDS`) bekler, Spark pencereyi watermark (`WATERMARK_SECONDS`) dolunca ve bir sonraki tetiklemede (`SPARK_TRIGGER_SECONDS`) yazar.

Watermark tüm koşular için ortaktır. Bu yüzden bir koşunun son penceresi, ancak sonraki koşunun verisi geldiğinde kapanır. Koşu bittikten sonra yazılan bu pencereler Spark gecikmesi hesabına katılmaz.

### Akış hızı ve sürekliliği

Aynı koşular için saniyedeki kayıt sayısı ve akışta kopma olup olmadığı ClickHouse'taki kayıtlardan hesaplanır:

```bash
python experiments/analysis/stream_metrics.py
```

Sonuç `results/analysis/stream_summary.csv` dosyasına koşu bazında yazılır:

| Sütun | Açıklama |
|---|---|
| `records`, `records_per_s` | `traffic.raw` kayıt sayısı ve saniyedeki ortalaması |
| `missing_records`, `duplicate_records` | Beklenen simülasyon adımlarına göre eksik ve tekrar eden kayıtlar |
| `max_gap_ms` | Aynı kavşağın ardışık iki kaydı arasındaki en uzun süre |
| `windows_expected`, `windows_written` | Koşu bitmeden kapanması gereken ve Spark'ın yazdığı pencereler |
| `late_records` | Watermark'tan sonra geldiği için pencereye girmeyen kayıtlar |
| `continuity_pct`, `window_continuity_pct` | Alınan kayıtların ve yazılan pencerelerin beklenene oranı |

Kayıt hızı simülasyonun ürettiği yüktür (kavşak sayısı × simülasyon hızı), sistemin üst sınırı değildir.

### Rapor tabloları

Analiz betikleri çalıştırıldıktan sonra rapordaki tablolar sonuç dosyalarından üretilir:

```bash
python experiments/analysis/report_tables.py
```

`results/analysis/tables.md` dosyasına iyileşme özeti, senaryo bazında metrikler (ortalama ± standart sapma), uygulanan komut sayısı, gecikme, akış sürekliliği ve kaynak kullanımı tabloları yazılır. Sayılar ondalık virgülle, iyileşme yüzdeleri işaretli gösterilir. Gecikme, akış ve kaynak tabloları için önce `latency.py` ve `stream_metrics.py` çalıştırılmış olmalıdır, bu dosyalar yoksa ilgili tablolar atlanır.

### Durdurma

```bash
docker compose down        # servisleri durdurur, veriyi korur
docker compose down -v     # veriyi de siler (temiz başlangıç)
```

## Sorun giderme

| Belirti | Neden ve çözüm |
|---|---|
| `docker compose` komutları Docker'a bağlanamıyor | Docker Desktop çalışmıyordur. Açılıp `docker info` komutu hata vermeden çalışana kadar beklenir |
| Bir servis port çakışması nedeniyle açılmıyor | Port başka bir uygulamada kullanılıyordur. `.env` içindeki ilgili `*_PORT` değeri değiştirilir |
| `kafka-init` veya Kafka'ya bağlı servisler başlamıyor | İlk açılışta Kafka'nın sağlık kontrolünü geçmesi biraz sürer. `docker compose ps` ile Kafka'nın `healthy` olduğu görülene kadar beklenir, gerekirse `docker compose logs kafka` incelenir |
| Grafana panelleri boş | Seçili koşuya ait veri yoktur. Üstteki **Koşu** seçicisinden en yeni koşu seçilir veya sahte veri üreticisi çalıştırılır |
| Adaptif koşuda hiç komut uygulanmıyor | Trafik eşikleri aşmamış olabilir (S1'de beklenen durum). `docker compose logs decision-service` ile pencerelerin geldiği, `docker compose logs spark` ile Spark işinin çalıştığı kontrol edilir |
| Koşunun son penceresi ClickHouse'a geç yazılıyor | Watermark tüm koşular için ortaktır, son pencere sonraki koşunun verisi gelince kapanır. Kontrol kararlarını etkilemez, analiz betikleri bu pencereleri ayırır |
| ClickHouse tablo tanımı değişikliği uygulanmıyor | Tablo script'leri yalnızca ilk açılışta çalışır. `docker compose down -v` ile veri silinip servisler yeniden başlatılır |
| `docker compose down` "network in use" hatası veriyor | Ağa bağlı kalmış bir `sim-runner` container'ı vardır. `docker compose --profile sim down` kullanılır |
| Windows'ta Git Bash ile `-v ./results:/app/results` yanlış klasörü bağlıyor | Git Bash yolları dönüştürür. Komutun başına `MSYS_NO_PATHCONV=1` eklenir veya PowerShell kullanılır |
| Deney serisi yarıda kesildi (bilgisayar uyku moduna geçti vb.) | Aynı komut `--skip-existing` ile yeniden çalıştırılır. Tamamlanan koşular atlanır, yarım kalan koşu baştan yapılır. Adaptif koşular gerçek zamanlı olduğu için seri boyunca bilgisayarın uykuya geçmemesi gerekir |
| Analiz betikleri ClickHouse'a bağlanamıyor | `latency.py` ve `stream_metrics.py` servisler açıkken çalıştırılır. `.env` içindeki `CLICKHOUSE_HTTP_PORT` ve kullanıcı bilgileri kontrol edilir |

## Yapılandırma

Tüm servisler ayarlarını kök dizindeki `.env` dosyasından okur. Dosya `.env.example` kopyalanarak oluşturulur ve depoya eklenmez. Kodda sabit adres, şifre veya süre yoktur. Değer değiştirildikten sonra ilgili servis yeniden başlatılır (`docker compose up -d <servis>`).

| Değişken | Varsayılan | Kullanan | Açıklama |
|---|---|---|---|
| `COMPOSE_PROJECT_NAME` | `trafik-sinyal` | Compose, system-metrics | Container'ların bağlı olduğu proje adı |
| `KAFKA_INTERNAL_BOOTSTRAP` | `kafka:9092` | Tüm container'lar | Docker ağı içindeki Kafka adresi |
| `KAFKA_EXTERNAL_PORT` | `9094` | Yerel script'ler | Bilgisayardan Kafka'ya bağlanılan port |
| `KAFKA_UI_PORT` | `8080` | kafka-ui | Kafka UI portu |
| `TOPIC_TRAFFIC_RAW` | `traffic.raw` | runner, Spark, ClickHouse | Ham trafik ölçümleri |
| `TOPIC_TRAFFIC_INDICATORS` | `traffic.indicators` | Spark, karar servisi, ClickHouse | Pencere göstergeleri |
| `TOPIC_SIGNAL_COMMANDS` | `signal.commands` | karar servisi, runner, ClickHouse | Plan değişikliği komutları |
| `TOPIC_SIGNAL_APPLIED` | `signal.applied` | runner, ClickHouse | Uygulanan komutlar |
| `TOPIC_PARTITIONS` | `3` | kafka-init | Topic başına partition sayısı |
| `CLICKHOUSE_HTTP_PORT` | `8123` | ClickHouse, analiz | HTTP portu |
| `CLICKHOUSE_NATIVE_PORT` | `9000` | ClickHouse | Native protokol portu |
| `CLICKHOUSE_DB` | `traffic` | ClickHouse, Grafana, analiz | Veritabanı adı |
| `CLICKHOUSE_USER`, `CLICKHOUSE_PASSWORD` | `traffic`, `change_me` | ClickHouse, Grafana, analiz | Veritabanı kullanıcısı |
| `GRAFANA_PORT` | `3000` | Grafana | Arayüz portu |
| `GRAFANA_ADMIN_USER`, `GRAFANA_ADMIN_PASSWORD` | `admin`, `change_me` | Grafana | Yönetici hesabı |
| `METRICS_INTERVAL_SECONDS` | `5` | system-metrics | Container kaynak ölçüm aralığı |
| `WINDOW_SECONDS` | `10` | Spark | Gösterge penceresinin uzunluğu |
| `WATERMARK_SECONDS` | `5` | Spark | Geç gelen mesajlar için bekleme payı |
| `SPARK_TRIGGER_SECONDS` | `2` | Spark | Mikro-batch aralığı |
| `SPARK_STARTING_OFFSETS` | `latest` | Spark | İlk açılışta Kafka'dan okumaya başlanan konum |
| `SPARK_UI_PORT` | `4040` | Spark | Spark UI portu |
| `SPARK_CORES`, `SPARK_DRIVER_MEMORY` | `2`, `1g` | Spark | Spark'a ayrılan çekirdek ve bellek |
| `SCENARIO` | `s1_normal` | runner | Varsayılan senaryo |
| `CONTROL_MODE` | `fixed` | runner | `fixed` veya `adaptive` |
| `SEED` | `1` | runner | Varsayılan rastgele tohum |
| `SIM_SPEED` | `5` | runner | Gerçek zamana göre simülasyon hızı |

Karar eşikleri ve sinyal planları `.env` yerine kendi dosyalarındadır: `control/config/thresholds.yaml` ve `sim/config/signal_plans.yaml`.

## Kaynaklar

Harita verisi © OpenStreetMap contributors.
