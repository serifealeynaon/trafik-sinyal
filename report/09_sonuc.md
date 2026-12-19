# 9. Sonuç

Bu projede İzmit'teki üç bağlantılı sinyalize kavşak için SUMO, Kafka, Spark Structured Streaming, eşik tabanlı bir karar servisi, ClickHouse ve Grafana'dan oluşan kapalı çevrim bir adaptif sinyal kontrol sistemi geliştirilmiş ve sabit zamanlı kontrolle karşılaştırılmıştır. Sistem tek komutla ayağa kalkmakta, tüm parametreler kod dışındaki yapılandırma dosyalarından okunmakta ve deneyler otomatik olarak yürütülüp raporlanmaktadır.

## 9.1 Araştırma sorularının yanıtları

**S1. Adaptif kontrol bekleme süresini, zaman kaybını ve duruş sayısını ne kadar değiştirir?**
Etki trafik düzeyine bağlıdır. Kontrolün devreye girdiği yoğun trafikte adaptif kontrol ortalama bekleme süresini %4,8, ortalama zaman kaybını %2,6 ve araç başına duruş sayısını %2,6 azaltmıştır. Ağdaki ortalama duran araç sayısı %4,6, en yüksek duran araç sayısı %4,9 düşmüştür. Bekleme, zaman kaybı ve duran araç sayısındaki iyileşme üç seed'in hepsinde aynı yöndedir. Throughput ise değişmemiştir (%0,1). Talep sabit olduğu için tüm araçlar her iki yöntemde de yolculuğunu tamamlamış, kazanç yolculukların daha az beklemeyle tamamlanmasından gelmiştir.

**S2. Etki senaryolara göre nasıl farklılaşır?**
Normal trafikte kuyruklar eşikleri aşmadığı için hiç plan değişikliği yapılmamış ve iki yöntem birebir aynı sonucu vermiştir. Bu, trafik düşükken adaptif sistemin sabit programdan farklı davranmadığını ve gereksiz müdahale yapmadığını gösterir. Yoğun trafikte koşu başına ortalama 5,3 plan değişikliği yapılmış ve iyileşme bu senaryoda yoğunlaşmıştır. Şerit kapanması senaryosunda koşu başına ortalama 2,7 plan değişikliği yapılmış, ancak ortalama metriklerdeki farklar %0,5'in altında kalmış ve seed'ler arasında yön değiştirmiştir. En yüksek duran araç sayısındaki %3,2'lik düşüş de tek bir seed'den kaynaklanmaktadır. Bu senaryoda etkinin sınırlı kalmasının temel nedeni, darboğaz olan J2 kavşağında yoğun trafik planının (`C`) dengeli bırakılmasıdır. Ayar sırasında J2'de ana yöne ağırlık veren planların yoğun trafikte zaman kaybını belirgin biçimde artırdığı görülmüştür (Bölüm 6.7).

**S3. Uçtan uca gecikme ne kadardır ve kontrolü nasıl etkiler?**
Verinin simülasyondan çıkışından planın simülasyonda uygulanmasına kadar geçen süre ortalama 18,9 sn, p95 değeri 19,0 sn'dir. Bu sürenin yaklaşık %94'ü pencere süresi ve watermark beklemesinden kaynaklanır. Karar ve uygulama adımları birlikte 1,1 sn sürer. Gecikme 2 kat simülasyon hızında yaklaşık 38 simülasyon saniyesine, yani bir sinyal çevriminin yarısından azına karşılık gelir. Karar servisi zaten üç ardışık pencere ve 60 sn minimum aralıkla dakika ölçeğinde karar verdiği için bu gecikme kontrolü sınırlamamaktadır. Tüm koşularda eksik, tekrar eden veya geç kaldığı için atılan kayıt olmamış, beklenen Spark pencerelerinin tamamı üretilmiştir.

## 9.2 Değerlendirme

Sonuçlar, gerçek zamanlı veri işleme hattının kararlı ve öngörülebilir çalıştığını göstermektedir. Gecikme komuttan komuta çok az değişmekte ve büyük ölçüde yapılandırmayla belirlenmektedir. Servislerin yalnızca Kafka üzerinden haberleşmesi, her adımın ayrı ayrı ölçülmesini ve bileşenlerin bağımsız olarak değiştirilmesini sağlamıştır.

Trafik tarafında ise eşik tabanlı kontrolün bu koridordaki kazanç alanı dardır. Kazanç yalnızca kuyrukların eşikleri aştığı yoğun trafikte ortaya çıkmakta ve birkaç yüzde düzeyinde kalmaktadır. Parametre ayarı, yanlış seçilmiş planların performansı ciddi biçimde kötüleştirebildiğini de göstermiştir. Bu nedenle adaptif kontrolün faydası, kontrol mantığı kadar planların koridorun talep yapısına göre ayarlanmasına bağlıdır.

## 9.3 Sınırlılıklar

- Trafik talebi sentetiktir ve gerçek sayım verisiyle kalibre edilmemiştir.
- Her senaryo üç seed ile çalıştırılmıştır. Bu sayı istatistiksel anlamlılık testi için sınırlıdır.
- Adaptif koşular gerçek zamanlı çalıştığı için bilgisayarın yükünden etkilenir. Bellek yetersiz kaldığında gecikme büyür ve komutlar uygulanmayabilir.
- Eşikler ve planlar tek bir koridor için ayarlanmıştır.

## 9.4 Gelecek çalışmalar

- **Daha kısa gecikme:** Pencere ve watermark süreleri kısaltılarak veya kayan pencere kullanılarak kontrolün daha hızlı tepki vermesi sağlanabilir. Bunun göstergelerdeki gürültüye etkisi ayrıca incelenmelidir.
- **Daha esnek planlar:** Üç sabit plan yerine yeşil süreyi kuyruk oranına göre sürekli ayarlayan kurallar veya kavşaklar arası koordinasyon (yeşil dalga) denenebilir.
- **Gerçek veri:** Talep, kavşak sayım verisi veya kamuya açık trafik yoğunluğu verisiyle kalibre edilebilir.
- **Ölçeklenebilirlik:** Daha fazla kavşak ve daha yüksek simülasyon hızlarıyla sistemin üst sınırı ölçülebilir. Kafka ve Spark'ın birden fazla düğümle çalıştırılması bu ölçümün doğal devamıdır.
