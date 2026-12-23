# Kaynaklar

## Harita ve veri

1. OpenStreetMap contributors. OpenStreetMap. https://www.openstreetmap.org. Harita verisi Open Database License (ODbL) ile lisanslıdır. Erişim: Kasım 2026.
2. OpenStreetMap API v0.6. https://wiki.openstreetmap.org/wiki/API_v0.6. Kullanılan alan: 40.7600–40.7700 K enlem, 29.9510–29.9650 D boylam.

Trafik talebi gerçek sayımlardan değil, Bölüm 4'te açıklanan senaryo dosyalarından üretilmiştir.

## Simülasyon

3. Lopez, P. A., Behrisch, M., Bieker-Walz, L., Erdmann, J., Flötteröd, Y.-P., Hilbrich, R., Lücken, L., Rummel, J., Wagner, P. ve Wießner, E. (2018). Microscopic Traffic Simulation using SUMO. *21st IEEE International Conference on Intelligent Transportation Systems (ITSC)*, 2575–2582.
4. Eclipse SUMO 1.28.0 (`eclipse-sumo`, `traci`, `sumolib`). https://eclipse.dev/sumo

## Akış işleme ve depolama

5. Apache Kafka 3.9.1 (KRaft modu). https://kafka.apache.org
6. Apache Spark 3.5.3, Structured Streaming ve `spark-sql-kafka-0-10_2.12` bağlayıcısı. https://spark.apache.org
7. Zaharia, M. vd. (2016). Apache Spark: A Unified Engine for Big Data Processing. *Communications of the ACM*, 59(11), 56–65.
8. Armbrust, M. vd. (2018). Structured Streaming: A Declarative API for Real-Time Applications in Apache Spark. *Proceedings of the 2018 International Conference on Management of Data (SIGMOD)*, 601–613.
9. ClickHouse 24.8. https://clickhouse.com
10. Grafana 11.2.0 ve ClickHouse veri kaynağı eklentisi 4.4.0. https://grafana.com
11. Kafka UI 0.7.2 (provectuslabs/kafka-ui). https://github.com/provectus/kafka-ui
12. Docker Engine ve Docker Compose. https://docs.docker.com

## Python kütüphaneleri

| Kütüphane | Sürüm | Kullanıldığı yer |
|---|---|---|
| confluent-kafka | 2.6.1 | Sim Runner, Karar Servisi, akış araçları |
| PySpark | 3.5.3 | Spark akış işi |
| PyYAML | 6.0.2 | Eşik ve sinyal planı dosyalarının okunması |
| python-dotenv | 1.0.1 | `.env` parametrelerinin okunması |
| docker (Docker SDK for Python) | 7.1.0 | Kaynak kullanımı ölçümü |
| pandas | 2.2.3 | Deney analizi |
| matplotlib | 3.9.2, 3.11.2 | Sonuç grafikleri, ağ haritası |
| pytest | 8.3.4 | Karar servisi testleri |
| pypandoc, python-pptx | 1.13+, 1.0+ | Rapor ve sunum üretimi |

