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

### Durdurma

```bash
docker compose down        # servisleri durdurur, veriyi korur
docker compose down -v     # veriyi de siler (temiz başlangıç)
```

Ayrıntılı adımlar geliştirme ilerledikçe eklenecektir.

## Kaynaklar

Harita verisi © OpenStreetMap contributors.
