# 8. Sonuçlar ve Değerlendirme

Bu bölümdeki tablolar `experiments/analysis/report_tables.py` ile `results/analysis/` altındaki çıktılardan üretilmiştir. Her değer üç seed'in ortalamasıdır. İyileşme yüzdesi Bölüm 5.4'teki formülle hesaplanmıştır: artı değer adaptif kontrolün, eksi değer sabit zamanlı kontrolün daha iyi olduğunu gösterir.

## 8.1 Trafik performansı

| Metrik | S1 Normal | S2 Yoğun | S3 Bozulma |
|---|---|---|---|
| Ortalama bekleme (sn) | 0,0 | +4,8 | -0,2 |
| Ortalama seyahat süresi (sn) | 0,0 | +1,5 | -0,1 |
| Ortalama zaman kaybı (sn) | 0,0 | +2,6 | -0,4 |
| Araç başına duruş | 0,0 | +2,6 | 0,0 |
| Ortalama yolculuk hızı (km/sa) | 0,0 | +0,6 | -0,2 |
| Throughput (araç/sa) | 0,0 | +0,1 | 0,0 |
| Ortalama duran araç | 0,0 | +4,6 | -0,1 |
| En yüksek duran araç | 0,0 | +4,9 | +3,2 |

*Tablo 8.1. Senaryo ve metrik bazında iyileşme yüzdesi (%).*

| Metrik | Sabit zamanlı | Adaptif | İyileşme (%) |
|---|---|---|---|
| Ortalama bekleme (sn) | 19,66 ± 1,44 | 19,66 ± 1,44 | 0,0 |
| Ortalama seyahat süresi (sn) | 133,25 ± 0,60 | 133,25 ± 0,60 | 0,0 |
| Ortalama zaman kaybı (sn) | 42,03 ± 1,54 | 42,03 ± 1,54 | 0,0 |
| Araç başına duruş | 0,79 ± 0,02 | 0,79 ± 0,02 | 0,0 |
| Ortalama yolculuk hızı (km/sa) | 52,04 ± 0,17 | 52,04 ± 0,17 | 0,0 |
| Throughput (araç/sa) | 993,31 ± 63,27 | 993,31 ± 63,27 | 0,0 |
| Ortalama duran araç | 5,42 ± 0,36 | 5,42 ± 0,36 | 0,0 |
| En yüksek duran araç | 24,00 ± 1,00 | 24,00 ± 1,00 | 0,0 |

*Tablo 8.2. S1 Normal senaryosunda metrikler (ortalama ± standart sapma).*

| Metrik | Sabit zamanlı | Adaptif | İyileşme (%) |
|---|---|---|---|
| Ortalama bekleme (sn) | 66,17 ± 6,64 | 63,02 ± 6,53 | +4,8 |
| Ortalama seyahat süresi (sn) | 213,56 ± 10,04 | 210,37 ± 8,66 | +1,5 |
| Ortalama zaman kaybı (sn) | 122,64 ± 10,37 | 119,45 ± 9,03 | +2,6 |
| Araç başına duruş | 2,33 ± 0,23 | 2,27 ± 0,18 | +2,6 |
| Ortalama yolculuk hızı (km/sa) | 37,45 ± 0,59 | 37,69 ± 0,74 | +0,6 |
| Throughput (araç/sa) | 2292,49 ± 66,12 | 2295,82 ± 60,98 | +0,1 |
| Ortalama duran araç | 42,05 ± 3,09 | 40,13 ± 3,32 | +4,6 |
| En yüksek duran araç | 102,67 ± 2,31 | 97,67 ± 4,73 | +4,9 |

*Tablo 8.3. S2 Yoğun senaryosunda metrikler (ortalama ± standart sapma).*

| Metrik | Sabit zamanlı | Adaptif | İyileşme (%) |
|---|---|---|---|
| Ortalama bekleme (sn) | 28,86 ± 2,09 | 28,91 ± 1,99 | -0,2 |
| Ortalama seyahat süresi (sn) | 143,99 ± 3,49 | 144,15 ± 3,16 | -0,1 |
| Ortalama zaman kaybı (sn) | 52,84 ± 2,74 | 53,04 ± 2,48 | -0,4 |
| Araç başına duruş | 0,89 ± 0,03 | 0,89 ± 0,03 | 0,0 |
| Ortalama yolculuk hızı (km/sa) | 49,33 ± 0,59 | 49,24 ± 0,47 | -0,2 |
| Throughput (araç/sa) | 997,76 ± 65,29 | 998,07 ± 65,18 | 0,0 |
| Ortalama duran araç | 8,26 ± 1,04 | 8,27 ± 1,03 | -0,1 |
| En yüksek duran araç | 31,67 ± 2,31 | 30,67 ± 4,04 | +3,2 |

*Tablo 8.4. S3 Bozulma senaryosunda metrikler (ortalama ± standart sapma).*

| Senaryo | Seed 1, 2, 3 | Ortalama |
|---|---|---|
| S1 Normal | 0, 0, 0 | 0,0 |
| S2 Yoğun | 4, 6, 6 | 5,3 |
| S3 Bozulma | 3, 2, 3 | 2,7 |

*Tablo 8.5. Adaptif koşularda SUMO'da uygulanan plan değişikliği sayısı.*

![Ortalama bekleme süresi](figures/mean_waiting_s.png)

*Şekil 8.1. Ortalama bekleme süresi (hata çubukları seed'ler arası standart sapma).*

![Ortalama zaman kaybı](figures/mean_time_loss_s.png)

*Şekil 8.2. Ortalama zaman kaybı.*

![Ortalama duran araç sayısı](figures/mean_halting.png)

*Şekil 8.3. Ağdaki ortalama duran araç sayısı.*

![Duran araç sayısının zamana göre değişimi](figures/halting_timeseries.png)

*Şekil 8.4. Ağdaki duran araç sayısının zamana göre değişimi (üç seed ortalaması, 30 sn hareketli ortalama).*

### 8.1.1 Trafik sonuçlarının yorumu

**S1 Normal.** Kuyruklar `MID` giriş eşiğine üç ardışık pencere boyunca ulaşmadığı için hiç komut üretilmemiştir. Sistem sabit programın aynısı olan `A` planında kalmış ve iki yöntemin sonuçları birebir aynı çıkmıştır. Adaptif kontrol ihtiyaç olmayan durumda trafiğe müdahale etmemektedir.

**S2 Yoğun.** Kazancın görüldüğü tek senaryodur. Zaman kaybı ve bekleme süresi üç seed'in hepsinde azalmıştır, ancak büyüklüğü seed'e göre belirgin biçimde değişir: zaman kaybındaki iyileşme seed 1, 2 ve 3 için sırasıyla %0,4, %1,3 ve %5,9'dur. Ortalama değer büyük ölçüde üçüncü seed'den gelmektedir ve iki yöntem arasındaki fark (3,2 sn) seed'ler arası standart sapmanın (yaklaşık 10 sn) altındadır. Bu nedenle sonuç, tutarlı yönde fakat küçük bir iyileşme olarak okunmalıdır.

Komutların kavşaklara dağılımı kazancın kaynağını gösterir. J1 hiç komut almamıştır. S2'deki 16 komutun 9'u J3'e, 7'si J2'ye gitmiştir. J2'de `C` planı `A` ile aynı süreleri verdiğinden J2 komutlarının yalnızca biri (`B`, seed 2) yeşil süreleri gerçekten değiştirmiştir. Seed 1 ve seed 3'teki iyileşme bu nedenle J3'teki plan değişikliklerinden kaynaklanmaktadır.

**S3 Bozulma.** Anlamlı bir fark yoktur. Bu senaryodaki 8 komutun tamamı J2'ye gitmiş, yalnızca 2'si (`B` planı, seed 1 ve 3) süreleri değiştirmiştir. Geri kalanlar `A` ile aynı süreleri veren `C` planı veya bu plandan `A`'ya dönüşlerdir. Seed 2'de iki komut uygulanmasına rağmen sonuç sabit zamanlı koşuyla aynıdır. Süre değişen iki koşunun birinde zaman kaybı %1,5 artmış, diğerinde %0,3 azalmıştır. Bu nedenle Tablo 8.5'teki komut sayısı, yapılan gerçek süre değişikliği sayısından büyüktür.

**Ayar sonuçlarıyla karşılaştırma.** Parametre ayarı (seed 4–6) zaman kaybında S2 için %1,8, S3 için %0,6 iyileşme öngörmüştü (Bölüm 6.7). Deney seed'lerinde S2'deki kazanç doğrulanmış (%2,6), S3'teki küçük kazanç ise tekrarlanmamıştır (%0,4 kötüleşme). Bu fark, yüzde birin altındaki etkilerin üç seed ile güvenilir biçimde ayırt edilemediğini göstermektedir.

## 8.2 Sistem performansı

Sistem performansı adaptif koşular sırasında ClickHouse'a yazılan zaman damgalarından ölçülmüştür. Ölçümler 9 adaptif koşuyu kapsar. Koşular 2 kat simülasyon hızında, Windows 11 üzerinde Docker Desktop ile tek bilgisayarda yapılmıştır.

### 8.2.1 Gecikme

Uçtan uca gecikme, kararı tetikleyen penceredeki en eski ham kaydın SUMO'dan çıkışı ile planın SUMO'da uygulanması arasındaki süredir. S1'de komut üretilmediği için gecikme S2 ve S3'teki 24 komut üzerinden hesaplanmıştır.

| Ölçüm | Adet | Ortalama (sn) | Medyan (sn) | p95 (sn) | En yüksek (sn) |
|---|---|---|---|---|---|
| Uçtan uca | 24 | 18,91 | 18,99 | 19,00 | 19,50 |
| Pencere bekleme | 24 | 9,54 | 9,50 | 9,99 | 10,00 |
| Spark işleme | 24 | 8,30 | 8,41 | 8,47 | 8,50 |
| Karar | 24 | 0,69 | 0,70 | 0,79 | 0,87 |
| SUMO'da uygulama | 24 | 0,37 | 0,35 | 0,43 | 0,82 |
| Spark işleme (tüm pencereler) | 1566 | 8,69 | 8,42 | 8,49 | 26,44 |
| Kafka → ClickHouse | 31005 | 0,53 | 0,53 | 0,99 | 2,12 |

*Tablo 8.6. Gecikme ölçümleri. İlk beş satır komut bazındadır. Son iki satır tüm Spark pencerelerini ve tüm ham kayıtları kapsar.*

![Uçtan uca gecikmenin adımlara dağılımı](figures/latency_breakdown.png)

*Şekil 8.5. Uçtan uca gecikmenin adımlara dağılımı.*

![Gecikme dağılımı](figures/latency_distribution.png)

*Şekil 8.6. Komut bazında gecikme dağılımı.*

Uçtan uca gecikme ortalama 18,9 sn'dir ve komutlar arasında çok az değişir (p95 ile ortalama arasındaki fark 0,1 sn). Gecikmenin yaklaşık %95'i pencere tasarımından kaynaklanır:

- **Pencere bekleme (9,5 sn):** Kararı tetikleyen penceredeki ilk kayıt, pencere kapanana kadar bekler. Bu süre pencere uzunluğuna (10 sn) eşittir.
- **Spark işleme (8,3 sn):** Spark, `append` modunda bir pencereyi ancak watermark pencere bitişini geçtikten sonra yazar. Watermark 5 sn olduğu için pencere bitişinden sonra en az 5 sn yeni kayıt gelmesi beklenir. Kalan süre, watermark'ın bir sonraki mikro-batch'te (2 sn) güncellenmesinden ve sonucun yazıldığı batch'in işlenmesinden oluşur.
- **Karar (0,7 sn)** ve **SUMO'da uygulama (0,4 sn):** Karar Servisi komutu milisaniyeler içinde üretir. Bu adımların süresi büyük ölçüde mesajın Kafka üzerinden taşınması ve Sim Runner'ın komutu bir sonraki simülasyon adımında okumasından kaynaklanır.

Gecikme pencere süresi ve watermark ile ayarlanabilir. Örneğin 5 sn pencere ve 2 sn watermark ile uçtan uca gecikmenin yaklaşık 10 sn'ye inmesi beklenir. Ancak daha kısa pencere daha gürültülü gösterge üretir. 2 kat hızda 19 sn'lik gecikme yaklaşık 38 simülasyon saniyesine, yani bir sinyal çevriminin (90 sn) yarısından azına karşılık gelir. Kontrol, 3 ardışık pencere ve 60 sn minimum aralık kuralıyla zaten dakika ölçeğinde karar verdiği için bu gecikme kabul edilebilir düzeydedir.

Spark'ın tüm pencereler için işleme gecikmesi (1566 pencere) komut bazındaki değerle aynıdır (medyan 8,4 sn, p95 8,5 sn). En yüksek değer (26,4 sn), bir koşunun son pencerelerinin sonraki koşunun verisi gelince kapanmasından kaynaklanır (Bölüm 7.3). Bu pencereler kontrol kararlarını etkilemez.

Kafka'dan ClickHouse'a aktarım gecikmesi ortalama 0,5 sn, p95 1,0 sn'dir. Bu değer, Kafka engine tablosunun 1 sn'lik yazma aralığıyla uyumludur. Grafana paneli 5 sn'de bir yenilendiği için izleme ekranındaki veri en fazla birkaç saniye geridedir.

### 8.2.2 Akış hızı ve sürekliliği

| Senaryo | Koşu | Kayıt | Kayıt/sn | Eksik | Tekrar | En uzun boşluk (sn) | Yazılan / beklenen pencere | Geç kayıt |
|---|---|---|---|---|---|---|---|---|
| S1 Normal | 3 | 9525 | 6,01 | 0 | 0 | 0,55 | 471 / 471 | 0 |
| S2 Yoğun | 3 | 12000 | 6,01 | 0 | 0 | 0,55 | 591 / 591 | 0 |
| S3 Bozulma | 3 | 9480 | 6,01 | 0 | 0 | 0,55 | 465 / 465 | 0 |

*Tablo 8.7. Senaryo bazında akış hızı ve sürekliliği (üç koşunun toplamı).*

Tüm koşularda beklenen her ham kayıt alınmış, eksik veya tekrar eden kayıt oluşmamıştır. Aynı kavşağın ardışık iki kaydı arasındaki en uzun süre 0,55 sn'dir. 2 kat hızda kayıtlar 0,5 sn'de bir üretildiği için akışta kopma yoktur. Spark, koşu bitmeden kapanması gereken pencerelerin tamamını yazmış, watermark'tan sonra geldiği için atılan kayıt olmamıştır.

Kayıt hızı (6 kayıt/sn), simülasyonun ürettiği yüktür: 3 kavşak × 2 kat hız. Bu değer sistemin üst sınırı değildir. Bu yükte servislerin kaynak kullanımı Tablo 8.8'de verilmiştir.

### 8.2.3 Kaynak kullanımı

| Servis | CPU ort. (%) | CPU en yüksek (%) | Bellek ort. (MiB) | Bellek en yüksek (MiB) |
|---|---|---|---|---|
| spark | 43,9 | 493,7 | 1190 | 1315 |
| kafka | 34,4 | 256,3 | 934 | 1104 |
| clickhouse | 27,4 | 154,9 | 744 | 902 |
| sim-runner | 5,1 | 171,6 | 134 | 148 |
| grafana | 0,5 | 7,6 | 79 | 81 |
| system-metrics | 0,3 | 1,5 | 29 | 32 |
| decision-service | 0,1 | 0,4 | 22 | 24 |
| kafka-ui | 0,1 | 1,9 | 312 | 323 |

*Tablo 8.8. Adaptif koşular süresince servislerin kaynak kullanımı. CPU'da 100 bir çekirdeğin tamamıdır.*

En fazla kaynağı Spark kullanır (ortalama %44 CPU, 1,2 GB bellek). Bunu Kafka (%34, 0,9 GB) ve ClickHouse (%27, 0,7 GB) izler. Karar Servisi yalnızca 22 MiB bellek kullanır. En yüksek CPU değerleri tek ölçümlük anlık yüklerdir ve ortalamanın çok üzerindedir. Ortalama değerler, bu yükün sistemin kapasitesinin altında kaldığını gösterir. Daha yüksek simülasyon hızı ve daha fazla kavşak bu projede denenmemiştir.

Sistemin tamamı yaklaşık 3,4 GB bellek kullanır. 8 GB belleğe sahip bir bilgisayarda Docker Desktop ve işletim sistemiyle birlikte bellek yetersiz kalabilir. Bu durumda gecikme büyür ve komutlar uygulanmayabilir (Bölüm 5.5). Adaptif koşuların en az 16 GB belleğe sahip bir bilgisayarda yapılması önerilir.
