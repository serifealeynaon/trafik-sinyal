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
```

Ayrıntılı adımlar geliştirme ilerledikçe eklenecektir.

## Kaynaklar

Harita verisi © OpenStreetMap contributors.
