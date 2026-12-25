# Tam deney karşılaştırması

18 deney analiz edildi. Kullanılan seed değerleri 11, 22, 33.

## normal

| Ölçüm | Seed | Çift | Fixed | Adaptive | Fark | İyileşme (%) |
|---|---|---:|---:|---:|---:|---:|
| Tamamlanan araç | 11;22;33 | 3 | 1530 | 1529,6667 | -0,3333 | -0,0218 |
| Tamamlanmayan araç | 11;22;33 | 3 | 70 | 70,3333 | 0,3333 | -0,4762 |
| Yolculuk (s) | 11;22;33 | 3 | 173,4352 | 158,8104 | -14,6248 | 8,4324 |
| Bekleme (s) | 11;22;33 | 3 | 55,0261 | 43,9651 | -11,0609 | 20,1013 |
| Zaman kaybı (s) | 11;22;33 | 3 | 77,9138 | 63,352 | -14,5617 | 18,6895 |
| Kalkış gecikmesi (s) | 11;22;33 | 3 | 0,0439 | 0,044 | 0,0001 | -0,1714 |
| Medyan yolculuk (s) | 11;22;33 | 3 | 187,6667 | 170,6667 | -17 | 9,0586 |
| Yolculuk p95 (s) | 11;22;33 | 3 | 245,05 | 231,2667 | -13,7833 | 5,6247 |
| Bekleme p95 (s) | 11;22;33 | 3 | 105,1667 | 90,5667 | -14,6 | 13,8827 |
| Ortalama hız (km/sa) | 11;22;33 | 3 | 28,9891 | 31,5457 | 2,5566 | 8,8191 |
| Araç başına duruş | 11;22;33 | 3 | 2,1258 | 1,703 | -0,4228 | 19,8906 |
| Giriş bekleyen araç | 11;22;33 | 3 | 0 | 0 | 0 | — |
| Teleport | 11;22;33 | 3 | 0 | 0 | 0 | — |
| Çarpışma | 11;22;33 | 3 | 0 | 0 | 0 | — |
| Tamamlanma (%) | 11;22;33 | 3 | 95,625 | 95,6042 | -0,0208 | -0,0218 |
| Tamamlanan araç/saat | 11;22;33 | 3 | 1530 | 1529,6667 | -0,3333 | -0,0218 |
| Ortalama ağ kuyruğu (m) | 11;22;33 | 3 | 189,3014 | 147,8373 | -41,4641 | 21,9037 |
| En yüksek ağ kuyruğu (m) | 11;22;33 | 3 | 526,35 | 521,4633 | -4,8867 | 0,9284 |
| En uzun şerit kuyruğu (m) | 11;22;33 | 3 | 112,55 | 102,56 | -9,99 | 8,8761 |
| Gönderilen kayıt | 11;22;33 | 3 | 183600 | 183600 | 0 | — |
| Kaydedilen kayıt | 11;22;33 | 3 | 183600 | 183600 | 0 | — |
| Gösterge penceresi | 11;22;33 | 3 | 476 | 476 | 0 | — |
| Uygulanan değişiklik | 11;22;33 | 3 | 0 | 29 | 29 | — |
| ClickHouse kayıt/sn | 11;22;33 | 3 | 511,1333 | 510,4 | -0,7333 | — |
| En uzun üretim aralığı (ms) | 11;22;33 | 3 | 188 | 205 | 17 | — |
| Süreklilik (0–1) | 11;22;33 | 3 | 1 | 1 | 0 | — |
| Duvar saati süresi (s) | 11;22;33 | 3 | 360,1 | 360,1 | 0 | — |

### Deney bazında gecikme (ms)

| Mod | Seed | Ölçüm | Ortalama | p50 | p95 | En yüksek |
|---|---:|---|---:|---:|---:|---:|
| fixed | 11 | Uçtan uca | — | — | — | — |
| fixed | 11 | Kontrol | — | — | — | — |
| fixed | 11 | Akış | 5810 | 5324 | 6319 | 6324 |
| fixed | 11 | Karar | 6624 | 6585 | 7550 | 7655 |
| fixed | 22 | Uçtan uca | — | — | — | — |
| fixed | 22 | Kontrol | — | — | — | — |
| fixed | 22 | Akış | 6055 | 6540 | 6555 | 6568 |
| fixed | 22 | Karar | 6968 | 6854 | 7834 | 7943 |
| fixed | 33 | Uçtan uca | — | — | — | — |
| fixed | 33 | Kontrol | — | — | — | — |
| fixed | 33 | Akış | 6307 | 5822 | 6814 | 6824 |
| fixed | 33 | Karar | 7180 | 7066 | 8058 | 8166 |
| adaptive | 11 | Uçtan uca | 6825 | 7048 | 7498 | 7513 |
| adaptive | 11 | Kontrol | 59 | 54 | 108 | 109 |
| adaptive | 11 | Akış | 5935 | 6422 | 6434 | 6438 |
| adaptive | 11 | Karar | 6723 | 6948 | 7445 | 7473 |
| adaptive | 22 | Uçtan uca | 6562 | 6203 | 7188 | 7204 |
| adaptive | 22 | Kontrol | 62 | 59 | 102 | 112 |
| adaptive | 22 | Akış | 5807 | 5342 | 6316 | 6336 |
| adaptive | 22 | Karar | 6502 | 6790 | 7170 | 7226 |
| adaptive | 33 | Uçtan uca | 6645 | 6652 | 7311 | 8201 |
| adaptive | 33 | Kontrol | 61 | 62 | 105 | 108 |
| adaptive | 33 | Akış | 5943 | 5516 | 6451 | 6565 |
| adaptive | 33 | Karar | 6623 | 6831 | 7308 | 8201 |

## main_surge

| Ölçüm | Seed | Çift | Fixed | Adaptive | Fark | İyileşme (%) |
|---|---|---:|---:|---:|---:|---:|
| Tamamlanan araç | 11;22;33 | 3 | 2085,6667 | 2093,6667 | 8 | 0,3836 |
| Tamamlanmayan araç | 11;22;33 | 3 | 114,3333 | 106,3333 | -8 | 6,9971 |
| Yolculuk (s) | 11;22;33 | 3 | 185,0117 | 171,9328 | -13,0789 | 7,0692 |
| Bekleme (s) | 11;22;33 | 3 | 59,6607 | 49,8853 | -9,7754 | 16,385 |
| Zaman kaybı (s) | 11;22;33 | 3 | 87,0509 | 73,9845 | -13,0664 | 15,0101 |
| Kalkış gecikmesi (s) | 11;22;33 | 3 | 0,1025 | 0,0947 | -0,0078 | 7,5906 |
| Medyan yolculuk (s) | 11;22;33 | 3 | 198,3333 | 182,6667 | -15,6667 | 7,8992 |
| Yolculuk p95 (s) | 11;22;33 | 3 | 237,3 | 231,5667 | -5,7333 | 2,4161 |
| Bekleme p95 (s) | 11;22;33 | 3 | 105,0333 | 93,2333 | -11,8 | 11,2345 |
| Ortalama hız (km/sa) | 11;22;33 | 3 | 27,5675 | 29,5115 | 1,9439 | 7,0516 |
| Araç başına duruş | 11;22;33 | 3 | 2,3419 | 2,0254 | -0,3165 | 13,5134 |
| Giriş bekleyen araç | 11;22;33 | 3 | 0 | 0 | 0 | — |
| Teleport | 11;22;33 | 3 | 0 | 0 | 0 | — |
| Çarpışma | 11;22;33 | 3 | 0 | 0 | 0 | — |
| Tamamlanma (%) | 11;22;33 | 3 | 94,803 | 95,1667 | 0,3636 | 0,3836 |
| Tamamlanan araç/saat | 11;22;33 | 3 | 2085,6667 | 2093,6667 | 8 | 0,3836 |
| Ortalama ağ kuyruğu (m) | 11;22;33 | 3 | 306,5972 | 250,5491 | -56,0482 | 18,2807 |
| En yüksek ağ kuyruğu (m) | 11;22;33 | 3 | 779,2267 | 740,6033 | -38,6233 | 4,9566 |
| En uzun şerit kuyruğu (m) | 11;22;33 | 3 | 154,9133 | 140,0467 | -14,8667 | 9,5968 |
| Gönderilen kayıt | 11;22;33 | 3 | 183600 | 183600 | 0 | — |
| Kaydedilen kayıt | 11;22;33 | 3 | 183600 | 183600 | 0 | — |
| Gösterge penceresi | 11;22;33 | 3 | 476 | 476 | 0 | — |
| Uygulanan değişiklik | 11;22;33 | 3 | 0 | 43,3333 | 43,3333 | — |
| ClickHouse kayıt/sn | 11;22;33 | 3 | 510,6333 | 511,2 | 0,5667 | — |
| En uzun üretim aralığı (ms) | 11;22;33 | 3 | 151,6667 | 191 | 39,3333 | — |
| Süreklilik (0–1) | 11;22;33 | 3 | 1 | 1 | 0 | — |
| Duvar saati süresi (s) | 11;22;33 | 3 | 360,1 | 360,1 | 0 | — |

### Deney bazında gecikme (ms)

| Mod | Seed | Ölçüm | Ortalama | p50 | p95 | En yüksek |
|---|---:|---|---:|---:|---:|---:|
| fixed | 11 | Uçtan uca | — | — | — | — |
| fixed | 11 | Kontrol | — | — | — | — |
| fixed | 11 | Akış | 6566 | 6091 | 7077 | 7134 |
| fixed | 11 | Karar | 7590 | 7303 | 8263 | 8323 |
| fixed | 22 | Uçtan uca | — | — | — | — |
| fixed | 22 | Kontrol | — | — | — | — |
| fixed | 22 | Akış | 6573 | 6095 | 7082 | 7088 |
| fixed | 22 | Karar | 7524 | 7259 | 8210 | 8264 |
| fixed | 33 | Uçtan uca | — | — | — | — |
| fixed | 33 | Kontrol | — | — | — | — |
| fixed | 33 | Akış | 6205 | 5722 | 6712 | 6728 |
| fixed | 33 | Karar | 7158 | 6910 | 7859 | 7905 |
| adaptive | 11 | Uçtan uca | 7184 | 7398 | 8150 | 8407 |
| adaptive | 11 | Kontrol | 57 | 56 | 102 | 105 |
| adaptive | 11 | Akış | 6476 | 6963 | 6976 | 6994 |
| adaptive | 11 | Karar | 7042 | 7286 | 7810 | 8340 |
| adaptive | 22 | Uçtan uca | 6861 | 6998 | 7965 | 8007 |
| adaptive | 22 | Kontrol | 64 | 69 | 102 | 109 |
| adaptive | 22 | Akış | 6125 | 6606 | 6625 | 6633 |
| adaptive | 22 | Karar | 6781 | 6914 | 7880 | 8304 |
| adaptive | 33 | Uçtan uca | 6938 | 7096 | 8006 | 8017 |
| adaptive | 33 | Kontrol | 62 | 65 | 102 | 104 |
| adaptive | 33 | Akış | 6180 | 6663 | 6680 | 6684 |
| adaptive | 33 | Karar | 6875 | 7016 | 7968 | 8082 |

## side_inflow

| Ölçüm | Seed | Çift | Fixed | Adaptive | Fark | İyileşme (%) |
|---|---|---:|---:|---:|---:|---:|
| Tamamlanan araç | 11;22;33 | 3 | 2200,3333 | 2206 | 5,6667 | 0,2575 |
| Tamamlanmayan araç | 11;22;33 | 3 | 99,6667 | 94 | -5,6667 | 5,6856 |
| Yolculuk (s) | 11;22;33 | 3 | 167,0716 | 161,1792 | -5,8923 | 3,5268 |
| Bekleme (s) | 11;22;33 | 3 | 52,3922 | 47,5564 | -4,8358 | 9,23 |
| Zaman kaybı (s) | 11;22;33 | 3 | 75,114 | 69,2362 | -5,8777 | 7,8251 |
| Kalkış gecikmesi (s) | 11;22;33 | 3 | 0,113 | 0,1134 | 0,0005 | -0,4127 |
| Medyan yolculuk (s) | 11;22;33 | 3 | 184 | 177 | -7 | 3,8043 |
| Yolculuk p95 (s) | 11;22;33 | 3 | 261,4667 | 247 | -14,4667 | 5,5329 |
| Bekleme p95 (s) | 11;22;33 | 3 | 107,2167 | 102,3 | -4,9167 | 4,5857 |
| Ortalama hız (km/sa) | 11;22;33 | 3 | 29,1938 | 30,1512 | 0,9573 | 3,2793 |
| Araç başına duruş | 11;22;33 | 3 | 2,0328 | 1,8831 | -0,1497 | 7,3645 |
| Giriş bekleyen araç | 11;22;33 | 3 | 0 | 0 | 0 | — |
| Teleport | 11;22;33 | 3 | 0 | 0 | 0 | — |
| Çarpışma | 11;22;33 | 3 | 0 | 0 | 0 | — |
| Tamamlanma (%) | 11;22;33 | 3 | 95,6667 | 95,913 | 0,2464 | 0,2575 |
| Tamamlanan araç/saat | 11;22;33 | 3 | 2200,3333 | 2206 | 5,6667 | 0,2575 |
| Ortalama ağ kuyruğu (m) | 11;22;33 | 3 | 272,3714 | 246,4278 | -25,9436 | 9,5251 |
| En yüksek ağ kuyruğu (m) | 11;22;33 | 3 | 733,2133 | 709,3433 | -23,87 | 3,2555 |
| En uzun şerit kuyruğu (m) | 11;22;33 | 3 | 145,0467 | 145,0367 | -0,01 | 0,0069 |
| Gönderilen kayıt | 11;22;33 | 3 | 183600 | 183600 | 0 | — |
| Kaydedilen kayıt | 11;22;33 | 3 | 183600 | 183600 | 0 | — |
| Gösterge penceresi | 11;22;33 | 3 | 476 | 476 | 0 | — |
| Uygulanan değişiklik | 11;22;33 | 3 | 0 | 41,3333 | 41,3333 | — |
| ClickHouse kayıt/sn | 11;22;33 | 3 | 510,9 | 510,0333 | -0,8667 | — |
| En uzun üretim aralığı (ms) | 11;22;33 | 3 | 178,6667 | 220,6667 | 42 | — |
| Süreklilik (0–1) | 11;22;33 | 3 | 1 | 1 | 0 | — |
| Duvar saati süresi (s) | 11;22;33 | 3 | 360,0667 | 360,1 | 0,0333 | — |

### Deney bazında gecikme (ms)

| Mod | Seed | Ölçüm | Ortalama | p50 | p95 | En yüksek |
|---|---:|---|---:|---:|---:|---:|
| fixed | 11 | Uçtan uca | — | — | — | — |
| fixed | 11 | Kontrol | — | — | — | — |
| fixed | 11 | Akış | 5779 | 5295 | 6288 | 6295 |
| fixed | 11 | Karar | 7522 | 6870 | 14589 | 31841 |
| fixed | 22 | Uçtan uca | — | — | — | — |
| fixed | 22 | Kontrol | — | — | — | — |
| fixed | 22 | Akış | 6356 | 6840 | 6857 | 6861 |
| fixed | 22 | Karar | 7263 | 7559 | 7919 | 7961 |
| fixed | 33 | Uçtan uca | — | — | — | — |
| fixed | 33 | Kontrol | — | — | — | — |
| fixed | 33 | Akış | 5690 | 6176 | 6192 | 6196 |
| fixed | 33 | Karar | 6553 | 6820 | 7229 | 7260 |
| adaptive | 11 | Uçtan uca | 7556 | 7396 | 8308 | 8396 |
| adaptive | 11 | Kontrol | 57 | 51 | 104 | 109 |
| adaptive | 11 | Akış | 6570 | 6108 | 7081 | 7123 |
| adaptive | 11 | Karar | 7405 | 7313 | 8265 | 8319 |
| adaptive | 22 | Uçtan uca | 6528 | 6700 | 7610 | 7704 |
| adaptive | 22 | Kontrol | 55 | 56 | 105 | 108 |
| adaptive | 22 | Akış | 5913 | 5426 | 6422 | 6447 |
| adaptive | 22 | Karar | 6611 | 6722 | 7665 | 7742 |
| adaptive | 33 | Uçtan uca | 6369 | 6407 | 7307 | 7503 |
| adaptive | 33 | Kontrol | 54 | 49 | 105 | 106 |
| adaptive | 33 | Akış | 5634 | 5152 | 6142 | 6150 |
| adaptive | 33 | Karar | 6364 | 6400 | 7380 | 7654 |

## Yöntem ve sınırlar

- Her ölçüm için aynı senaryo ve seed ile eşleşen koşular eşit ağırlıklıdır. Fark adaptive − fixed, yüzde değişim 100 × fark / fixed. Azalması istenenlerde işaret ters çevrilir. Negatif iyileşme kötüleşmedir. Sistem ölçümlerine yön atanmaz.
- Çizgi eksik veya tanımsız değerdir. Fixed sıfırsa yüzde, iki çiftten azsa örneklem standart sapması hesaplanmaz. Az sayıda seed istatistiksel üstünlük göstermez.
- Yolculuk süreleri, bekleme, kayıp ve kalkış gecikmesi yalnızca varan araçlara aittir. Deney sonunda süren yolculukların dışlanması ortalamaları etkileyebilir. Yüzdelikler sıralı dizide (n−1)×p konumunda doğrusal interpolasyonla hesaplanır. Seed p95 ortalaması tüm araçların ortak p95 değeri değildir.
- Tamamlanma yüzdesi 100 × arrived / inserted. Saatlik çıkış için arrived, gerçek simülasyon süresinin saat cinsinden değerine bölünür. Plan sayısı mevcut rota dosyasından gelir. Rota dosyası deneyden sonra değiştirilmiş olabilir.
- Her adımda tüm şeritlerin queueing_length değerleri metre cinsinden toplanır. Ortalama bu toplamların boş adımlar dahil adım sayısına bölümüdür. Ağ tepe değeri ve tek şerit tepe değeri ayrıdır. Bunlar duran araç sayısı değildir.
- Süreklilik ClickHouse'a ulaşan benzersiz adımların beklenen yayın adımlarına oranıdır. Kayıt hızı ilk ve son ClickHouse yazımı arasındaki ortalamadır. Gecikmeler kaynak JSON özetleridir. Aksiyon gecikmeleri yalnızca uygulanmış komutları kapsar.
