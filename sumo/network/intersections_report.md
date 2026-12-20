# Bağdat Caddesi | Dört kavşağın SUMO eşleştirmesi

## 1. Çalışmanın amacı

Caddebostan–Göztepe koridorunda hangi yolların aynı düğümde birleştiğini ve hangi hareketlerin aynı denetleyiciye bağlı olduğunu belirlemek. K2 ve K4 doğrulandı. K1 kısmen doğrulandı. K3’ün konumu doğrulandı, bağımsız TLS eşleştirmesi doğrulanamadı.

## 2. Kaynaklar ve yöntem

[OSM](bagdat.osm.xml) · [SUMO ağı](bagdat.net.xml) · [Kaynak ve lisans](README.md) · [Yapılandırma](../../config/settings.yaml) · [Bridge şerit çözümleyicisi](../../services/sumo_bridge/collector.py)

20 Aralık 2026 • Ağ sürümü `ef024fd` • SUMO 1.28.0. İnceleme sınırları güney 40.9655, batı 29.0585, kuzey 40.9727 ve doğu 29.0700. Her dış edge için kaynak OSM way kaydının ortak düğümü içerdiği doğrulandı. Altı noktanın OSM koordinatları TraCI ile ağ koordinatlarına çevrildi. SUMO düğümlerine uzaklıkların tamamı 1 cm’nin altında. TLS bağlantıları TraCI üzerinden şerit ve bağlantı indeksi düzeyinde karşılaştırıldı.

![SUMO yol geometrisinde hedef kavşaklar](intersections_map.png)

## 3. Koordinatlar

| Konum | Enlem | Boylam | SUMO x, y (m) |
|---|---|---|---|
| K1 · Caddebostan İskele | 40.9670292 | 29.0680746 | 993.09, 376.55 |
| K1 · Çam Fıstığı | 40.9671514 | 29.0678479 | 973.69, 389.67 |
| K2 · Ömerpaşa | 40.9685888 | 29.0652452 | 750.9, 544.07 |
| K3 · Vezir | 40.9699298 | 29.0627810 | 540.02, 688.04 |
| K3 yakınındaki ana yol sinyali | 40.9697986 | 29.0630220 | 560.65, 673.96 |
| K4 · Tütüncü Mehmet Efendi / Prof. Dr. Hulusi Behçet | 40.9711771 | 29.0604957 | 344.46, 821.98 |

## 4. SUMO junction kimlikleri

| Konum | Junction | Tür | TLS | Hareket sayısı |
|---|---|---|---|---|
| K1 · Caddebostan İskele | `2434635741` | traffic_light | `2434635741` | 5 |
| K1 · Çam Fıstığı | `455860510` | priority | Yok | 4 |
| K2 · Ömerpaşa | `455860502` | traffic_light | `455860502` | 6 |
| K3 · Vezir | `455860498` | priority | Yok | 7 |
| K3 yakınındaki ana yol sinyali | `13385631876` | traffic_light | `13385631876` | 3 |
| K4 · Tütüncü Mehmet Efendi / Prof. Dr. Hulusi Behçet | `2435301488` | traffic_light | `2435301488` | 8 |

## 5. OSM node ve way eşleştirmesi

Her satırda node ve junction aynı sayısal kimliği taşıyor. Way listesi SUMO’ya aktarılan doğrudan yol kollarını kapsar.

| OSM node | OSM sinyal etiketi | Bağlı way kimlikleri |
|---|---|---|
| `2434635741` | traffic_signals | 1548865817, 38520968, 712255016 |
| `455860510` | Yok | 38521095, 712255016 |
| `455860502` | traffic_signals | 712255018, 712255019, 719481705 |
| `455860498` | Yok | 38521092, 712255018, 712255020 |
| `13385631876` | traffic_signals | 712255018 |
| `2435301488` | traffic_signals | 172701952, 680549716, 712196670, 712255020 |

## 6. Giriş ve çıkış edge listeleri

Yön, başlangıçtan bitişe doğru SUMO seyir yönüdür. Kavşak içi geçişler 9. bölümde via şeridiyle gösterilir.

### K1 · Caddebostan İskele · 2434635741

| Yön | Edge | Başlangıç → Bitiş | Yol | Şerit |
|---|---|---|---|---|
| Giriş | `1548865817#1` | 455855502 → 2434635741 | Bağdat Caddesi | 3 |
| Giriş | `38520968#5` | 11270465786 → 2434635741 | Caddebostan İskele Sokağı | 1 |
| Çıkış | `712255016#0` | 2434635741 → 455860510 | Bağdat Caddesi | 3 |

### K1 · Çam Fıstığı · 455860510

| Yön | Edge | Başlangıç → Bitiş | Yol | Şerit |
|---|---|---|---|---|
| Giriş | `712255016#0` | 2434635741 → 455860510 | Bağdat Caddesi | 3 |
| Çıkış | `38521095#0` | 455860510 → 455860533 | Çam Fıstığı Sokağı | 1 |
| Çıkış | `712255016#1` | 455860510 → 455860719 | Bağdat Caddesi | 3 |

### K2 · Ömerpaşa · 455860502

| Yön | Edge | Başlangıç → Bitiş | Yol | Şerit |
|---|---|---|---|---|
| Giriş | `-719481705#0` | 8590413909 → 455860502 | Ömerpaşa Sokağı | 1 |
| Giriş | `712255019#1` | 2371737103 → 455860502 | Bağdat Caddesi | 3 |
| Çıkış | `712255018#0` | 455860502 → 455860480 | Bağdat Caddesi | 3 |
| Çıkış | `719481705#0` | 455860502 → 8590413909 | Ömerpaşa Sokağı | 1 |

### K3 · Vezir · 455860498

| Yön | Edge | Başlangıç → Bitiş | Yol | Şerit |
|---|---|---|---|---|
| Giriş | `-38521092#0` | 11270465776 → 455860498 | Vezir Sokağı | 1 |
| Giriş | `712255018#3` | 13385631876 → 455860498 | Bağdat Caddesi | 3 |
| Çıkış | `38521092#0` | 455860498 → 11270465776 | Vezir Sokağı | 1 |
| Çıkış | `712255020#0` | 455860498 → 455860543 | Bağdat Caddesi | 3 |

### K3 yakınındaki ana yol sinyali · 13385631876

| Yön | Edge | Başlangıç → Bitiş | Yol | Şerit |
|---|---|---|---|---|
| Giriş | `712255018#2` | 2244549702 → 13385631876 | Bağdat Caddesi | 3 |
| Çıkış | `712255018#3` | 13385631876 → 455860498 | Bağdat Caddesi | 3 |

### K4 · Tütüncü Mehmet Efendi / Prof. Dr. Hulusi Behçet · 2435301488

| Yön | Edge | Başlangıç → Bitiş | Yol | Şerit |
|---|---|---|---|---|
| Giriş | `172701952#8` | 11270465771 → 2435301488 | Prof. Dr. Hulusi Behçet Caddesi | 1 |
| Giriş | `712196670#2` | 2244549710 → 2435301488 | Tütüncü Mehmet Efendi Caddesi | 1 |
| Giriş | `712255020#2` | 13258927882 → 2435301488 | Bağdat Caddesi | 3 |
| Çıkış | `-712196670#2` | 2435301488 → 2244549710 | Tütüncü Mehmet Efendi Caddesi | 1 |
| Çıkış | `680549716#0` | 2435301488 → 2244549720 | Bağdat Caddesi | 3 |

## 7. Lane kimlikleri ve izinleri

İncelenen tüm giriş şeritlerinde TraCI’nin bildirdiği izin kümesi **A** aynıdır. A kümesi `private`, `emergency`, `authority`, `army`, `vip`, `pedestrian`, `passenger`, `hov`, `taxi`, `bus`, `coach`, `delivery`, `truck`, `trailer`, `motorcycle`, `moped`, `bicycle`, `evehicle`, `custom1`, `custom2`. Uzunluk, doğrudan bağlı kesiti ölçer. Kısa kesitler yaklaşımın tamamını temsil etmeyebilir.

| Düğüm | Yön | Edge | Lane | İndeks | Uzunluk (m) | Giriş izni |
|---|---|---|---|---|---|---|
| 2434635741 | Giriş | `1548865817#1` | `1548865817#1_0` | 0 | 1.01 | A |
| 2434635741 | Giriş | `1548865817#1` | `1548865817#1_1` | 1 | 1.01 | A |
| 2434635741 | Giriş | `1548865817#1` | `1548865817#1_2` | 2 | 1.01 | A |
| 2434635741 | Giriş | `38520968#5` | `38520968#5_0` | 0 | 0.74 | A |
| 2434635741 | Çıkış | `712255016#0` | `712255016#0_0` | 0 | 12.83 | — |
| 2434635741 | Çıkış | `712255016#0` | `712255016#0_1` | 1 | 12.83 | — |
| 2434635741 | Çıkış | `712255016#0` | `712255016#0_2` | 2 | 12.83 | — |
| 455860510 | Giriş | `712255016#0` | `712255016#0_0` | 0 | 12.83 | A |
| 455860510 | Giriş | `712255016#0` | `712255016#0_1` | 1 | 12.83 | A |
| 455860510 | Giriş | `712255016#0` | `712255016#0_2` | 2 | 12.83 | A |
| 455860510 | Çıkış | `38521095#0` | `38521095#0_0` | 0 | 97.60 | — |
| 455860510 | Çıkış | `712255016#1` | `712255016#1_0` | 0 | 67.54 | — |
| 455860510 | Çıkış | `712255016#1` | `712255016#1_1` | 1 | 67.54 | — |
| 455860510 | Çıkış | `712255016#1` | `712255016#1_2` | 2 | 67.54 | — |
| 455860502 | Giriş | `-719481705#0` | `-719481705#0_0` | 0 | 0.20 | A |
| 455860502 | Giriş | `712255019#1` | `712255019#1_0` | 0 | 42.74 | A |
| 455860502 | Giriş | `712255019#1` | `712255019#1_1` | 1 | 42.74 | A |
| 455860502 | Giriş | `712255019#1` | `712255019#1_2` | 2 | 42.74 | A |
| 455860502 | Çıkış | `712255018#0` | `712255018#0_0` | 0 | 79.24 | — |
| 455860502 | Çıkış | `712255018#0` | `712255018#0_1` | 1 | 79.24 | — |
| 455860502 | Çıkış | `712255018#0` | `712255018#0_2` | 2 | 79.24 | — |
| 455860502 | Çıkış | `719481705#0` | `719481705#0_0` | 0 | 0.20 | — |
| 455860498 | Giriş | `-38521092#0` | `-38521092#0_0` | 0 | 5.45 | A |
| 455860498 | Giriş | `712255018#3` | `712255018#3_0` | 0 | 20.21 | A |
| 455860498 | Giriş | `712255018#3` | `712255018#3_1` | 1 | 20.21 | A |
| 455860498 | Giriş | `712255018#3` | `712255018#3_2` | 2 | 20.21 | A |
| 455860498 | Çıkış | `38521092#0` | `38521092#0_0` | 0 | 5.45 | — |
| 455860498 | Çıkış | `712255020#0` | `712255020#0_0` | 0 | 32.95 | — |
| 455860498 | Çıkış | `712255020#0` | `712255020#0_1` | 1 | 32.95 | — |
| 455860498 | Çıkış | `712255020#0` | `712255020#0_2` | 2 | 32.95 | — |
| 13385631876 | Giriş | `712255018#2` | `712255018#2_0` | 0 | 73.58 | A |
| 13385631876 | Giriş | `712255018#2` | `712255018#2_1` | 1 | 73.58 | A |
| 13385631876 | Giriş | `712255018#2` | `712255018#2_2` | 2 | 73.58 | A |
| 13385631876 | Çıkış | `712255018#3` | `712255018#3_0` | 0 | 20.21 | — |
| 13385631876 | Çıkış | `712255018#3` | `712255018#3_1` | 1 | 20.21 | — |
| 13385631876 | Çıkış | `712255018#3` | `712255018#3_2` | 2 | 20.21 | — |
| 2435301488 | Giriş | `172701952#8` | `172701952#8_0` | 0 | 1.14 | A |
| 2435301488 | Giriş | `712196670#2` | `712196670#2_0` | 0 | 95.90 | A |
| 2435301488 | Giriş | `712255020#2` | `712255020#2_0` | 0 | 0.63 | A |
| 2435301488 | Giriş | `712255020#2` | `712255020#2_1` | 1 | 0.63 | A |
| 2435301488 | Giriş | `712255020#2` | `712255020#2_2` | 2 | 0.63 | A |
| 2435301488 | Çıkış | `-712196670#2` | `-712196670#2_0` | 0 | 95.90 | — |
| 2435301488 | Çıkış | `680549716#0` | `680549716#0_0` | 0 | 153.12 | — |
| 2435301488 | Çıkış | `680549716#0` | `680549716#0_1` | 1 | 153.12 | — |
| 2435301488 | Çıkış | `680549716#0` | `680549716#0_2` | 2 | 153.12 | — |

## 8. Şerit sayıları

Aynı kesit bir noktada çıkış, diğerinde giriş olarak sayılabilir.

| Konum | Giriş şeridi | Çıkış şeridi |
|---|---|---|
| K1 · Caddebostan İskele | 4 | 3 |
| K1 · Çam Fıstığı | 3 | 4 |
| K2 · Ömerpaşa | 4 | 4 |
| K3 · Vezir | 4 | 4 |
| K3 yakınındaki ana yol sinyali | 3 | 3 |
| K4 · Tütüncü Mehmet Efendi / Prof. Dr. Hulusi Behçet | 5 | 4 |

## 9. Dönüş hareketleri

Her satır bir SUMO connection kaydıdır. Dönüşler doğrudan dir değerinden okunmuştur. U dönüşü kaydı yalnızca modeldeki bağlantıyı gösterir. TLS sütunu faz dizisindeki sıfır tabanlı linkIndex değeridir. Tire kontrol bulunmadığını gösterir.

### K1 · Caddebostan İskele

| Giriş şeridi | Hareket | İç şerit (via) | Çıkış şeridi | TLS indeksi |
|---|---|---|---|---|
| `1548865817#1_0` | Düz | `:2434635741_0_0` | `712255016#0_0` | 0 |
| `1548865817#1_1` | Düz | `:2434635741_0_1` | `712255016#0_1` | 1 |
| `1548865817#1_2` | Düz | `:2434635741_0_2` | `712255016#0_2` | 2 |
| `38520968#5_0` | Sol | `:2434635741_3_0` | `712255016#0_1` | 3 |
| `38520968#5_0` | Sol | `:2434635741_3_1` | `712255016#0_2` | 4 |

### K1 · Çam Fıstığı

| Giriş şeridi | Hareket | İç şerit (via) | Çıkış şeridi | TLS indeksi |
|---|---|---|---|---|
| `712255016#0_0` | Sağ | `:455860510_0_0` | `38521095#0_0` | — |
| `712255016#0_0` | Düz | `:455860510_1_0` | `712255016#1_0` | — |
| `712255016#0_1` | Düz | `:455860510_1_1` | `712255016#1_1` | — |
| `712255016#0_2` | Düz | `:455860510_1_2` | `712255016#1_2` | — |

### K2 · Ömerpaşa

| Giriş şeridi | Hareket | İç şerit (via) | Çıkış şeridi | TLS indeksi |
|---|---|---|---|---|
| `-719481705#0_0` | Sağ | `:455860502_0_0` | `712255018#0_0` | 0 |
| `-719481705#0_0` | U dönüşü | `:455860502_1_0` | `719481705#0_0` | 1 |
| `712255019#1_0` | Sağ | `:455860502_2_0` | `719481705#0_0` | 2 |
| `712255019#1_0` | Düz | `:455860502_3_0` | `712255018#0_0` | 3 |
| `712255019#1_1` | Düz | `:455860502_3_1` | `712255018#0_1` | 4 |
| `712255019#1_2` | Düz | `:455860502_3_2` | `712255018#0_2` | 5 |

### K3 · Vezir

| Giriş şeridi | Hareket | İç şerit (via) | Çıkış şeridi | TLS indeksi |
|---|---|---|---|---|
| `-38521092#0_0` | Sol | `:455860498_4_0` | `712255020#0_1` | — |
| `-38521092#0_0` | Sol | `:455860498_4_1` | `712255020#0_2` | — |
| `-38521092#0_0` | U dönüşü | `:455860498_6_0` | `38521092#0_0` | — |
| `712255018#3_0` | Düz | `:455860498_0_0` | `712255020#0_0` | — |
| `712255018#3_1` | Düz | `:455860498_0_1` | `712255020#0_1` | — |
| `712255018#3_2` | Düz | `:455860498_0_2` | `712255020#0_2` | — |
| `712255018#3_2` | Sol | `:455860498_3_0` | `38521092#0_0` | — |

### K3 yakınındaki ana yol sinyali

| Giriş şeridi | Hareket | İç şerit (via) | Çıkış şeridi | TLS indeksi |
|---|---|---|---|---|
| `712255018#2_0` | Düz | `:13385631876_0_0` | `712255018#3_0` | 0 |
| `712255018#2_1` | Düz | `:13385631876_0_1` | `712255018#3_1` | 1 |
| `712255018#2_2` | Düz | `:13385631876_0_2` | `712255018#3_2` | 2 |

### K4 · Tütüncü Mehmet Efendi / Prof. Dr. Hulusi Behçet

| Giriş şeridi | Hareket | İç şerit (via) | Çıkış şeridi | TLS indeksi |
|---|---|---|---|---|
| `172701952#8_0` | Düz | `:2435301488_6_0` | `-712196670#2_0` | 6 |
| `172701952#8_0` | Sol | `:2435301488_7_0` | `680549716#0_2` | 7 |
| `712196670#2_0` | Sağ | `:2435301488_0_0` | `680549716#0_0` | 0 |
| `712196670#2_0` | U dönüşü | `:2435301488_1_0` | `-712196670#2_0` | 1 |
| `712255020#2_0` | Sağ | `:2435301488_2_0` | `-712196670#2_0` | 2 |
| `712255020#2_0` | Düz | `:2435301488_3_0` | `680549716#0_0` | 3 |
| `712255020#2_1` | Düz | `:2435301488_3_1` | `680549716#0_1` | 4 |
| `712255020#2_2` | Düz | `:2435301488_3_2` | `680549716#0_2` | 5 |

## 10. Trafik ışıkları ve mevcut programlar

Durum dizileri 9. bölümdeki indeks sırasına göre okunur. G öncelikli yeşil, g yol vermeli yeşil, y sarı ve r kırmızıdır. Programlar netconvert çıktısıdır. Sahadaki süreler ölçülmedi.

| TLS | Program | Tür | Faz sayısı | Süre (s) ve durum, XML sırasıyla | Çevrim (s) |
|---|---|---|---|---|---|
| 2434635741 | `0` | static | 4 | 42 `GGGrr` → 3 `yyyrr` → 42 `rrrGG` → 3 `rrryy` | 90.0 |
| 455860502 | `0` | static | 4 | 40 `GgGrrr` → 5 `yyGrrr` → 40 `rrGGGG` → 5 `rrGyyy` | 90.0 |
| 13385631876 | `0` | static | 3 | 82 `GGG` → 3 `yyy` → 5 `rrr` | 90.0 |
| 2435301488 | `0` | static | 4 | 39 `GgrrrrGg` → 6 `yyrrrryy` → 39 `rrGGGGrr` → 6 `rryyyyrr` | 90.0 |

## 11. Önceki netconvert uyarıları

Üç düğüm de güney sınırının dışında. SUMO türleri dead_end, kontrol edilebilir hareket sayıları sıfır. Hiçbiri hedef bağlantılarla ortak düğüm veya edge paylaşmıyor. Bu nedenle program 0 üretilememesi dört hedefin sinyal eksikliğini açıklamıyor.

| OSM node | Enlem, boylam | Etiket | Yol | Bağlı kesitler |
|---|---|---|---|---|
| 13161608827 | 40.9647827, 29.0723727 | crossing | Bağdat Caddesi | 1444971624#3, 1444971624#4 |
| 13258099139 | 40.9649629, 29.0724374 | crossing | Bağdat Caddesi | 1444971628#0, 1444971628#1 |
| 13705805808 | 40.9649282, 29.0632182 | traffic_signals | Caddebostan Plajyolu Sokak | 1496156487#1 |

K4’te `172701952#8 → 680549716#0` sol dönüşünde yol vermeli yeşil için 19,44 m/s eşiği aşılıyor. Ayrı sol dönüş şeridinin eksikliği yalnızca bir olasılık. Hattat Bahattin Sokağı’ndaki `215031939#1` açı uyarısı hedef kollarda değil.

## 12. Belirsiz veya doğrulanamayan eşleştirmeler

- **K1 kısmen doğrulandı.** İskele girişi sinyalize. `712255016#0` üzerinden ulaşılan Çam Fıstığı ayrı bir sağ çıkış. İki düğümü tek TLS altında gösteren kayıt yok.
- **K2 doğrulandı.** İki girişin hareketleri de aynı TLS’ye bağlı. İndeks 2 tüm fazlarda yeşil.
- **K3 kısmen doğrulandı.** Vezir düğümünde TLS yok. Yakındaki sinyal yalnızca üç düz hareketi kontrol ediyor. `712255018#3` bu sinyalden Vezir’e uzanıyor. İlk şerit 20,21 m. Sinyal Vezir yan yoluna atanamaz.
- **K4 doğrulandı.** İki yan giriş ve ana giriş aynı TLS’ye bağlı. Saha sinyalizasyonu, levhalar ve denetleyici ilişkileri yerinde doğrulanmadı.

## 13. settings.yaml değişiklikleri

Yalnızca `intersections` güncellendi. K1 İskele, K2 Ömerpaşa ve K4 için doğrulanmış TLS ve giriş edge’leri yazıldı. K3 numarası korundu ve açıklama satırında bırakıldı. Bridge her etkin kayıtta geçerli bir TLS bekliyor. Şeritler TLS üzerinden bulunuyor, main_edges dışındaki girişler yan yol sayılıyor. TraCI ve mevcut çözümleyici K1’de 4, K2’de 4, K4’te 5 farklı giriş şeridi döndürdü.

## 14. Sonuç ve sonraki aşama için öneriler

Üç TLS yapılandırılabildi. Dört bağımsız sinyalize kavşak varsayımı bu ağda doğrulanmadı. K1 ve K3 için saha sinyal kapsamını, K4 için sol dönüş şeridini ve hız etiketlerini kontrol edin. K1 İskele ve K4 Hulusi Behçet girişlerinde doğrudan ölçülen 0,74 m ve 1,14 m uzunluğundaki kesitlerin kuyruk ölçümüne etkisini inceleyin. Bridge başlangıçta `fixed` seçiyor. Ağda yalnızca `0` bulunduğundan özel programlar hazır olmadan bu başlangıç adımı çalışmayabilir.

Harita verisi © [OpenStreetMap katkıda bulunanları](https://www.openstreetmap.org/copyright), ODbL 1.0.
