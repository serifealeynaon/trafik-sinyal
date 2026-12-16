# 2. Problem Tanımı ve Amaç

## 2.1 Problem

Kentsel kavşakların büyük bölümü sabit zamanlı (fixed-time) sinyal programlarıyla yönetilir. Bu programlarda faz süreleri ve çevrim uzunluğu önceden belirlenir ve trafiğin o anki durumundan bağımsız olarak tekrar eder. Talep gün içinde, hatta birkaç dakika içinde değişebildiği için sabit program iki tür kayba yol açar:

- **Boşa giden yeşil süre:** Bir yaklaşım kolunda araç kalmadığı halde yeşil yanmaya devam eder, diğer koldaki kuyruk gereksiz yere bekler.
- **Yetersiz yeşil süre:** Talebin arttığı veya bir şeridin kapandığı durumlarda kuyruk bir çevrimde boşalamaz, arkadaki kavşağa taşar (spillback) ve ağ boyunca gecikme birikir.

Ardışık kavşaklarda bu etki daha belirgindir. Bir kavşakta biriken kuyruk, yukarı akıştaki kavşağın çıkışını da tıkayabilir. Bu nedenle sinyal kontrolünün tek kavşak yerine birbirine bağlı kavşak grubu üzerinde değerlendirilmesi gerekir.

Sinyal planını anlık trafiğe göre değiştirebilmek için kavşak verisinin sürekli toplanması, kısa zaman pencerelerinde özetlenmesi ve karar mekanizmasına gecikmeden iletilmesi gerekir. Saniyede birden fazla kavşaktan gelen ölçümlerin akış hâlinde işlenmesi, problemi büyük veri ve gerçek zamanlı akış işleme problemi hâline getirir.

## 2.2 Amaç

Bu projenin amacı, gerçek bir kent koridorundaki üç bağlantılı sinyalize kavşak için:

1. Trafik verisini simülasyondan gerçek zamanlı olarak toplayan,
2. Bu veriyi Apache Kafka ve Apache Spark Structured Streaming ile pencere tabanlı göstergelere dönüştüren,
3. Göstergelere eşik tabanlı kurallar uygulayarak sinyal planını seçen,
4. Seçilen planı simülasyona geri uygulayan (kapalı çevrim kontrol)

servis tabanlı bir sistem geliştirmek ve bu sistemin sabit zamanlı kontrole göre trafik performansını ne ölçüde değiştirdiğini sayısal olarak göstermektir.

## 2.3 Araştırma soruları

- **S1.** Aynı yol ağında ve aynı trafik talebinde, eşik tabanlı adaptif kontrol araç başına bekleme süresini, zaman kaybını ve duruş sayısını sabit zamanlı kontrole göre ne kadar değiştirir?
- **S2.** Bu etki normal trafik, yüksek yoğunluk ve şerit kapanması (bozulma) senaryolarında nasıl farklılaşır?
- **S3.** Verinin simülasyondan çıkışından planın simülasyonda uygulanmasına kadar geçen uçtan uca gecikme ne kadardır ve kontrol kararlarını nasıl etkiler?

## 2.4 Kapsam ve kısıtlar

- Karar mekanizması eşik tabanlıdır. Proje tanımı gereği makine öğrenmesi ve pekiştirmeli öğrenme yöntemleri kullanılmamıştır.
- Trafik talebi gerçek sayım verisinden değil, kontrollü ve tekrarlanabilir biçimde sentetik olarak üretilmiştir (bkz. Bölüm 4).
- Spark yalnızca gösterge üretir. Kontrol kararı ayrı bir serviste verilir ve simülasyona yalnızca simülasyon servisi (Sim Runner) bağlanır.
- Trafik performans metrikleri Kafka verisinden değil, SUMO'nun kendi çıktı dosyalarından (`tripinfo`, `summary`) hesaplanır. Kafka verisi gerçek zamanlı kontrolü ve izleme panelini besler.

## 2.5 Başarı ölçütleri

| Ölçüt | Tanım |
|---|---|
| Trafik performansı | Ortalama bekleme süresi, ortalama zaman kaybı, ortalama seyahat süresi ve araç başına duruş sayısında sabit zamanlı kontrole göre yüzde değişim |
| Kararlılık | Plan değişikliklerinin eşik çevresinde salınım yapmaması (hysteresis ve minimum kontrol aralığı ile) |
| Sistem performansı | Uçtan uca gecikmenin (ortalama ve p95) kayıt altına alınması |
| Tekrarlanabilirlik | Her senaryonun en az üç farklı seed ile çalıştırılması ve sistemin tek komutla ayağa kalkması |
