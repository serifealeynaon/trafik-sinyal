# 6. Eşik Tabanlı Kontrol Mantığı

## 6.1 Genel akış

Karar Servisi, Spark'ın her kavşak için 10 saniyelik pencerelerde ürettiği göstergeleri `traffic.indicators` topic'inden okur. Her pencerede kavşağın yoğunluk seviyesini `LOW`, `MID` veya `HIGH` olarak belirler. Seviye değişmesi gerektiğinde ilgili planı `signal.commands` topic'ine yazar. Sim Runner komutu TraCI ile SUMO'ya uygular ve sonucu `signal.applied` topic'ine bildirir. Servis yalnızca seviye değiştiğinde komut üretir, her pencerede komut göndermez.

Tüm kurallar ve parametreler kodun dışında, `control/config/thresholds.yaml` ve `sim/config/signal_plans.yaml` dosyalarında tutulur.

## 6.2 Sınıflandırma ölçütü

Sınıflandırmada `avg_queue` göstergesi kullanılır. Bu değer, pencere boyunca kavşağa gelen şeritlerdeki duran araç sayısının ortalamasıdır. Kuyruk uzunluğu, sinyal kontrolünün doğrudan etkilediği ve hem yoğunluğu hem tıkanmayı yansıtan bir büyüklüktür. Ortalama hız ise serbest akışta da düşük çıkabildiği için tek başına yanıltıcıdır.

## 6.3 Eşikler ve hysteresis

Her seviyeye giriş ve çıkış için ayrı eşik tanımlanmıştır. Giriş eşiği çıkış eşiğinden yüksektir. Bu fark (hysteresis), kuyruk tek bir eşiğin çevresinde dalgalandığında planın sürekli değişmesini önler.

| Seviye | Giriş koşulu | Çıkış koşulu | Plan |
|---|---|---|---|
| `LOW` | Başlangıç seviyesi | `avg_queue ≥ 6` → `MID`, `avg_queue ≥ 10` → `HIGH` | `A` |
| `MID` | `avg_queue ≥ 6` | `avg_queue < 4` → `LOW`, `avg_queue ≥ 10` → `HIGH` | `B` |
| `HIGH` | `avg_queue ≥ 10` | `avg_queue < 7` → `MID` (değer 4'ün altındaysa doğrudan `LOW`) | `C` |

Örneğin kavşak `MID` seviyesindeyken kuyruk 4 ile 6 arasında kaldığı sürece seviye değişmez. Kuyruk 4'ün altına inmeden `LOW`'a, 10'a çıkmadan `HIGH`'a geçilmez.

## 6.4 Ardışık pencere sayacı ve minimum kontrol aralığı

Tek bir penceredeki ani artış (örneğin kırmızı ışıkta kısa süreli birikme) plan değişikliğine yol açmamalıdır. Bu nedenle iki ek koşul uygulanır:

- **Ardışık pencere sayacı:** Seviye değişikliği için hesaplanan hedef seviye, art arda **3 pencere** boyunca mevcut seviyenin aynı tarafında (hep yukarıda veya hep aşağıda) kalmalıdır. Değişiklik son pencerenin seviyesine yapılır. Pencereler arasında boşluk olursa (bir pencere eksik gelirse) sayaç sıfırlanır.
- **Minimum kontrol aralığı:** Aynı kavşakta iki plan değişikliği arasında en az **60 saniye** (pencere zamanıyla) geçmelidir. Bu süre dolmadan koşullar sağlansa bile komut bekletilir.

Aşağıdaki örnek, kuyruğun yükseldiği ve sonra azaldığı bir durumda kararların nasıl oluştuğunu gösterir (pencere süresi 10 sn):

| Pencere | `avg_queue` | Mevcut seviye | Hedef | Sayaç | Karar |
|---|---|---|---|---|---|
| 1 | 3,2 | LOW | LOW | 0 | – |
| 2 | 7,1 | LOW | MID | 1 | – |
| 3 | 8,4 | LOW | MID | 2 | – |
| 4 | 11,0 | LOW | HIGH | 3 | `HIGH`, plan `C` |
| 5 | 12,3 | HIGH | HIGH | 0 | – |
| 6–8 | 6,5; 5,0; 4,8 | HIGH | MID | 1–3 | Bekletilir (son değişiklikten bu yana 40 sn) |
| 9 | 5,1 | HIGH | MID | 4 | Bekletilir (50 sn) |
| 10 | 5,3 | HIGH | MID | 5 | `MID`, plan `B` (60 sn doldu) |

Her komut, kararı tetikleyen pencerenin bitiş zamanını ve o penceredeki en eski ham kaydın üretim zamanını taşır. Böylece uçtan uca gecikme komut bazında ölçülebilir. Komutun gerekçesi de mesajda okunabilir biçimde yer alır, örneğin `avg_queue>=10 for 3 windows (last=11.00)`.

## 6.5 Sinyal planları

Kavşaklardaki iki yeşil fazdan biri ana yönü, diğeri yan yönü taşır. Ana yön, Bölüm 4'teki akışların hangi fazda toplandığına göre belirlenmiştir: J1 ve J2'de birinci faz, J3'te ikinci faz. Planlar, sarı süreleri (6 sn) sabit tutarak yeşil süreyi bu iki yön arasında farklı paylaştırır.

| Plan | Seviye | J1 ve J3 (ana / yan yeşil, çevrim) | J2 (ana / yan yeşil, çevrim) |
|---|---|---|---|
| `A` | `LOW` | 39 / 39 sn, 90 sn | 39 / 39 sn, 90 sn |
| `B` | `MID` | 54 / 24 sn, 90 sn | 45 / 33 sn, 90 sn |
| `C` | `HIGH` | 69 / 24 sn, 105 sn | 39 / 39 sn, 90 sn |

`A` planı sabit zamanlı programla birebir aynıdır. Böylece trafik düşükken adaptif sistem baseline gibi davranır ve karşılaştırma adil kalır. J2 için `B` ve `C` planlarının farklı tanımlanmasının gerekçesi Bölüm 6.7'de açıklanmıştır.

Plan değişikliği faz ortasında yapılabilir. Değişiklik sırasında aktif faz korunur ve kalan süresi yeni plandaki faz süresine göre ayarlanır. Fazda geçen süre yeni planın faz süresini aşmışsa faz bir saniye içinde biter. Bu yöntemle ışık hiçbir zaman sarıyı atlayarak yeşilden kırmızıya geçmez. Bu özellik, tüm plan geçişlerinde ışık durumları kaydedilerek doğrulanmıştır.

## 6.6 Parametrelerin ayarlanması

Plan süreleri ve eşikler, `experiments/tune_control.py` aracıyla sistematik olarak ayarlanmıştır. Araç, Kafka ve Spark'ı çalıştırmadan gerçek hattın davranışını SUMO içinde taklit eder:

- Göstergeler gerçek hattaki gibi pencerelerde hesaplanır. Hız 2 iken 10 saniyelik pencere 20 simülasyon saniyesine karşılık gelir.
- Kararlar Karar Servisi'nin kendi kodu (`DecisionPolicy`) ile verilir.
- Kararlar, gerçek hatta ölçülen gecikmeye karşılık gelecek şekilde pencere sonundan 8 sn × hız kadar sonra uygulanır.

Değerlendirme ölçütü, sabit zamanlı kontrole göre ortalama zaman kaybındaki yüzde değişimin üç senaryo üzerindeki ortalamasıdır. Ayar, deneylerde kullanılan seed'lerden (1, 2, 3) **bağımsız** olsun diye 4, 5 ve 6 numaralı seed'lerle yapılmıştır. Böylece raporlanan sonuçlar, ayarın yapıldığı verinin kendisi üzerinde ölçülmemiş olur.

Ayar iki aşamada yürütülmüştür:

1. **Plan süreleri:** Her kavşağın `B` ve `C` planları için yedi farklı yeşil paylaşımı (39/39, 45/33, 50/28, 54/24, 33/45, 28/50, 24/54) koordinat iniş yöntemiyle denenmiştir.
2. **Eşikler:** `MID` giriş eşiği (3, 4, 6, 8), `HIGH` giriş eşiği (8, 10, 12, 14), giriş ile çıkış arası fark (2, 3) ve ardışık pencere sayısı (2, 3) kombinasyonlarından oluşan 52 aday denenmiştir.

## 6.7 Ayar sonuçları

| Yapılandırma | S1 | S2 | S3 | Ortalama |
|---|---|---|---|---|
| Tüm kavşaklarda ana yöne ağırlık (başlangıç tasarımı) | %0,0 | %+52,9 | %+20,1 | %+24,3 |
| J2'de `B` ve `C` dengeli (39/39) | %0,0 | %−1,9 | %0,0 | %−0,6 |
| J2'de `B` 45/33, `C` 39/39 (son hâli) | %0,0 | %−1,8 | %−0,6 | %−0,8 |

*Tablo 6.1. Zaman kaybındaki yüzde değişim (seed 4–6, negatif değer iyileşme). Değerler `results/tuning/plans.csv` dosyasındandır.*

Başlangıçta tüm kavşaklarda ana yöne ağırlık veren planlar, özellikle S2'de zaman kaybını belirgin biçimde artırmıştır. Bunun nedeni J2'dir: yoğun trafikte J2'nin iki yönü de doygunluğa ulaşır ve yan yönün yeşil süresinin 24 saniyeye düşmesi yan yolda hızla büyüyen bir kuyruk oluşturur. J2'de `C` planı dengeli bırakıldığında bu etki ortadan kalkmış, `B` planında hafif bir ağırlık (45/33) ise S3'teki arıza sırasında J2'nin tepki verebilmesini sağlamıştır.

Eşik araması, J2'nin `B` ve `C` planları dengeliyken yapılmıştır. Mevcut değerler (`MID` 6/4, `HIGH` 10/7, 3 pencere) %−0,62 ile en iyi aday (%−0,61) düzeyinde kalmış, bu yüzden korunmuştur. `MID` giriş eşiği 3 veya 4'e indirilip 2 pencere yeterli sayıldığında S1 ve S3'te gereksiz plan değişiklikleri oluşmuş, zaman kaybı yaklaşık %4–5 artmıştır. `MID` giriş eşiği 8'e çıkarıldığında ise S2'de kontrol geç devreye girmiş ve kazanç kaybolmuştur.

Bu sonuçlar, bu koridorda eşik tabanlı kontrolün kazanç alanının dar olduğunu da göstermektedir. Etki, kontrolün çoğunlukla devreye girdiği S2'de yoğunlaşır. Deney seed'leriyle elde edilen sonuçlar Bölüm 8'de verilmiştir.
