# Bağdat Caddesi · Kavşak ve sinyal eşleştirmesi

Kadıköy yönünde **K1 Ethem Efendi → K2 Caddebostan İskele → K3 Ömerpaşa → K4 Tütüncü Mehmet Efendi / Hulusi Behçet** sırasıyla dört trafik ışığı denetleyicisi (TLS) izleniyor. Bu denetleyiciler 9 giriş yolundaki 17 şeritten başlayan 27 hareketi kontrol ediyor.

![Bağdat Caddesi üzerinde Kadıköy yönündeki dört statik TLS ve ayrı Çam Fıstığı çıkışı](intersections_map.png)

## Konumlar ve TLS kimlikleri

Koordinatlar [SUMO ağındaki](bagdat.net.xml) junction merkezlerinden alınmıştır. X ve Y, ağın yerel başlangıç noktasına göre metre cinsindendir. K1 ve K4 birleştirilmiş düğümlerdir. Haritada altı statik TLS arasından yalnızca [yapılandırmadaki](../../config/settings.yaml) dört hedef işaretlendi.

| Kod | Konum | Junction ve TLS ID | X (m) | Y (m) | Şerit | Hareket |
|---|---|---|---|---|---|---|
| K1 | Ethem Efendi Caddesi | `cluster_13258099131_13258099138_13369351279_455860508` | 1154,24 | 275,58 | 4 | 8 |
| K2 | Caddebostan İskele / Çam Fıstığı | `2434635741` | 993,09 | 376,55 | 4 | 5 |
| K3 | Ömerpaşa Sokağı | `455860502` | 750,90 | 544,07 | 4 | 6 |
| K4 | Tütüncü Mehmet Efendi / Hulusi Behçet | `cluster_11270465771_2435301488` | 340,66 | 816,95 | 5 | 8 |

**K2 ve Çam Fıstığı.** K2, Bağdat Caddesi ile Caddebostan İskele Sokağı girişlerini yönetir. K2’den çıkan `712255016#0` kesiti ayrı bir öncelikli düğüme (`455860510`) ulaşır. Buradan Çam Fıstığı Sokağı’na sağ dönüşün (`712255016#0_0 → 38521095#0_0`) bağlantı kaydında TLS ataması yoktur. Haritadaki turuncu işaret bu çıkışı gösterir.

**Vezir Sokağı** koridorda kalıyor ancak dört hedef arasında yer almıyor. K3 artık Ömerpaşa Sokağı’dır. Diğer iki TLS (`455860474` ve `455860506`) izleme kapsamı dışındadır.

## Ana ve yan yol girişleri

Bağdat Caddesi üzerindeki Kadıköy yönlü girişler ana yol olarak sınıflandırıldı. Her satırda aynı uzunluğa sahip şeritler birlikte gösterilir. Uzunluklar SUMO lane kayıtlarına aittir.

| Kod | Yön | Yol | Giriş edge ID | Şerit sayısı | Şerit başına uzunluk (m) |
|---|---|---|---|---|---|
| K1 | Ana | Bağdat Caddesi | `1081579823#0` | 3 | 105,85 |
| K1 | Yan | Ethem Efendi Caddesi | `712200603#1` | 1 | 229,10 |
| K2 | Ana | Bağdat Caddesi | `1548865817#1` | 3 | 1,01 |
| K2 | Yan | Caddebostan İskele Sokağı | `38520968#5` | 1 | 0,74 |
| K3 | Ana | Bağdat Caddesi | `712255019#1` | 3 | 42,74 |
| K3 | Yan | Ömerpaşa Sokağı | `-719481705#0` | 1 | 0,20 |
| K4 | Ana | Bağdat Caddesi | `712255020#2` | 3 | 0,69 |
| K4 | Yan | Tütüncü Mehmet Efendi Caddesi | `712196670#2` | 1 | 95,90 |
| K4 | Yan | Prof. Dr. Hulusi Behçet Caddesi | `172701952#7` | 1 | 48,12 |

**Kuyruk ölçümü.** K2’nin dört giriş şeridi, K3’ün Ömerpaşa giriş şeridi ve K4’ün üç ana yol şeridi 2 metreden kısadır. [Collector](../../services/sumo_bridge/collector.py), TLS’nin kontrol ettiği giriş şeritlerinden başlayarak araçların geldiği yönde üst akış şeritlerini de izler. [Yapılandırmada](../../config/settings.yaml) `simulation.approach_length` değeri 150 metredir. Üst akış şeritleri girişin ana yol veya yan yol sınıfını korur. `approach_length` sıfır olduğunda yalnızca doğrudan kontrol edilen şeritler ölçülür. Collector tek öncül varsa onu, birden fazla öncül varsa yalnızca düz bağlantıları izler. Başka bir sinyalin kontrol ettiği şeride geçmez ve aynı şeridi iki kez saymaz. Şeritler bütünüyle ölçüme katıldığı için izlenen mesafe 150 metreyi aşabilir veya başka bir sinyalde daha erken bitebilir. Bu yaklaşım K2, K3 ve K4’te kısa girişlerin gerisindeki kuyruğun eksik sayılma riskini azaltır. Ölçüm doğruluğu henüz araçlı deneyle değerlendirilmedi.

## Sinyal programları

Dört hedefte de program kimliği `0`, türü `static`. Fazlar XML sırasındadır. Her durum dizisi aşağıdaki hareket tablolarında verilen sıfır tabanlı linkIndex ile okunur. G öncelikli yeşil, g yol vermeli yeşil, y sarı ve r kırmızıdır. Süreler ağdaki programlara aittir. Sahadaki süreler doğrulanmadı.

| Kod | Fazlar (s ve durum) | Çevrim (s) |
|---|---|---|
| K1 | 39 `rrrGGGGG` → 6 `rrrGyyyy` → 39 `GGgGrrrr` → 6 `yyyGrrrr` | 90 |
| K2 | 42 `GGGrr` → 3 `yyyrr` → 42 `rrrGG` → 3 `rrryy` | 90 |
| K3 | 40 `GgGrrr` → 5 `yyGrrr` → 40 `rrGGGG` → 5 `rrGyyy` | 90 |
| K4 | 39 `GgrrrrGg` → 6 `yyrrrryy` → 39 `rrGGGGrr` → 6 `rryyyyrr` | 90 |

## TLS kontrollü şerit hareketleri

Şerit kimliğinin sonundaki alt çizgiyi izleyen sayı şerit indeksidir. Dönüşler SUMO connection kayıtlarının dir alanından alınmıştır.

### K1 · Ethem Efendi Caddesi

| linkIndex | Giriş şeridi | Hareket | Çıkış şeridi | Çıkış yolu |
|---|---|---|---|---|
| 0 | `712200603#1_0` | Sağ | `712255015#0_0` | Bağdat Caddesi |
| 1 | `712200603#1_0` | Düz | `172701951#1_0` | Erenköy Camii Sokağı |
| 2 | `712200603#1_0` | U dönüşü | `-712200603#1_0` | Ethem Efendi Caddesi |
| 3 | `1081579823#0_0` | Sağ | `-712200603#1_0` | Ethem Efendi Caddesi |
| 4 | `1081579823#0_0` | Düz | `712255015#0_0` | Bağdat Caddesi |
| 5 | `1081579823#0_1` | Düz | `712255015#0_1` | Bağdat Caddesi |
| 6 | `1081579823#0_2` | Düz | `712255015#0_2` | Bağdat Caddesi |
| 7 | `1081579823#0_2` | Sol | `172701951#1_0` | Erenköy Camii Sokağı |

### K2 · Caddebostan İskele / Çam Fıstığı

| linkIndex | Giriş şeridi | Hareket | Çıkış şeridi | Çıkış yolu |
|---|---|---|---|---|
| 0 | `1548865817#1_0` | Düz | `712255016#0_0` | Bağdat Caddesi |
| 1 | `1548865817#1_1` | Düz | `712255016#0_1` | Bağdat Caddesi |
| 2 | `1548865817#1_2` | Düz | `712255016#0_2` | Bağdat Caddesi |
| 3 | `38520968#5_0` | Sol | `712255016#0_1` | Bağdat Caddesi |
| 4 | `38520968#5_0` | Sol | `712255016#0_2` | Bağdat Caddesi |

### K3 · Ömerpaşa Sokağı

| linkIndex | Giriş şeridi | Hareket | Çıkış şeridi | Çıkış yolu |
|---|---|---|---|---|
| 0 | `-719481705#0_0` | Sağ | `712255018#0_0` | Bağdat Caddesi |
| 1 | `-719481705#0_0` | U dönüşü | `719481705#0_0` | Ömerpaşa Sokağı |
| 2 | `712255019#1_0` | Sağ | `719481705#0_0` | Ömerpaşa Sokağı |
| 3 | `712255019#1_0` | Düz | `712255018#0_0` | Bağdat Caddesi |
| 4 | `712255019#1_1` | Düz | `712255018#0_1` | Bağdat Caddesi |
| 5 | `712255019#1_2` | Düz | `712255018#0_2` | Bağdat Caddesi |

### K4 · Tütüncü Mehmet Efendi / Hulusi Behçet

| linkIndex | Giriş şeridi | Hareket | Çıkış şeridi | Çıkış yolu |
|---|---|---|---|---|
| 0 | `712196670#2_0` | Sağ | `680549716#0_0` | Bağdat Caddesi |
| 1 | `712196670#2_0` | U dönüşü | `-712196670#2_0` | Tütüncü Mehmet Efendi Caddesi |
| 2 | `712255020#2_0` | Sağ | `-712196670#2_0` | Tütüncü Mehmet Efendi Caddesi |
| 3 | `712255020#2_0` | Düz | `680549716#0_0` | Bağdat Caddesi |
| 4 | `712255020#2_1` | Düz | `680549716#0_1` | Bağdat Caddesi |
| 5 | `712255020#2_2` | Düz | `680549716#0_2` | Bağdat Caddesi |
| 6 | `172701952#7_0` | Düz | `-712196670#2_0` | Tütüncü Mehmet Efendi Caddesi |
| 7 | `172701952#7_0` | Sol | `680549716#0_2` | Bağdat Caddesi |

## Doğrulama ve kaynaklar

- SUMO 1.28.0 ağındaki TLS kontrollü giriş kümeleri, YAML içindeki ana ve yan yol listeleriyle birebir eşleşti. Her giriş ilgili junction’da sonlanıyor.
- Binek araç için `1081579823#0` ile `680549716#2` arasında hesaplanan yol 22 kesitten oluşuyor. Tüm kesitler Bağdat Caddesi üzerinde. SUMO’nun hesapladığı uzunluk 1283,23 m. Bu değer seçili güzergâhın tamamını kapsıyor ve K1–K4 merkezleri arasındaki mesafeyi ifade etmiyor.
- Haritadaki yollar SUMO şerit geometrileri ve düğüm koordinatlarıyla çizildi. Renkli ana yol çizgisi hesaplanan güzergâhı izliyor. Harita şerit genişliklerini temsil etmiyor.
- [Kaynak ve lisans bilgisi](README.md) · © [OpenStreetMap katkıda bulunanları](https://www.openstreetmap.org/copyright), ODbL 1.0.
