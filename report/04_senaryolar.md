# 4. Veri ve Senaryo Hazırlama

## 4.1 Trafik talebinin üretilmesi

Gerçek trafik sayım verisi proje kapsamında zorunlu olmadığından talep, koridorun ana hareketlerini temsil eden altı akış (flow) ile sentetik olarak tanımlanmıştır. Her akışın güzergâhı, başlangıç ve bitiş yolu arasındaki en kısa yol olarak `sumolib` ile hesaplanır. Rota dosyaları `sim/tools/make_routes.py` ile tek komutla üretilir, böylece tüm senaryolar aynı ağ ve aynı güzergâhlar üzerinde kurulur.

| Akış | Başlangıç | Bitiş | Talep (araç/sa, S1) |
|---|---|---|---|
| f1 | Bağdat Caddesi | Gazi Mustafa Kemal Bulvarı | 300 |
| f2 | Gazi Mustafa Kemal Bulvarı | Zincirlikuyu Caddesi | 250 |
| f3 | Kuzey Toplayıcı Yol | Adnan Menderes Bulvarı | 200 |
| f4 | Kuzey Toplayıcı Yol | Şehit Kazım Caddesi | 100 |
| f5 | İsimsiz bağlantı yolu (`225566630`) | Demokrasi Bulvarı | 150 |
| f6 | İsimsiz bağlantı yolu (`225566630`) | Gazi Mustafa Kemal Bulvarı | 150 |
| **Toplam** | | | **1150** |

Araçlar 0–900 sn arasında üretilir. Her akış için her saniye `talep / 3600` olasılıkla bir araç ağa girer. Bu nedenle araçların giriş anları rastgeledir ve SUMO'nun `--seed` parametresine bağlıdır. Aynı seed aynı araç dizisini, farklı seed'ler aynı ortalama talebin farklı gerçekleşmelerini üretir.

Akışların kavşaklardaki yeşil fazlara dağılımı, talebin yönlere göre dengesiz olduğunu gösterir. Örneğin J2'de birinci faz yaklaşık 700 araç/sa, ikinci faz 300 araç/sa taşır. Bu dağılım, adaptif planlarda ana yönün belirlenmesinde kullanılmıştır (bkz. Bölüm 6.5).

## 4.2 Senaryolar

| Senaryo | Talep | Olay | Tamamlanan yolculuk (seed 1, 2, 3) |
|---|---|---|---|
| S1 Normal (`s1_normal`) | Tablodaki değerler (1150 araç/sa) | Yok | 286, 311, 278 |
| S2 Yoğun (`s2_yogun`) | Tüm akışlar 3 katı (3450 araç/sa) | Yok | 843, 875, 831 |
| S3 Bozulma (`s3_bozulma`) | S1 ile aynı | Adnan Menderes Bulvarı'nda arıza | 286, 311, 278 |

**S1 Normal trafik.** Koridorun sabit programla rahat taşıyabildiği talep düzeyidir. Kavşaklarda kuyruklar oluşur ancak her çevrimde büyük ölçüde boşalır.

**S2 Yüksek yoğunluk.** Tüm akışlar üç katına çıkarılmıştır. Talep, sabit programın kapasitesini aşar. Kuyruklar bir çevrimde boşalamaz ve çevrimler boyunca birikir. Adaptif kontrolün etkisinin en çok beklendiği senaryodur.

**S3 Bozulma (şerit kapanması).** Talep S1 ile aynıdır. 120. saniyede f3 güzergâhına giren bir araç, Adnan Menderes Bulvarı'nın tek şeritli kesiminde (şerit `1154015686#4_0`, 85. metre) durur ve 420. saniyeye kadar yolu kapatır. Yaklaşık 300 saniyelik bu kapanma, J2 ve J3 arasındaki akışı keser ve arkasında kuyruk oluşturur. Senaryo, beklenmeyen bir olay karşısında kontrolün nasıl tepki verdiğini ölçmek için tasarlanmıştır. Arıza aracının kendisi planlı durağı olduğundan performans metriklerine dahil edilmez.

Şekil 4.1 ve 4.2, iki senaryonun J2 kavşağı çevresindeki görünümünü SUMO arayüzünden gösterir. Araçlar okunabilirlik için gerçek boyutlarının 2,5 katı çizilmiştir.

![S2 Yoğun senaryosunda J2 kavşağı](figures/04_sumo_j2_yogun.png)

*Şekil 4.1. S2 Yoğun senaryosunda J2 kavşağı (seed 1, t = 600 sn). Kırmızı ışıkta bekleyen yaklaşımlarda kuyruklar bir sonraki kavşağa kadar uzanır.*

![S3 Bozulma senaryosunda arızalı araç](figures/04_sumo_s3_bozulma.png)

*Şekil 4.2. S3 Bozulma senaryosunda arızalı araç (kırmızı) ve arkasında oluşan kuyruk (seed 1, t = 330 sn).*

## 4.3 Simülasyondan toplanan veri

Sim Runner her simülasyon saniyesinde, her kontrol edilen kavşak için TraCI ile aşağıdaki ölçümleri alır ve `traffic.raw` topic'ine yazar. Ölçümler kavşağa gelen ve trafik ışığının kontrol ettiği şeritler üzerinden hesaplanır.

| Alan | Hesap |
|---|---|
| `queue_len` | Hızı 0,1 m/s'nin altında olan (duran) araç sayısı |
| `vehicle_count` | Şeritlerdeki toplam araç sayısı |
| `mean_speed` | Araç bulunan şeritlerin ortalama hızı (m/s) |
| `waiting_time_sum` | Şeritlerdeki araçların toplam bekleme süresi (sn) |
| `occupancy` | Şeritlerin ortalama doluluğu (%) |
| `current_plan` | O anda uygulanan sinyal planı |

Her mesaj koşu kimliği (`run_id`), senaryo, kontrol modu, seed, simülasyon zamanı ve üretim anını (`event_ts_ms`) taşır. Mesaj biçimi `CONTRACTS.md` dosyasındaki veri sözleşmesine uyar. Üç kavşak için saniyede üç mesaj üretilir. S2'deki bir koşu yaklaşık 1300 simülasyon saniyesi sürdüğünden koşu başına yaklaşık 4000 ham kayıt oluşur.

## 4.4 Tekrarlanabilirlik

- Ağ (`build_network.py`) ve rotalar (`make_routes.py`) betiklerle üretilir. Elle yapılan bir düzenleme yoktur.
- Senaryo parametreleri (talep katsayısı, olay zamanı ve konumu) betikte sabit değerlerdir. Seed, kontrol modu ve hız `.env` dosyasından veya komut satırından verilir.
- Simülasyon headless SUMO ile Docker içinde de çalıştırılabilir, böylece farklı bilgisayarlarda aynı sürüm (SUMO 1.28.0) kullanılır.
