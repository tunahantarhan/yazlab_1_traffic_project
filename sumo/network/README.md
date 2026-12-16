# Bağdat Caddesi OSM verisi

[bagdat.osm.xml](bagdat.osm.xml), Kadıköy’de Caddebostan–Göztepe bölgesi için 16 Aralık 2026 tarihinde indirilen OpenStreetMap API 0.6 yanıtıdır. Python standart kütüphanesindeki `urllib.request` ile [harita isteği](https://api.openstreetmap.org/api/0.6/map?bbox=29.0585,40.9655,29.0700,40.9727) HTTP GET yöntemiyle yapıldı. XML doğrulandıktan sonra yanıt filtrelenmeden ve değiştirilmeden kaydedildi.

[API belgesine](https://wiki.openstreetmap.org/wiki/API_v0.6#Retrieving_map_data_by_bounding_box:_GET_/api/0.6/map) göre `bbox` sırası batı, güney, doğu, kuzey şeklindedir.

| Batı | Güney | Doğu | Kuzey |
|---|---|---|---|
| 29.0585 | 40.9655 | 29.0700 | 40.9727 |

API, yol geometrilerini tamamlamak için sınır dışındaki bağlı düğümleri de döndürür. İstek sınırları değiştirilmedi. Dosyadaki 9 adet `highway=traffic_signals` düğümünün 6’sı sınırlar içindedir. Yanıtta `type=restriction` ilişkisi bulunmuyor. Bu durum sahada dönüş kısıtlaması olmadığını göstermez.

Bağdat Caddesi ile Vezir Sokağı ve Çam Fıstığı Sokağı bağlantılarındaki ortak düğümlerde trafik ışığı etiketi yok. Yakındaki sinyallerin bu bağlantıları kontrol ettiği varsayılmadı.

**Atıf ve lisans**  
© [OpenStreetMap katkıda bulunanları](https://www.openstreetmap.org/copyright). Veriler [Open Data Commons Open Database License 1.0 (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/) kapsamındadır.
