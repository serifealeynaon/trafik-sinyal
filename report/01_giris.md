# 1. Giriş

Kentlerde trafik talebi gün içinde sürekli değişir. Buna karşın kavşakların büyük bölümü önceden belirlenmiş sabit zamanlı programlarla yönetilir. Talep programın varsaydığı düzeyden saptığında yeşil süre ya boşa harcanır ya da kuyruğu boşaltmaya yetmez. Ardışık kavşaklarda biriken kuyruk komşu kavşağa taşar ve gecikme tüm koridora yayılır.

Sinyal sürelerini anlık trafiğe göre değiştirmek bu kaybı azaltabilir. Bunun için kavşak verisinin sürekli toplanması, kısa zaman pencerelerinde özetlenmesi ve karar mekanizmasına gecikmeden iletilmesi gerekir. Birden fazla kavşaktan saniyede bir gelen ölçümlerin bu şekilde işlenmesi, problemi aynı zamanda bir gerçek zamanlı akış işleme problemi hâline getirir.

Bu projede, Kocaeli'nin İzmit ilçe merkezindeki üç bağlantılı sinyalize kavşak için gerçek zamanlı, eşik tabanlı bir adaptif sinyal kontrol sistemi geliştirilmiştir. Yol ağı OpenStreetMap verisinden üretilmiş, trafik SUMO ile simüle edilmiştir. Simülasyondan her saniye alınan kavşak ölçümleri Apache Kafka üzerinden Apache Spark Structured Streaming'e aktarılır. Spark 10 saniyelik pencerelerde kuyruk, bekleme, hız ve doluluk göstergeleri üretir. Ayrı bir karar servisi bu göstergelere eşik kuralları uygulayarak üç sinyal planından birini seçer ve seçilen plan simülasyona geri uygulanır. Tüm mesajlar ClickHouse'ta saklanır ve Grafana panelinden canlı izlenir.

Sistem, aynı ağ ve aynı trafik talebi altında sabit zamanlı kontrolle karşılaştırılmıştır. Normal trafik, yüksek yoğunluk ve şerit kapanması olmak üzere üç senaryo, her biri üç farklı seed ile toplam 18 koşuda denenmiştir. Trafik performansının yanında verinin simülasyondan çıkışından planın uygulanmasına kadar geçen uçtan uca gecikme, akışın sürekliliği ve servislerin kaynak kullanımı da ölçülmüştür.

Projenin başlıca çıktıları şunlardır:

- Gerçek bir koridor için OpenStreetMap'ten üretilmiş SUMO ağı ve üç trafik senaryosu
- Servislerin yalnızca Kafka üzerinden haberleştiği, tek komutla (`docker compose up`) çalışan kapalı çevrim kontrol sistemi
- Hysteresis, ardışık pencere sayacı ve minimum kontrol aralığı içeren, parametreleri kod dışında tutulan eşik tabanlı karar servisi
- Kontrol parametrelerini deney verisinden bağımsız seed'lerle ayarlayan araç
- Deneyleri otomatik yürüten ve trafik ile sistem performansını raporlayan analiz betikleri

Raporun geri kalanı şu şekilde düzenlenmiştir. Bölüm 2 problemi, amacı ve araştırma sorularını tanımlar. Bölüm 3 seçilen konumu ve yol ağını, Bölüm 4 trafik talebinin ve senaryoların nasıl hazırlandığını açıklar. Bölüm 5 deneysel tasarımı ve ölçülen metrikleri verir. Bölüm 6 eşik tabanlı kontrol mantığını ve parametrelerin ayarını, Bölüm 7 sistem mimarisini ve akış işlemeyi anlatır. Bölüm 8 trafik ve sistem performansı sonuçlarını sunar. Bölüm 9 sonuçları araştırma sorularına göre özetler ve gelecek çalışmalar için öneriler verir.
