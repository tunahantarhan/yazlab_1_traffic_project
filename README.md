# Bağdat Caddesi Adaptif Trafik Yönetim Sistemi

İstanbul, Kadıköy’deki Caddebostan–Göztepe koridorunda dört kavşağın sinyal sürelerini trafik talebine göre değiştiren bir **SUMO simülasyonu**. Sistem, OpenStreetMap yol ağı üzerinde üretilen şerit ölçümlerini Kafka ile taşır, Spark Structured Streaming ile işler ve eşik tabanlı bir karar servisiyle sinyal programını seçer. ClickHouse kayıtları saklar, Grafana koşumları karşılaştırmak ve izlemek için kullanılır.

Üç senaryoda yapılan **18 simülasyon deneyinde** adaptif kontrol, sabit plana göre ortalama beklemeyi normal trafikte **%20,10**, ana yol talebi arttığında **%16,39**, yan yol girişleri arttığında **%9,23** azalttı. Dokuz eşleştirilmiş koşumun ikisinde bekleme arttı. Bu ölçümler sentetik trafik talebiyle elde edildi. Sistem fiziksel trafik ışıklarına bağlı değildir.

**Başlangıç noktaları** · [Hızlı başlangıç](#hizli) · [Sonuçları incele](#sonuclar) · [Sistemi kur](#kurulum) · [Tek deney çalıştır](#calistirma) · [Grafikleri yeniden üret](#analiz) · [Proje raporu (PDF)](docs/Proje_Raporu.pdf)

![Grafana panosu: kavşak yoğunlukları, aktif programlar, kuyruk ve bekleme göstergeleri](docs/screenshots/grafana_overview.png)

<a id="hizli"></a>
## Hızlı başlangıç

Docker Desktop veya Docker Engine ve Compose eklentisi kurulu bir makinede depo kökünde tek komut yeterlidir:

```bash
docker compose up -d
```

Bu komut Kafka, ClickHouse, Grafana, Spark akış işlemcisi ve karar servisini başlatır. Spark akışı hazır olduğunda sağlık kontrolünden geçer ve `sumo-bridge` kendiliğinden başlayarak [.env](.env) dosyasındaki `SCENARIO`, `MODE` ve `SEED` değerleriyle bir saatlik simülasyonu yaklaşık altı dakikada (10× hız) koşar. İlk açılışta image derlemesi ve indirmeler birkaç dakika sürebilir.

1. [Grafana’yı açın](http://localhost:3001) ve `admin` / `admin` ile giriş yapın.
2. **Dashboards → Traffic → Bağdat Caddesi — Trafik Yönetimi** panosunu açın.
3. Pano açılışta en son koşumu seçer. Koşum başladıktan sonra panoyu açtıysanız veya başka bir koşuma bakmak istiyorsanız sol üstteki **Deney** listesini kullanın. Kimlik `normal_adaptive_s11_<başlangıç_ms>` biçimindedir. Pano beş saniyede bir yenilenir.

Koşumun ilerleyişi `docker compose logs -f sumo-bridge` ile izlenebilir. Başka bir senaryo için `.env` içindeki değerleri değiştirip aşağıdaki komutu çalıştırın. Spark yeniden oluşturulur, böylece önceki koşumun watermark değeri yeni kayıtları geç kalmış saymaz.

```bash
docker compose up -d --force-recreate stream-processor sumo-bridge
```

Tüm servisleri ve verileri kaldırmak için `docker compose down -v` kullanılır. 18 koşumluk deney matrisinin tamamı için [deney yöneticisi](#deney) kullanılır.

## İçindekiler

0. [Hızlı başlangıç](#hizli)
1. [Problem ve yaklaşım](#problem)
2. [Teknolojiler](#teknolojiler)
3. [Sistem mimarisi](#mimari)
4. [Dizin yapısı](#dizin)
5. [Yol ağı ve kavşaklar](#ag)
6. [Sinyal programları ve karar mekanizması](#kontrol)
7. [Trafik senaryoları](#senaryolar)
8. [Gereksinimler ve kurulum](#kurulum)
9. [Sistemi çalıştırma](#calistirma)
10. [Grafana ile izleme](#grafana)
11. [Deney yöntemi ve ham çıktılar](#deney)
12. [Analiz ve grafik üretimi](#analiz)
13. [Trafik sonuçları](#sonuclar)
14. [Sistem performansı](#performans)
15. [Testler ve doğrulama](#testler)
16. [Sorun giderme](#sorunlar)
17. [Sınırlamalar ve gelecek çalışmalar](#sinirlar)
18. [Kaynaklar](#kaynaklar)

<a id="problem"></a>
## 1. Problem ve yaklaşım

Sabit süreli bir plan, yan yol boşken de yoğunken de aynı yeşil süreyi ayırır. Bu çalışma, çevrim süresini koruyarak yeşil sürenin beş saniyesini yoğun yöne aktarmanın bekleme ve kuyruklara etkisini ölçer.

Her simülasyon adımında şeritlerden veri toplanır. Akış işlemcisi ana yol ve yan yollar için ayrı göstergeler üretir. Karar servisi yoğunluğun kalıcı olup olmadığını değerlendirir. Koşullar sağlandığında Bridge seçilen planı TraCI üzerinden SUMO’ya uygular. Sonraki ölçümler yeni planın etkisini içerir. Kararlar, uygulamalar ve gecikmeler ayrı kaydedilir. Algoritma önceden belirlenmiş eşikler ve geçiş kuralları kullanır.

<a id="teknolojiler"></a>
## 2. Teknolojiler

Tablo, [Python bağımlılıklarını](requirements.txt), [Compose yapılandırmasını](docker-compose.yml) ve doğrulama ortamını özetler. Sürümü sabitlenmeyen paketlerde temiz Windows kurulumunda gözlenen sürüm verilmiştir.

| Teknoloji | Sürüm veya kaynak | Görev |
|---|---|---|
| Python | 3.11.9 | Servisler, deney yönetimi ve analiz |
| Eclipse SUMO, sumolib, sumo-data | 1.28.0 | Yol ağı, mikroskobik simülasyon ve XML şemaları |
| TraCI | 1.28.0 | Şerit abonelikleri ve sinyal kontrolü |
| Apache Kafka / confluent-kafka | 4.3.2 / 2.16.2 | Mesaj akışları ve Python istemcisi |
| Spark Structured Streaming | 3.5.10 | Olay zamanına göre kayan pencereler |
| ClickHouse | 26.3 | Kafka’dan veri alımı ve SQL sorguları |
| Grafana | 12.4.17 | Deney panosu |
| Docker Engine / Compose | 29.10.2 / v5.8.1 | Doğrulama ortamındaki konteyner araçları |
| OpenStreetMap | API 0.6 | Yol geometrisi ve trafik etiketleri |
| PyYAML | 6.0.4 | Yapılandırma okuma |
| pandas | 3.1.2 | Bağımlılık listesinde yer alır. Mevcut analiz CSV’leri standart kütüphaneyle okur. |
| Matplotlib | 3.11.2 | Agg ile PNG üretimi |
| pytest | 9.2.0 | pytest ve unittest testlerini çalıştırma |

<a id="mimari"></a>
## 3. Sistem mimarisi

![Sistem mimarisi](docs/architecture.png)

[Düzenlenebilir draw.io kaynağı](docs/architecture.drawio)

### Servisler ve veri akışı

Compose, `traffic_net` ağına bağlı yedi servis tanımlar.

| Servis | Sorumluluk |
|---|---|
| `kafka` | Ölçümleri, göstergeleri, kararları ve uygulama sonuçlarını taşır. |
| `kafka-init` | Broker sağlıklı olduğunda eksik topic’leri oluşturur ve çıkar. |
| `sumo-bridge` | SUMO’yu aynı konteynerde başlatır. Bridge içindeki Collector veriyi okur, Actuator komutları uygular. |
| `stream-processor` | Spark ile şerit kayıtlarını kavşak göstergelerine dönüştürür. |
| `decision-service` | Her koşum ve trafik ışığı için yoğunluğu izler ve gerektiğinde program değişimi ister. |
| `clickhouse` | Dört Kafka akışını kalıcı tablolara aktarır. |
| `grafana` | ClickHouse üzerinden seçilen koşumu gösterir. |

| Kafka topic’i | Üretici | Tüketici | Veri |
|---|---|---|---|
| `traffic.raw` | Collector | Spark, ClickHouse | Zaman damgalı şerit ölçümü ve aktif program |
| `traffic.indicators` | Spark | Karar servisi, ClickHouse | Kavşak ve pencere göstergeleri |
| `traffic.states` | Karar servisi | ClickHouse | Yön seviyeleri, hedef program ve karar |
| `traffic.control` | Karar servisi | Actuator | Koşullu program değiştirme komutu |
| `traffic.actions` | Actuator | ClickHouse | Uygulama sonucu, hata ve gecikmeler |

[Kafka kaynak tanımları](clickhouse/config/kafka_sources.xml) broker ve topic bilgilerini ortamdan alır. [Başlangıç SQL’i](clickhouse/init/01_tables.sql) her kaynak için bir Kafka Engine tablosu, bir materialized view ve kalıcı MergeTree tablosu oluşturur.

| Kaynak | Kalıcı tablo |
|---|---|
| `traffic.raw` | `traffic.raw_lane_metrics` |
| `traffic.indicators` | `traffic.intersection_indicators` |
| `traffic.states` | `traffic.intersection_states` |
| `traffic.actions` | `traffic.control_actions` |

`traffic.control` doğrudan ClickHouse’a yazılmaz. Kararı ve uygulama sonucunu ayrı tablolarda izlemek, koşum sonunda geç gelen kararların incelenmesini sağlar.

Host üzerinde [deney çalıştırıcısı](experiments/run_experiments.py) servisleri yönetir ve sonuçları dışa aktarır. [Analiz](experiments/analyze_results.py) ile [grafik üretimi](experiments/plot_results.py) dosyalar üzerinden çevrimdışı çalışır.

<a id="dizin"></a>
## 4. Dizin yapısı

```text
.
├── .env                          # Image sürümleri, portlar, topic adları ve varsayılan koşum
├── .gitignore, .gitattributes, .dockerignore
├── README.md
├── config/settings.yaml          # Simülasyon, kavşaklar, talep ve karar eşikleri
├── docker-compose.yml            # Servisler, ağ, portlar ve depolama
├── requirements.txt              # Host Python ortamı
├── sumo/
│   ├── bagdat.sumocfg            # Ortak ağ ve sinyal girdileri
│   ├── network/                  # OSM, SUMO ağı, kavşak raporu ve harita
│   ├── signals/                  # Sinyal planları, üretici ve testler
│   └── routes/                   # Dokuz rota dosyası, üretici ve testler
├── services/
│   ├── sumo_bridge/              # SUMO, TraCI ve Kafka bağlantısı
│   ├── stream_processor/         # Spark işi
│   └── decision_service/         # Karar kuralları ve testleri
├── clickhouse/                   # config/ ve init/
├── grafana/                      # provisioning/ ve dashboards/
├── experiments/                  # Deney, analiz, grafik scriptleri ve testler
├── docs/                         # Proje raporu (PDF), mimari diyagram (PNG, draw.io)
│   └── screenshots/              # Grafana ve SUMO ekran görüntüleri
└── results/
    ├── summary/                  # İki CSV ve karşılaştırma raporu
    └── figures/                  # 13 PNG
```

GitHub’da [özetler](results/summary/) ve [grafikler](results/figures/) bulunur. Deney sırasında oluşan `results/raw/` [Git kapsamı dışındadır](.gitignore). Temiz klonda ham kayıtlar bulunmaz.

<a id="ag"></a>
## 5. Yol ağı ve kavşaklar

[OSM verisi](sumo/network/README.md) için batı, güney, doğu, kuzey sırasıyla `29.0585,40.9655,29.0700,40.9727` sınırları kullanıldı. [build_net.py](sumo/network/build_net.py), SUMO’nun `netconvert` aracını kullanarak yakın sinyalleri ve kavşakları birleştirir. [Ağ XML’inde](sumo/network/bagdat.net.xml) iç elemanlar dahil **850 edge, 955 lane, 290 junction, 1.035 connection ve 6 statik trafik ışığı denetleyicisi (TLS)** bulunur.

Kadıköy yönündeki `route_main` rotasının 22 yol kesitinin uzunlukları toplamı **1.283,23 m**’dir. Bu ölçüm kavşak içi bağlantıları dışarıda bırakır ve K1 ile K4 merkezleri arasındaki mesafeyi göstermez.

| Sıra | Bağdat Caddesi ile kesişen yol | TLS kimliği | Ana + yan giriş şeridi | Ölçülen şerit |
|---|---|---|---:|---:|
| K1 | Ethem Efendi Caddesi | `cluster_13258099131_13258099138_13369351279_455860508` | 3 + 1 | 4 |
| K2 | Caddebostan İskele Sokağı | `2434635741` | 3 + 1 | 19 |
| K3 | Ömerpaşa Sokağı | `455860502` | 3 + 1 | 15 |
| K4 | Tütüncü Mehmet Efendi Caddesi / Prof. Dr. Hulusi Behçet Caddesi | `cluster_11270465771_2435301488` | 3 + 2 | 13 |

K2’de Çam Fıstığı çıkışı ayrı bir düğümdedir ve K2 sinyalinin kontrolü dışındadır. Vezir Sokağı hedefler arasında yer almaz. Diğer iki TLS (`455860474`, `455860506`) adaptif olarak yönetilmez.

K2, K3 ve K4’te bazı giriş şeritleri 2 metreden kısadır. [Collector](services/sumo_bridge/collector.py), doğrudan kontrol edilen **17 giriş şeridinden** başlayarak geriye doğru 150 metreyi hedefler. Tek öncülü veya birden çok öncül varsa düz bağlantıları izler. Başka bir sinyalin kontrol ettiği şeride geçmez ve aynı şeridi iki kez saymaz. Şeritleri bütün olarak aldığı için kapsam 150 metreyi aşabilir veya daha erken bitebilir. Deneylerde üst akışla birlikte **51 şerit** ölçülmüştür.

[Kavşak haritası](sumo/network/intersections_map.png) · [Giriş yolları, uzunluklar ve bağlantılar](sumo/network/intersections_report.md)

Harita verileri © [OpenStreetMap katkıda bulunanları](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

<a id="kontrol"></a>
## 6. Sinyal programları ve karar mekanizması

### Faz süreleri

[Program üreticisi](sumo/signals/build_signals.py) ağdaki faz durumlarını ve sırayı korur. [Sinyal dosyasında](sumo/signals/bagdat.add.xml) dört TLS için toplam 12 statik program vardır. `fixed` temel planı kullanır. `main_priority` ana yola, `side_priority` yan yola diğer yönden 5 saniye yeşil aktarır. Adaptive çalışma modu bu üç program arasında seçim yapar.

Süreler saniye cinsinden **birinci yeşil / sarı / ikinci yeşil / sarı** sırasındadır. Bazı hareketler fazlar arasında yeşil kalabildiği için yön sütunu, süresi değiştirilen baskın hareketi gösterir.

| TLS | Yeşil faz sırası | fixed | main_priority | side_priority |
|---|---|---|---|---|
| K1 | Ana → yan | 39 / 6 / 39 / 6 | 44 / 6 / 34 / 6 | 34 / 6 / 44 / 6 |
| K2 | Ana → yan | 42 / 3 / 42 / 3 | 47 / 3 / 37 / 3 | 37 / 3 / 47 / 3 |
| K3 | Yan → ana | 40 / 5 / 40 / 5 | 35 / 5 / 45 / 5 | 45 / 5 / 35 / 5 |
| K4 | Yan → ana | 39 / 6 / 39 / 6 | 34 / 6 / 44 / 6 | 44 / 6 / 34 / 6 |

Her planın tanımlı çevrimi **90 saniye** ve başlangıç ofseti **0 saniyedir**. Sarı süreleri değişmez. [Actuator](services/sumo_bridge/actuator.py) faz durum dizileri aynıysa mevcut fazı korur ve geçen süreyi yeni faz süresinden düşer. Kalan süreyi sıfırın altına indirmez. Diziler farklıysa yeni çevrimin ilk fazına geçilmesini bekler.

### Şeritlerden pencere göstergelerine

| Collector alanı | Ölçüm |
|---|---|
| `vehicle_count` | Şeritteki araç sayısı |
| `queue_length` | Duran araç sayısı |
| `waiting_time` | Şeritteki araçların toplam anlık beklemesi (sn) |
| `mean_speed` | Şerit ortalama hızı (m/s) |
| `occupancy` | Şerit doluluk oranı, panoda yüzdeye çevrilir |
| `program_id` | TraCI’den okunan aktif program |

[Bridge](services/sumo_bridge/main.py), koşum başlangıcına simülasyonda geçen zamanı ekleyerek `event_time` üretir. [Spark işi](services/stream_processor/job.py) koşum ve kavşak bazında 60 saniyelik pencereleri 30 saniye kaydırır. Watermark 30 saniyedir. Mikro paket tetikleme aralığı duvar saatinde 2 saniyedir.

- Ana ve yan yön için ayrı ayrı **kuyruk** = yönün tüm şerit ve adımlarındaki `queue_length` toplamı / pencere adım sayısı. Adım sayısı ilk ve son simülasyon zamanının farkından ve örnekleme aralığından hesaplanır.
- **Bekleme** = aynı yöndeki `waiting_time` toplamı / `vehicle_count` toplamı. Payda sıfırsa gösterge 0 olur. Bu değer bir aracın yolculuk boyunca biriken toplam beklemesinden farklıdır.
- **Hız** = araç bulunan şerit-adım kayıtlarının aritmetik hız ortalaması. Geçerli hız yoksa 0 kullanılır. **Doluluk** tüm şerit-adım kayıtlarının ortalamasıdır. Hız ve doluluk kavşak genelinde hesaplanır.
- Kuyruk, bekleme ve hız iki, doluluk dört ondalığa yuvarlanır. Pencerenin son simülasyon anındaki program saklanır.

### Eşikler ve program seçimi

[Karar servisi](services/decision_service/logic.py), [settings.yaml](config/settings.yaml) içindeki yön eşiklerini kavşak ayarlarıyla birleştirir. Hücrelerde **MEDIUM / HIGH** eşikleri verilmiştir.

| Kapsam | Ana kuyruk (araç) | Ana bekleme (sn) | Yan kuyruk (araç) | Yan bekleme (sn) |
|---|---|---|---|---|
| Varsayılan | 8 / 15 | 30 / 60 | 4 / 6 | 30 / 60 |
| K1 | 4,9 / 6,3 | 10,3 / 15 | 1 / 2 | 10 / 15 |
| K2 | 2,8 / 3,6 | 10 / 15 | 1 / 2 | 10 / 15 |
| K3 | 3,6 / 4,6 | 10 / 15 | 1 / 2 | 10 / 15 |
| K4 | 18 / 22,9 | 16,8 / 17,5 | 1,4 / 2,2 | 10,7 / 15 |

Kalibrasyonda normal/fixed koşumlarının üç seed’inden kavşak başına 357 tam pencere kullanıldı. MEDIUM için p75, HIGH için p90 alındı. Alt sınırlar kuyrukta 1 / 2 araç, beklemede 10 / 15 saniyedir.

1. Yönün seviyesi, kuyruk ve bekleme seviyelerinin en yükseğidir. Düşüşte %15 histerezis uygulanır. Korunan seviyenin eşiği 0,85 ile çarpılır.
2. İki yöndeki en yüksek seviye LOW ise hedef `fixed`, MEDIUM ise mevcut plandır. Tek yön HIGH ise o yöne öncelik verilir.
3. İki yön de HIGH ise her yön için `max(kuyruk / HIGH_kuyruk, bekleme / HIGH_bekleme)` hesaplanır. Büyük değer öncelik alır, eşitlikte ana yol seçilir.
4. Yeni hedefin iki ardışık pencerede görülmesi ve önceki değişim kararından en az 120 simülasyon saniyesi geçmesi gerekir. Eski veya yinelenen pencereler atlanır.
5. `fixed` modunda [servis](services/decision_service/main.py) durumu yayımlar ve komut göndermez. `adaptive` modunda yalnızca `switch` kararı komut üretir. Uygulama sonucunu Bridge ayrıca bildirir.

<a id="senaryolar"></a>
## 7. Trafik senaryoları

Talep değerleri araç/saat cinsinden deney girdileridir. Sahada sayım yapılmadı. `main_surge` yalnızca ana koridora 600 araç ekler. `side_inflow` ana girişi sabit tutup beş yan yolun talebini iki katına çıkarır.

| Rota | normal | main_surge | side_inflow |
|---|---:|---:|---:|
| `route_main` | 900 | 1500 | 900 |
| `route_k1_ethem` | 150 | 150 | 300 |
| `route_k2_iskele` | 150 | 150 | 300 |
| `route_k3_omerpasa` | 150 | 150 | 300 |
| `route_k4_tutuncu` | 150 | 150 | 300 |
| `route_k4_hulusi` | 100 | 100 | 200 |
| **Toplam** | **1600** | **2200** | **2300** |

[Rota üreticisi](sumo/routes/build_routes.py) her rota için `round(oran × süre / 3600)` araç oluşturur. Sıfırdan başlayan rota indeksiyle `random.Random(seed * 100 + rota_indeksi)` başlatılır. Araç başına bir `randrange(duration)` çağrısıyla 0–3599 arasında kalkış saniyesi seçilir. Sıralama kalkış saniyesi, rota indeksi ve araç indeksine göredir. Araçlar `departLane="best"` ile tanımlanır.

Üç senaryo ve **11, 22, 33** seed değerleri için dokuz hazır [rota dosyası](sumo/routes/) vardır. Mod üretime girmez. Böylece her fixed/adaptive çifti aynı araçları ve planlanan kalkışları kullanır. [Ortak SUMO yapılandırması](sumo/bagdat.sumocfg) ağ ve sinyal dosyalarını yükler. [Bridge](services/sumo_bridge/simulation.py) koşum sırasında `sumo/routes/{scenario}/seed_{seed}.rou.xml` yolunu ve seed’i verir.

<a id="kurulum"></a>
## 8. Gereksinimler ve kurulum

- **Yayımlanmış sonuçları okumak** için GitHub’daki tablolar ve PNG’ler yeterlidir.
- **Analiz, grafik ve testler** için host üzerinde Python 3.11 ve proje bağımlılıklarını kurun. Ham veriden analiz ve CSV’den grafik üretimi Docker gerektirmez.
- **Canlı akış ve yeni deneyler** için Linux konteynerlerini çalıştırabilen Docker Desktop veya Docker Engine ve Compose eklentisi gerekir. Servis bağımlılıkları image içinde kurulur. Deney yöneticisi host üzerinde Python ve PyYAML kullanır.

### Klonlama

```bash
git clone --branch main <depo-adresi> yazlab_1_traffic_project
cd yazlab_1_traffic_project
```

Aşağıdaki komutları depo kökünde çalıştırın. Ağ, sinyal ve rota dosyaları hazırdır.

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "import traci, sumolib"
.\.venv\Lib\site-packages\sumo\bin\sumo.exe --version
```

Temiz Windows kurulumunda testler SUMO’yu otomatik buldu. XML şemalarına erişim sorunu yaşarsanız yalnızca geçerli PowerShell oturumunda şu ayarı kullanın.

```powershell
$env:SUMO_HOME = (Resolve-Path ".\.venv\Lib\site-packages\sumo").Path
```

### Linux ve macOS

Aşağıdaki eşdeğer kurulum adımları için Python 3.11, venv ve platforma uygun SUMO paketleri gerekir. Bu platformlarda temiz kurulum ayrıca doğrulanmadı.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -c "import traci, sumolib"
```

Sonraki PowerShell komutlarında Python yolunu `.venv/bin/python` ile değiştirin ve dosya yollarında `/` kullanın.

### Docker ve ortam ayarları

Compose ile deney yöneticisi kökteki `.env` dosyasını kullanır. Bu sürümde dosya Git tarafından takip edilir. Image etiketleri, Kafka bağlantısı ve topic adları, ClickHouse veritabanı ve erişimi, Grafana eklentisi, yönetici erişimi ve host portları kurulumla uyumlu olmalıdır. Gerçek erişim bilgilerini Git’e veya loglara eklemeyin. Yöneticinin ClickHouse bağlantısı için dosyayı doğrudan okuduğunu dikkate alın.

```powershell
docker version
docker compose version
docker compose config --quiet
docker compose ps -a
```

Varsayılan host portları Kafka için `29092`, ClickHouse HTTP için `8123`, Grafana için `3001`’dir. Aynı adlarda etkin servisler varsa yeni ortamı başlatmadan [çakışma notlarını](#sorunlar) okuyun.

<a id="calistirma"></a>
## 9. Sistemi çalıştırma

> Deney yöneticisi servisleri yeniden oluşturabilir ve aynı senaryo, mod ve seed dizinine tekrar yazabilir. Başka bir deney devam ederken çalıştırmayın. Saklamak istediğiniz sonuçları önceden arşivleyin.

### Altyapı ve hazır olma kontrolü

İlk kurulumda altyapıyı ayrı kontrol etmek için aşağıdaki komutları kullanabilirsiniz. Deney yöneticisi de bu servisleri başlatır.

```powershell
docker compose up -d kafka kafka-init clickhouse grafana
docker compose ps -a
docker compose logs --tail 60 kafka-init clickhouse grafana
```

Kafka ile ClickHouse için `healthy`, `kafka-init` için `Exited (0)` beklenir. İlk açılışta image ve Grafana eklentisi için ağ erişimi gerekir.

### Tek koşum

Aşağıdaki örneklerin **her biri ayrı bir deneydir**. Karşılaştırma için ilk iki komutu sırayla çalıştırın. Üçüncü komut farklı senaryo ve seed seçimini gösterir.

```powershell
.\.venv\Scripts\python.exe -X utf8 experiments/run_experiments.py --scenarios normal --modes fixed --seeds 11
.\.venv\Scripts\python.exe -X utf8 experiments/run_experiments.py --scenarios normal --modes adaptive --seeds 11
.\.venv\Scripts\python.exe -X utf8 experiments/run_experiments.py --scenarios side_inflow --modes adaptive --seeds 22
```

Yönetici üç yerel image’ı derler, Bridge dışındaki altı servisi başlatır ve karar servisini güncel ayarlarla yeniden oluşturur. Her koşum öncesi Spark’ı boş checkpoint ile yeniden başlatır. Böylece önceki hızlandırılmış koşumun watermark değeri yeni olayları geç kalmış saymaz. Spark hazır olunca tek bir geçici Bridge konteynerini `docker compose run --rm --no-deps sumo-bridge` ile çalıştırır. Yönetici çalışırken ayrıca Bridge başlatmayın. [Hızlı başlangıçtaki](#hizli) `docker compose up -d` Bridge’i de çalıştırdığı için o koşumun bitmesini bekledikten sonra yöneticiyi başlatın.

İkinci terminalde servisleri izleyin. Spark için `indicators akışı hazır`, karar servisi için `karar servisi başladı` mesajını arayın. Bridge’in koşum kimliği ve ilerlemesi yöneticinin terminalinde görünür.

```powershell
docker compose ps -a
docker compose logs -f --tail 60 stream-processor decision-service grafana
```

Log takibinden Ctrl+C ile çıkabilirsiniz. Koşum tamamlanıp dosyalar yazıldıktan sonra yalnızca bu kuruluma ait servisleri durdurmak için aşağıdaki komutu kullanın. Konteynerler ve volume’lar korunur.

```powershell
docker compose stop
```

### SUMO arayüzü ile izleme

Araçları ve ışıkları görsel olarak izlemek için Bridge host üzerinde `--gui` seçeneğiyle çalıştırılabilir. Altyapı Docker’da çalışırken Spark önce yeniden oluşturulur, `indicators akışı hazır` mesajından sonra Bridge başlatılır. `sumo-gui` penceresinde simülasyon karar servisinin komutlarıyla birlikte ilerler.

```powershell
docker compose up -d --force-recreate stream-processor
docker compose logs -f stream-processor   # "indicators akışı hazır" görününce Ctrl+C
$env:KAFKA_BOOTSTRAP = "localhost:29092"
.\.venv\Scripts\python.exe -X utf8 services/sumo_bridge/main.py --scenario main_surge --mode adaptive --seed 11 --gui
```

Linux ve macOS’ta aynı adımlar şu biçimdedir. macOS’ta `sumo-gui` için [XQuartz](https://www.xquartz.org/) gerekir (`brew install --cask xquartz`). Kurulumdan sonra oturum yeniden açılmadıysa XQuartz elle başlatılır ve `DISPLAY` tanımlanır.

```bash
open -a XQuartz && export DISPLAY=:0      # yalnızca macOS
KAFKA_BOOTSTRAP=localhost:29092 .venv/bin/python services/sumo_bridge/main.py --scenario main_surge --mode adaptive --seed 11 --gui
```

Bu koşum da çıktısını `results/raw/<senaryo>/<mod>/seed_<n>/` dizinine yazar ve aynı tabloya yazdığı için Grafana panosunda da izlenir.

![SUMO arayüzünde Bağdat Caddesi koridoru](docs/screenshots/sumo_corridor.png)

![K4’te kırmızı ışıkta biriken ana yol kuyruğu](docs/screenshots/sumo_k4_queue.png)

<a id="grafana"></a>
## 10. Grafana ile izleme

[Grafana’yı açın](http://localhost:3001) ve kurulumdaki hesapla oturum açın. **Traffic → Bağdat Caddesi — Trafik Yönetimi** panosunda `run_id` listesinden Bridge’in yazdığı kimliği seçin. Kimlik biçimi `{scenario}_{mode}_s{seed}_{start_epoch_ms}` şeklindedir.

[Veri kaynağı](grafana/provisioning/datasources/clickhouse.yml) UID’si `clickhouse`, [pano](grafana/dashboards/traffic.json) UID’si `bagdat-traffic` değerindedir. Grafana açılışta provisioning dosyalarını yükler. [Dosya sağlayıcısı](grafana/provisioning/dashboards/dashboards.yml) panoyu `Traffic` klasörüne yerleştirir. Geçmiş deneylerin CSV özetleri tek başına canlı panoyu doldurmaz. İlgili koşum ClickHouse’ta bulunmalıdır.

| Panel grubu | Adet | Gösterim |
|---|---:|---|
| Kavşak yoğunluğu | 4 | K1–K4 seviyeleri |
| Aktif program | 4 | SUMO’dan ölçülen program |
| Kuyruk ve bekleme | 8 | Kavşak başına iki grafik, araç ve saniye |
| Program zaman çizelgesi | 1 | Sinyal geçişleri |
| Kontrol aksiyonları | 1 | Uygulama sonuçları |
| Gecikmeler | 2 | Kontrol ve uçtan uca, ms |
| Kayıt hızı | 1 | ClickHouse’a saniyede alınan kayıt |
| Son verinin yaşı | 1 | Son yazımdan itibaren geçen saniye |
| Hız | 1 | m/s × 3,6 ile km/h |
| Doluluk | 1 | Oran × 100 ile yüzde |
| **Toplam** | **24** | |

![Sinyal programı geçişleri ve kontrol aksiyonları](docs/screenshots/grafana_control_timeline.png)

Yukarıdaki görüntüler `normal_adaptive_s11` koşumu sırasında alınmıştır. Panonun tamamı [grafana_dashboard.png](docs/screenshots/grafana_dashboard.png) dosyasındadır. Deney listesi en yeni koşum başta olacak şekilde sıralanır. Belirli bir koşum adres çubuğundan da açılabilir: `http://localhost:3001/d/bagdat-traffic?var-run_id=<run_id>`.

Pano varsayılan olarak `now-15m` ile `now+1h` arasını gösterir. Simülasyon 10× hızda ilerlediği için pencere bitişleri duvar saatinin ilerisinde olabilir. Eski koşumlarda başlangıçtan hemen öncesini ve başlangıçtan bir saat sonrasını kapsayan mutlak aralık seçin. Bu aralık hem olay zamanını hem gerçek uygulama ve ClickHouse yazım zamanlarını içermelidir. Kontrol uygulanmayan aralıklarda aksiyon ve gecikme panelleri boş kalabilir.

<a id="deney"></a>
## 11. Deney yöntemi ve ham çıktılar

Üç senaryo × iki mod × üç seed = **18 koşum**. Her koşum 3.600 simülasyon saniyesi sürer. Adım ve yayın aralığı birer simülasyon saniyesidir. Hedef hız 10× olduğundan yalnızca simülasyon bölümü yaklaşık altı dakika sürer. Hazırlık ve son kayıtların işlenmesi ayrıca zaman alır.

Tüm matrisi sıfırdan çalıştırmak için ilk komutu, mevcut sonuçları koruyarak eksik koşumları tamamlamak için ikinci komutu seçin.

```powershell
.\.venv\Scripts\python.exe -X utf8 experiments/run_experiments.py
.\.venv\Scripts\python.exe -X utf8 experiments/run_experiments.py --skip-existing
```

`--skip-existing` yalnızca `system_metrics.json` varlığına bakar. Diğer dosyaların tamlığını analiz aşamasında kontrol edin. `--no-build` önceden derlenmiş güncel image’lar varsa derlemeyi atlar. Yönetici aynı senaryo ve seed için modları art arda çalıştırır, ClickHouse sayaçlarının dengelenmesini bekler ve her koşum için `results/raw/<senaryo>/<mod>/seed_<n>/` dizinine sekiz dosya yazar.

| Dosya | İçerik |
|---|---|
| `tripinfo.xml` | Tamamlanan ve devam eden araçların yolculuk kayıtları |
| `summary.xml` | Adım bazlı araç, teleport ve çarpışma sayaçları |
| `queue.xml` | Şerit kuyruk uzunlukları |
| `run_meta.json` | Koşum kimliği, rota, şeritler, süre ve Bridge sayaçları |
| `system_metrics.json` | Kayıt, süreklilik, hız, gecikme ve program değişimi özetleri |
| `indicators.csv` | ClickHouse pencere göstergeleri |
| `states.csv` | Yoğunluk seviyeleri ve kararlar |
| `actions.csv` | Bildirilen uygulama sonuçları |

<a id="analiz"></a>
## 12. Analiz ve grafik üretimi

**Hazır CSV’lerden grafik üretmek** için yalnızca ikinci komut yeterlidir. İlk komut tüm ham deney klasörlerini gerektirir. Bu komutlar varsayılan hedeflerdeki sürümlenmiş çıktıları yeniler. Mevcut dosyaları korumak için ayrı çıktı dizinleri seçin ve grafik girdisini yeni özet dizinine yönlendirin.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 experiments/analyze_results.py --input-dir results/raw --output-dir results/summary
.\.venv\Scripts\python.exe -B -X utf8 experiments/plot_results.py --input-dir results/summary --output-dir results/figures --dpi 300
```

- [metrics_by_run.csv](results/summary/metrics_by_run.csv) 18 koşum için dört kimlik alanı ve 51 metrik içerir.
- [comparison.csv](results/summary/comparison.csv) üç senaryo için 153 senaryo-metrik karşılaştırması içerir.
- [comparison.md](results/summary/comparison.md) eşleşmeleri ve gecikmeleri özetler. Grafik scripti yalnızca iki CSV’yi okuyarak [13 PNG](results/figures/) üretir.

Varsayılan analiz eksik veya geçersiz matrisi reddeder. Kısmi çalışma için her iki komuta `--allow-partial` ekleyin ve ayrı dizin kullanın. Tek modlu koşumlar deney CSV’sinde kalır. Yalnızca iki modda da geçerli ölçümü olan aynı senaryo ve seed çiftleri karşılaştırılır.

### Metrikler nasıl okunur?

Her seed eşit ağırlıklıdır. Tablolarda aritmetik ortalama ± örneklem standart sapması (payda n−1) verilir. Tek çiftte standart sapma, sıfır fixed ortalamasında yüzde değişim tanımsızdır. Eksik değerler boş kalır. Gerçek sıfırlar korunur.

- F, eşleşmiş fixed ortalaması, A ise adaptive ortalamasıdır. İşaretli fark A − F, mutlak değişim bu farkın büyüklüğüdür.
- Süre ve kuyruk gibi düşük değerin tercih edildiği ölçülerde iyileşme = `100 × (F − A) / F`.
- Tamamlanan araç gibi yüksek değerin tercih edildiği ölçülerde iyileşme = `100 × (A − F) / F`.
- Yolculuk sürelerine yalnızca yola çıkmış, varmış ve ağdan zorla çıkarılmamış araçlar katılır. Tamamlanma oranı `100 × arrived / inserted` olarak hesaplanır.
- SUMO ağ kuyruğu, her adımda tüm raporlanan şeritlerin `queueing_length` değerlerinin metre cinsinden toplamıdır. Boş adımlar sıfırdır. Ortalama ve maksimum bu toplamlar üzerinden hesaplanır. Grafana’daki kuyruk ise yaklaşım başına duran araç sayısına dayanır.

<a id="sonuclar"></a>
## 13. Trafik sonuçları

### Tamamlanan yolculuklarda bekleme

| Senaryo | Fixed (sn) | Adaptive (sn) | İyileşme |
|---|---:|---:|---:|
| Normal | 55,03 ± 0,55 | 43,97 ± 12,92 | %20,10 |
| Ana yol artışı | 59,66 ± 0,63 | 49,89 ± 4,33 | %16,39 |
| Yan yol artışı | 52,39 ± 0,22 | 47,56 ± 4,58 | %9,23 |

![Ortalama bekleme süreleri ve örneklem standart sapmaları](results/figures/02_mean_waiting_time.png)

### Yolculuk süresi ve ağ kuyruğu

| Senaryo | Yolculuk fixed (sn) | Yolculuk adaptive (sn) | Ortalama kuyruk fixed (m) | Ortalama kuyruk adaptive (m) |
|---|---:|---:|---:|---:|
| Normal | 173,44 ± 0,73 | 158,81 ± 15,92 | 189,30 ± 2,92 | 147,84 ± 48,06 |
| Ana yol artışı | 185,01 ± 0,90 | 171,93 ± 5,41 | 306,60 ± 3,15 | 250,55 ± 25,58 |
| Yan yol artışı | 167,07 ± 0,31 | 161,18 ± 5,15 | 272,37 ± 2,79 | 246,43 ± 24,82 |

| İyileşme | Normal | Ana yol artışı | Yan yol artışı |
|---|---:|---:|---:|
| Yolculuk süresi | %8,43 | %7,07 | %3,53 |
| Zaman kaybı | %18,69 | %15,01 | %7,83 |
| Ortalama ağ kuyruğu | %21,90 | %18,28 | %9,53 |
| Maksimum ağ kuyruğu | %0,93 | %4,96 | %3,26 |

### Ortalama hız ve duruş sayısı

Analiz scripti bu iki ölçümü tamamlanan yolculukların `tripinfo.xml` kayıtlarından `mean_speed_kmh` ve `mean_stops` adlarıyla üretir. Hız her yolculukta `routeLength / duration` oranının km/sa karşılığı, duruş sayısı SUMO’nun `waitingCount` alanıdır. Hızda artış, duruşta azalma iyileşmedir.

| Senaryo | Hız fixed (km/sa) | Hız adaptive (km/sa) | Artış | Duruş fixed | Duruş adaptive | Azalma |
|---|---:|---:|---:|---:|---:|---:|
| Normal | 28,99 ± 0,09 | 31,55 ± 2,80 | %8,82 | 2,13 ± 0,02 | 1,70 ± 0,36 | %19,89 |
| Ana yol artışı | 27,57 ± 0,12 | 29,51 ± 0,83 | %7,05 | 2,34 ± 0,02 | 2,03 ± 0,10 | %13,51 |
| Yan yol artışı | 29,19 ± 0,04 | 30,15 ± 0,74 | %3,28 | 2,03 ± 0,02 | 1,88 ± 0,12 | %7,36 |

![Dokuz trafik metriğinde adaptif kontrolün etkisi](results/figures/08_traffic_improvement.png)

### Eşleştirilmiş bekleme sonuçları

| Senaryo | Seed | Fixed (sn) | Adaptive (sn) | İyileşme |
|---|---:|---:|---:|---:|
| normal | 11 | 54,56 | 44,34 | %18,73 |
| normal | 22 | 55,63 | 56,69 | **−%1,90** |
| normal | 33 | 54,89 | 30,87 | %43,76 |
| main_surge | 11 | 59,05 | 44,90 | %23,97 |
| main_surge | 22 | 60,32 | 52,61 | %12,78 |
| main_surge | 33 | 59,62 | 52,15 | %12,53 |
| side_inflow | 11 | 52,40 | 52,84 | **−%0,84** |
| side_inflow | 22 | 52,60 | 44,84 | %14,76 |
| side_inflow | 33 | 52,17 | 44,99 | %13,77 |

Dokuz çiftin yedisinde hem bekleme hem ortalama ağ kuyruğu azaldı. Normal seed 22 ve yan yol artışı seed 11’de bekleme arttı. Aynı çiftlerde ortalama kuyruk da sırasıyla %1,20 ve %0,67 arttı. Ana yol artışında üç seed’in tamamında iki ölçüm de iyileşti.

### Yolculuk tamamlama

Aşağıdaki sayılar üç seed’in toplamıdır. Planlanan araç sayısı her iki modda aynıdır.

| Senaryo | Mod başına planlanan | Fixed tamamlanan | Adaptive tamamlanan | Fark |
|---|---:|---:|---:|---:|
| Normal | 4.800 | 4.590 | 4.589 | −1 |
| Ana yol artışı | 6.600 | 6.257 | 6.281 | +24 |
| Yan yol artışı | 6.900 | 6.601 | 6.618 | +17 |
| **Toplam** | **18.300** | **17.448** | **17.488** | **+40** |

Normal trafikte ortalama bekleme düşerken tamamlanan yolculuk sayısı bir azaldı. İki yüksek talep senaryosunda toplam 41 ek yolculuk tamamlandı. Böylece adaptif modda koşum sonlarında ağda kalan toplam araç sayısı 852’den 812’ye düştü.

<a id="performans"></a>
## 14. Sistem performansı

18 koşumda **18 saat simülasyon zamanı** ve **36.600 planlanan araç** gözlemlendi. SUMO özetlerinde teleport ve çarpışma sayıları sıfırdı.

- Her koşumda 51 şerit × 3.600 adım = 183.600 kayıt gönderildi. Toplam **3.304.800 gönderilen ve 3.304.800 saklanan kayıt** için sayaç farkı sıfırdı. Ölçülen adım sürekliliği %100’dü. Ham Kafka mesajlarının içerikleri tek tek karşılaştırılmadı.
- Her koşumdaki 476 gösterge kaydının 468’i 60 adımlı, sekizi kısa sınır pencereleriydi. Toplam **8.568 gösterge kaydı** oluştu.
- Adaptive koşumlarda 349 program değişikliği kararı ve **341 başarılı uygulama** kaydedildi. Kayıtlı başarısız uygulama sayısı sıfırdı. Uygulama kaydı bulunmayan sekiz kararın tamamı ilgili koşumun kayıtlı bitişinden sonra üretildi. Bu sekiz kararın uygulanma sonucu doğrulanamadı.
- Normal, ana yol artışı ve yan yol artışı senaryolarında sırasıyla 87, 130 ve 124 değişiklik uygulandı. Fixed koşumlarda uygulama yoktu.

### Adaptive gecikmeleri

| Senaryo | E2E ort. (ms) | E2E p95 ort. (ms) | Kontrol ort. (ms) | Kontrol p95 ort. (ms) |
|---|---:|---:|---:|---:|
| Normal | 6677,33 | 7332,33 | 60,67 | 105,00 |
| Ana yol artışı | 6994,33 | 8040,33 | 61,00 | 102,00 |
| Yan yol artışı | 6817,67 | 7741,67 | 55,33 | 104,67 |

Uçtan uca (E2E) süre, pencerenin en yeni ham kaydının üretiminden uygulamaya kadar geçer. Kontrol süresi komutun üretilmesiyle başlar. İkisi de duvar saatiyle ölçülür. Her p95 sütunu üç koşumun ayrı p95 değerlerinin aritmetik ortalamasıdır. Tüm olaylar tek dağılımda birleştirilmedi. Fixed modda komut uygulanmadığı için bu süreler tanımsızdır. Boş hücreler sıfır gecikme anlamına gelmez.

![Adaptive modda kontrol ve uçtan uca gecikme](results/figures/12_control_and_e2e_latency.png)

<a id="testler"></a>
## 15. Testler ve doğrulama

Temiz Windows klonunda `8de6f10` sürümüyle 75 ana test ve 469 alt test geçti. Hız ve duruş metrikleri eklendikten sonra beş dosya macOS’ta yeniden çalıştırıldı ve **76 ana test ile 469 alt test geçti**. Başarısız veya atlanan test yoktu. Sonraki `52feee4` commit’i yalnızca üç analiz çıktısı ve 13 grafik ekledi. 18 koşumun tamamı analiz edildi. Aynı ortamda geçici bir dizine yapılan ikinci üretimde 16 dosyanın SHA-256 değerleri birebir eşleşti.

| Test dosyası | Kapsam | Ana test | Alt test |
|---|---|---:|---:|
| [test_signals.py](sumo/signals/tests/test_signals.py) | Fazlar, program üretimi ve SUMO yükleme | 18 | 60 |
| [test_actuator.py](sumo/signals/tests/test_actuator.py) | Gerçek SUMO ve TraCI ile program geçişleri | 14 | 345 |
| [test_routes.py](sumo/routes/tests/test_routes.py) | Deterministik üretim ve dokuz rota koşumu | 7 | 33 |
| [test_analyze_results.py](experiments/tests/test_analyze_results.py) | XML, istatistik, eşleştirme ve CLI hata yönetimi | 23 | 31 |
| [test_logic.py](services/decision_service/tests/test_logic.py) | Eşikler, histerezis ve program seçimi | 14 | 0 |

Testler canlı Docker servisleri gerektirmez. Sinyal, Actuator ve rota testleri yerel SUMO kullanır.

Canlı uçtan uca doğrulama macOS üzerinde Docker Desktop ile yapıldı. 18 koşumun tamamı hatasız tamamlandı ve her koşumda gönderilen ve saklanan kayıt sayıları eşleşti. Yalnızca `docker compose up -d` çalıştırıldığında Bridge, Spark sağlık kontrolünden geçtikten sonra kendiliğinden başladı ve Grafana panosu canlı olarak doldu.

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short sumo/signals/tests/test_signals.py
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short sumo/signals/tests/test_actuator.py
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short sumo/routes/tests/test_routes.py
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short experiments/tests/test_analyze_results.py
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short services/decision_service/tests/test_logic.py
```

<a id="sorunlar"></a>
## 16. Sorun giderme

| Belirti | Kontrol ve çözüm |
|---|---|
| Docker Engine yanıt vermiyor | Docker Desktop veya Engine’i açın. `docker version` çıktısında sunucu bölümünü kontrol edin. |
| Bellek baskısı veya kapanan servisler | `docker stats --no-stream` ile kullanımı inceleyin. Yaklaşık 2,76 GiB Docker belleğinde mevcut ortamın yanına ikinci bir kurulum başlatılamadı. Bu gözlem bir minimum RAM şartı belirlemez. |
| SUMO veya XSD bulunamıyor | Proje yorumlayıcısını, SUMO sürümünü ve `SUMO_HOME` altındaki `bin` ile `data/xsd` dizinlerini kontrol edin. |
| Port veya konteyner adı çakışıyor | `docker ps -a` ile mevcut ortamı bulun. Ayrı proje adı tek başına sabit `container_name` ve portları değiştirmez. Paralel kurulumda bunları, Kafka dış listener’ını ve veri alanlarını birlikte ayırın. |
| Kafka veya ClickHouse hazır değil | Sağlık durumlarını ve `kafka-init` çıkış kodunu inceleyin. Hata çözülmeden Bridge başlatmayın. |
| Gösterge veya karar yok | Spark ve karar servisi loglarını kontrol edin. Spark yeni mesajlardan başladığı için hazır olmadan ölçüm yayımlamayın. Elle art arda koşum yapıyorsanız her koşumdan önce `docker compose up -d --force-recreate stream-processor` çalıştırın, aksi halde önceki koşumun watermark değeri yeni kayıtları geç kalmış sayar. |
| `sumo-gui` açılmıyor | macOS’ta XQuartz kurulu ve açık olmalı, `DISPLAY=:0` tanımlı olmalıdır. Arayüz isteğe bağlıdır, Docker akışı arayüz olmadan çalışır. |
| Grafana boş | Doğru `run_id` seçin, ClickHouse’ta koşumun bulunduğunu ve zaman aralığının hem olay hem duvar saatini kapsadığını doğrulayın. |
| Ham sonuçlar bulunamıyor | Temiz klonda yalnızca özetler ve grafikler vardır. Arşiv kullanıyorsanız `results/raw/raw/` şeklinde fazladan bir dizin oluşmadığını kontrol edin. |
| Analiz eksik matrisi reddediyor | Senaryo, mod, seed ve dosya kimliklerini kontrol edin. Eksik koşumları tamamlayın veya `--allow-partial` ile ayrı bir kısmi rapor oluşturun. |

<a id="sinirlar"></a>
## 17. Sınırlamalar ve gelecek çalışmalar

- Ağ gerçek harita verisine dayanır. Araç talebi sentetiktir ve saha uygulaması yapılmamıştır. Bulgular bu simülasyon yapılandırmasıyla sınırlıdır.
- Her senaryoda üç seed vardır. İstatistiksel anlamlılık ayrıca sınanmadı. Normal trafikte adaptive beklemenin standart sapması 12,92 sn, fixed beklemenin 0,55 sn’dir. Seed 33’teki büyük iyileşme normal ortalamasını belirgin biçimde etkiler.
- Eşikler normal/fixed koşumlarından kalibre edildiği için normal senaryo tamamen bağımsız bir doğrulama kümesi değildir. İki seed çiftinde bekleme ve kuyruk arttı. Faz uyumu ve ofsetin bu farkları açıklayabileceği henüz sınanmamış bir hipotezdir.
- Süre ortalamalarına yalnızca tamamlanan yolculuklar girer. Ağda kalan araçların dışarıda kalması seçim etkisi yaratabilir. Tamamlanma sayılarıyla birlikte yorumlayın.
- `side_inflow / fixed / seed 11` karar gecikmesi p95 değeri **14,589 saniyedir**. Bu koşumun başında dört kavşağın ilk pencerelerine ait 36 karar aynı saniyede üretildi. Bu durum, karar servisinin Kafka tüketici grubuna geç katılıp biriken pencereleri toplu işlemesiyle uyumludur. Bu kararlar dışarıda bırakıldığında p95 değeri 7,166 saniyedir. Fixed modda komut uygulanmadığı için trafik sonuçları etkilenmez. Kayıt analizde korundu.
- İkinci, izole Docker ortamında uçtan uca canlı doğrulama RAM yetersizliği nedeniyle tamamlanamadı. Temiz Windows kurulumu, otomatik testler ve arşiv analizi bu bağımsız canlı kontrolün yerine geçmez.

Gelecek çalışmalarda kalibrasyon dışı seed’lerle daha geniş deneyler, saha sayımlarıyla talep doğrulaması, kontrollü ofset denemeleri ve geç gelen kararlar için koşum sonu takibi önerilir.

<a id="kaynaklar"></a>
## 18. Kaynaklar

- [Eclipse SUMO belgeleri](https://sumo.dlr.de/docs/) ve [TraCI](https://sumo.dlr.de/docs/TraCI.html)
- [OpenStreetMap veri kaynağı ve atıf koşulları](https://www.openstreetmap.org/copyright)
- [Apache Kafka belgeleri](https://kafka.apache.org/documentation/)
- [Spark Structured Streaming 3.5.10 kılavuzu](https://spark.apache.org/docs/3.5.10/structured-streaming-programming-guide.html)
- [ClickHouse belgeleri](https://clickhouse.com/docs)
- [Grafana belgeleri](https://grafana.com/docs/grafana/latest/)

Harita verisinin ODbL koşulları yukarıda belirtilmiştir. Bu sürümde proje kodu için ayrı bir lisans dosyası bulunmuyor.
