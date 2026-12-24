# 7. Sistem Mimarisi ve Akış İşleme

## 7.1 Genel yapı

Sistem, her biri ayrı bir Docker container'ında çalışan yedi servisten oluşur. Servisler birbirini doğrudan çağırmaz. Tüm veri alışverişi Apache Kafka üzerindeki dört topic ile yapılır. Bu sayede bir servis durdurulup yeniden başlatıldığında diğerleri çalışmaya devam eder ve her servis bağımsız olarak geliştirilip test edilebilir.

```mermaid
flowchart LR
    subgraph SIM[Simülasyon]
        SUMO[SUMO + TraCI<br/>Sim Runner]
    end
    subgraph KAFKA[Apache Kafka]
        T1([traffic.raw])
        T2([traffic.indicators])
        T3([signal.commands])
        T4([signal.applied])
    end
    SP[Spark Structured Streaming<br/>10 sn pencere göstergeleri]
    DS[Karar Servisi<br/>eşik kuralları]
    CH[(ClickHouse)]
    G[Grafana]
    M[system-metrics]

    SUMO --> T1
    T1 --> SP
    SP --> T2
    T2 --> DS
    DS --> T3
    T3 --> SUMO
    SUMO --> T4
    T1 & T2 & T3 & T4 --> CH
    M --> CH
    CH --> G
```

*Şekil 7.1. Sistem bileşenleri ve topic'ler üzerinden veri akışı.*

| Servis | İmaj | Görevi |
|---|---|---|
| `sim-runner` | Python 3.12 + SUMO | Simülasyonu TraCI ile adım adım yürütür, ölçüm üretir, komutları uygular |
| `kafka` | `apache/kafka:3.9.1` (KRaft) | Servisler arasındaki tüm mesajları taşır |
| `spark` | Spark 3.5.3 | Ham ölçümlerden pencere göstergeleri hesaplar |
| `decision-service` | Python 3.12 | Göstergelere göre plan değişikliğine karar verir |
| `clickhouse` | `clickhouse/clickhouse-server:24.8` | Tüm topic'leri ve sistem metriklerini saklar |
| `grafana` | `grafana/grafana:11.2.0` | Canlı izleme paneli |
| `system-metrics` | Python 3.12 | Container'ların CPU, bellek ve ağ kullanımını ölçer |

Bunlara ek olarak `kafka-init` topic'leri açılışta oluşturur, `kafka-ui` ise geliştirme sırasında topic içeriğini görmek için kullanılır.

## 7.2 Kapalı kontrol döngüsü

Bir ölçümün plan değişikliğine dönüşmesi aşağıdaki sırayla gerçekleşir:

```mermaid
sequenceDiagram
    participant S as Sim Runner
    participant K as Kafka
    participant P as Spark
    participant D as Karar Servisi
    S->>K: traffic.raw (her sim-saniye, her kavşak)
    K->>P: ham ölçümler
    Note over P: 10 sn pencere kapanır<br/>(watermark 5 sn)
    P->>K: traffic.indicators
    K->>D: pencere göstergeleri
    Note over D: seviye, sayaç ve<br/>min. aralık kontrolü
    D->>K: signal.commands (yalnızca değişiklikte)
    K->>S: komut
    Note over S: plan TraCI ile uygulanır
    S->>K: signal.applied
```

*Şekil 7.2. Bir ölçümden plan değişikliğine kadar mesaj sırası.*

1. **Sim Runner** her simülasyon saniyesinde üç kavşağın her biri için kuyruk uzunluğu, araç sayısı, ortalama hız, toplam bekleme ve doluluk değerlerini `traffic.raw` topic'ine yazar. Mesaj anahtarı kavşak kimliğidir. Böylece aynı kavşağın mesajları aynı partition'a düşer ve sıraları korunur.
2. **Spark** bu mesajları okuyup her kavşak için 10 saniyelik pencerelerde ortalama değerleri hesaplar ve `traffic.indicators` topic'ine yazar. Spark karar vermez.
3. **Karar Servisi** her pencerede kavşağın yoğunluk seviyesini belirler (Bölüm 6). Plan değişmesi gerekiyorsa `signal.commands` topic'ine komut yazar.
4. **Sim Runner** her adımda komut topic'ini kontrol eder, kendi koşusuna ait komutları TraCI ile uygular ve sonucu `signal.applied` topic'ine bildirir.

Her mesaj koşu kimliğini (`run_id`) taşır. Sim Runner yalnızca kendi koşusunun komutlarını uygular, ClickHouse ve Grafana da veriyi bu kimliğe göre ayırır. Mesaj alanları ve topic'ler `CONTRACTS.md` dosyasında tanımlanmıştır.

| Topic | Üreten | Tüketen | Mesaj sıklığı |
|---|---|---|---|
| `traffic.raw` | Sim Runner | Spark, ClickHouse | Her sim-saniye × 3 kavşak |
| `traffic.indicators` | Spark | Karar Servisi, ClickHouse | Her 10 sn × 3 kavşak |
| `signal.commands` | Karar Servisi | Sim Runner, ClickHouse | Yalnızca plan değişikliğinde |
| `signal.applied` | Sim Runner | ClickHouse | Uygulanan her komutta |

Topic'ler 3 partition ile oluşturulur. Tek broker kullanıldığı için replikasyon faktörü 1'dir.

## 7.3 Spark ile akış işleme

Gösterge işi (`stream/spark/indicators_job.py`) Spark Structured Streaming ile yazılmıştır:

| Ayar | Değer | Açıklama |
|---|---|---|
| Zaman sütunu | `event_ts_ms` | Pencereler mesajın üretildiği ana göre oluşur, Spark'a ulaştığı ana göre değil |
| Pencere | 10 sn, örtüşmesiz (tumbling) | `run_id` ve `junction_id` bazında gruplanır |
| Watermark | 5 sn | Pencere, bitişinden 5 sn sonrasına kadar gelen geç kayıtları kabul eder |
| Çıkış modu | `append` | Her pencere yalnızca bir kez, kapandığında yazılır |
| Tetikleme | 2 sn | Mikro-batch aralığı |
| Checkpoint | Kalıcı volume | Spark yeniden başlatıldığında kaldığı offset'ten devam eder |

Her pencere için kuyruk, bekleme, hız ve doluluk ortalamalarının yanında penceredeki kayıt sayısı, en eski ve en yeni kaydın zaman damgası ve Spark'ın sonucu yazdığı an da üretilir. Bu zaman damgaları gecikmenin adım adım ölçülmesini sağlar (Bölüm 8).

`append` modu, her pencerenin tek ve kesin bir sonuç vermesini sağlar. Karar Servisi aynı pencere için birden fazla, değişen sonuç almaz. Bunun bedeli, pencerenin ancak watermark geçtikten sonra yazılmasıdır. Bu nedenle bir pencerenin ilk kaydı ile Spark çıktısı arasında en az pencere süresi kadar zaman geçer.

Watermark tüm koşular için ortak tutulur. Bir koşunun son penceresi, ancak sonraki koşunun verisi zamanı ilerlettiğinde kapanır. Bu pencereler koşu bittikten sonra yazıldığından kontrol kararlarını etkilemez ve gecikme analizinde ayrıca ele alınır.

## 7.4 Depolama ve izleme

ClickHouse her topic'i ayrı bir Kafka engine tablosuyla okur. Bir materialized view bu kayıtları kalıcı tabloya yazar ve yazıldığı anı (`ingest_time`) ekler. Bu yapı sayesinde ClickHouse'a veri aktarmak için ayrı bir servis gerekmez.

| Tablo | Motor | Not |
|---|---|---|
| `traffic_raw` | MergeTree | Ham ölçümler, `(run_id, junction_id, event_ts_ms)` sıralı |
| `traffic_indicators` | ReplacingMergeTree | Aynı pencere iki kez gelirse tek kayıt kalır |
| `signal_commands`, `signal_applied` | ReplacingMergeTree | `command_id` bazında tekil |
| `system_metrics` | MergeTree | 14 gün saklanır |
| `v_latency` | View | Komut başına uçtan uca ve adım gecikmeleri |

Grafana paneli ClickHouse'tan 5 saniyede bir okur. Koşu ve kavşak seçicileriyle filtrelenen panel dört bölümden oluşur:

- **Trafik durumu:** Kavşak bazında kuyruk, bekleme, hız ve doluluk, aktif plan
- **Sinyal kontrolü ve gecikme:** Komut sayıları, uçtan uca gecikme ve adımları, son komutlar
- **Sistem metrikleri:** Mesaj hızı, Kafka → ClickHouse ve Spark gecikmesi
- **Kaynak kullanımı:** Servis bazında CPU, bellek ve ağ

Uygulanan her plan değişikliği zaman grafiklerinde dikey bir işaretle gösterilir. Böylece bir plan değişikliğinin kuyruk üzerindeki etkisi aynı grafikte izlenebilir.

Şekil 7.3–7.5, S2 Yoğun senaryosunda adaptif bir koşu sürerken alınmış dashboard görüntüleridir. Koşu, depo boş bir klasöre klonlanıp README'deki adımlarla sıfırdan kurulan sistemde yapılmıştır.

![Grafana: trafik durumu](figures/07_grafana_trafik.png)

*Şekil 7.3. Trafik durumu bölümü. Mor kesikli çizgiler uygulanan plan değişiklikleridir.*

![Grafana: sinyal kontrolü ve gecikme](figures/07_grafana_kontrol.png)

*Şekil 7.4. Sinyal kontrolü ve gecikme bölümü. Her komutun uçtan uca gecikmesi ve son komutların gerekçeleri görülür.*

![Grafana: sistem metrikleri ve kaynak kullanımı](figures/07_grafana_sistem.png)

*Şekil 7.5. Sistem metrikleri ve kaynak kullanımı bölümleri.*

`system-metrics` servisi Docker API'sinden projedeki container'ların kaynak kullanımını 5 saniyede bir okur ve ClickHouse'a yazar.

## 7.5 Dağıtım ve yapılandırma

Projenin kaynak kodu ve kurulum adımları https://github.com/serifealeynaon/trafik-sinyal adresindeki depoda yer alır. Depo klonlanıp `.env.example` dosyası `.env` olarak kopyalandıktan sonra tüm sistem tek komutla başlatılır:

```
docker compose up -d
```

Kök dizindeki `compose.yaml`, altyapı (`infra/`), simülasyon (`sim/`) ve kontrol (`control/`) servislerini ayrı dosyalardan birleştirir. Servisler sağlık kontrolleriyle doğru sırada açılır: önce Kafka, sonra topic'ler, ardından Kafka'ya bağlanan diğer servisler. `sim-runner` ayrı bir profilde tanımlıdır ve yalnızca deney koşarken başlatılır.

Adresler, portlar, topic adları, pencere ve watermark süreleri, kullanıcı bilgileri ve kaynak sınırları kodda yazılı değildir. Hepsi `.env` dosyasından okunur. Kontrol eşikleri ve sinyal planları ise ayrı YAML dosyalarındadır. Bir parametreyi değiştirmek için kodu değil yalnızca bu dosyaları düzenlemek yeterlidir.

## 7.6 Tasarım kararları

| Karar | Gerekçe |
|---|---|
| Servisler arası iletişim yalnızca Kafka ile | Servisler birbirinden bağımsız çalışır ve tek tek değiştirilebilir. Her mesaj saklandığı için sonradan incelenebilir |
| Spark yalnızca gösterge hesaplar | Pencere hesabı ile karar mantığı ayrılır. Eşikler Spark işi yeniden başlatılmadan değiştirilebilir |
| Olay zamanına göre pencere | Gecikmeli gelen mesajlar doğru pencereye düşer. Sonuçlar Spark'ın o anki yüküne bağlı olmaz |
| `append` çıkış modu | Her pencere için tek ve kesin sonuç. Karar Servisi aynı pencereyi bir kez değerlendirir |
| Kavşak kimliği mesaj anahtarı | Aynı kavşağın mesajları sırayla işlenir |
| Komut yalnızca seviye değiştiğinde | Gereksiz mesaj ve plan değişikliği oluşmaz |
| Her mesajda zaman damgası | Uçtan uca gecikme ve her adımın gecikmesi doğrudan ölçülebilir |
| ClickHouse'a Kafka engine ile aktarım | Ek servis gerekmez. Deneylerde ortalama aktarım gecikmesi 0,5 sn ölçülmüştür |
| Trafik metrikleri SUMO çıktılarından | Kafka verisi gerçek zamanlı kontrol ve izleme içindir. Deney sonuçları her araç için kesin değer veren SUMO çıktılarından hesaplanır |
