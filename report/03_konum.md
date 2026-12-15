# 3. Seçilen Konum ve Yol Ağı

## 3.1 Konum

Çalışma alanı olarak Kocaeli'nin İzmit ilçe merkezinde, Adnan Menderes Bulvarı ile Gazi Mustafa Kemal Bulvarı'nın kesiştiği koridor seçilmiştir. Bölge, kent merkezine giren ana arterlerin birleştiği, art arda sinyalize kavşakların kısa aralıklarla dizildiği bir alandır. Bu yapı, bir kavşaktaki kuyruğun komşu kavşağı etkilediği koordineli kontrol problemini incelemek için uygundur.

![Çalışma alanı ve kontrol edilen kavşaklar](../sim/network/izmit_map.png)

*Şekil 3.1. Koridor çevresindeki SUMO ağı ve kontrol edilen kavşaklar (J1, J2, J3). Harita verisi © OpenStreetMap contributors.*

## 3.2 Kontrol edilen kavşaklar

| Kavşak | Kesişen yollar | Konum (enlem, boylam) | Gelen şerit | Bağlantı (link) |
|---|---|---|---|---|
| J1 | Gazi Mustafa Kemal Bulvarı × Kavaklar Caddesi | 40.76717, 29.95563 | 6 | 12 |
| J2 | Adnan Menderes Bulvarı × Gazi Mustafa Kemal Bulvarı | 40.76726, 29.95800 | 6 | 18 |
| J3 | Adnan Menderes Bulvarı × Demokrasi Bulvarı | 40.76351, 29.95930 | 4 | 12 |

J1 ile J2 arası yaklaşık 200 m, J2 ile J3 arası yaklaşık 430 m'dir. J2, iki bulvarın kesiştiği ve en çok bağlantıya sahip kavşak olduğundan koridorun darboğazıdır. Kavşaklar sistem genelinde kısa adlarıyla (`J1`, `J2`, `J3`) anılır. SUMO'daki trafik ışığı kimlikleriyle eşleşme `sim/config/junctions.json` dosyasında tutulur.

## 3.3 Ağın oluşturulması

Harita verisi OpenStreetMap API'sinden 40.7600–40.7700 K enlem ve 29.9510–29.9650 D boylam sınırlarıyla indirilmiş, SUMO'nun `netconvert` aracıyla simülasyon ağına dönüştürülmüştür. İşlem `sim/tools/build_network.py` ile tek komutla tekrarlanabilir.

| `netconvert` seçeneği | Amacı |
|---|---|
| `--keep-edges.in-geo-boundary` | Yalnızca seçilen alan içindeki yolları tutar |
| `--keep-edges.by-vclass passenger` | Yaya yolları, raylı sistem gibi binek araç dışı yolları ayıklar |
| `--junctions.join` | Bulvarlardaki çok düğümlü kavşakları tek kavşakta birleştirir |
| `--tls.guess-signals`, `--tls.join` | OSM'deki sinyal etiketlerinden trafik ışıklarını çıkarır, aynı kavşağa ait ışıkları tek kontrol birimine toplar |
| `--tls.discard-simple` | Gerçekte sinyal bulunmayan basit kavşaklara ışık atanmasını önler |
| `--geometry.remove`, `--roundabouts.guess` | Gereksiz ara noktaları temizler, dönel kavşakları tanır |

Oluşan ağın özellikleri:

| Özellik | Değer |
|---|---|
| Yol kesimi (edge) | 827 |
| Şerit | 951 |
| Toplam yol uzunluğu | 61,0 km |
| Düğüm (kavşak) | 344 |
| Sinyalize kavşak | 5 (3'ü kontrol edilen J1, J2, J3) |

Kontrol edilmeyen iki sinyalize kavşak, J3'ün güneyindeki Kuzey ve Güney Toplayıcı Yol bağlantılarındadır. Bu kavşaklar koridorun parçası olmadığından tüm deneylerde orijinal sabit programlarıyla çalışır.

## 3.4 Sabit zamanlı başlangıç programı

`netconvert` her kavşak için iki yeşil fazlı bir program üretmiştir: birinci yönde 39 sn yeşil, 6 sn sarı, ikinci yönde 39 sn yeşil, 6 sn sarı. Çevrim süresi 90 sn'dir. Bu program deneylerde sabit zamanlı kontrolün (baseline) karşılığıdır ve adaptif kontroldeki `A` planı ile birebir aynıdır (bkz. Bölüm 6).
