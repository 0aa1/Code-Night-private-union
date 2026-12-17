# Kış Kalkanı

Bitlis'te kar ve tipi köy yollarını saatler içinde kapatabiliyor. Kış Kalkanı köyleri ve yolları tanıyan, yolların durumunu takip eden bir karar destek sistemidir.

**Takım:** Private Union

## Neler yapıyor (Modül 1)

- 7 ilçe merkezi, 16 köy ve 30 yolu JSON dosyalarından okuyup veritabanına yazar.
- Yerleşimleri ilçeye göre filtreler, rakıma ve nüfusa göre sıralar.
- Yolları duruma, tipe ve hava bölgesine göre filtreler.
- Haritada yolları duruma göre renklendirir: açık yeşil, riskli turuncu, kapalı kırmızı.
- Yol durumunu değiştirir. Kimin, ne zaman, neyi, neden değiştirdiği geçmişe yazılır.
- Her yerleşimin komşularını ve bağlı yollarını gösterir.
- Bitlis'in gerçek dağları üstünde 3D harita görünümü sunar (internet gerekir).
- Valiliğin kapatma listesini sisteme işler, hastaneye ulaşımı kesilen köyleri bulur.

## Kurulum ve çalıştırma

Python 3.10 veya üstü gerekir.

```
pip install -r requirements.txt
python -m uvicorn uygulama.main:app --reload
```

Sonra http://localhost:8000 adresini açın. Veritabanı (`kis_kalkani.db`) ilk açılışta kendiliğinden oluşur.

| Ne için | Komut |
|---|---|
| Testler | `python -m pytest` |
| Veriyi tekrar aktarmak | `python -m uygulama.ice_aktar` |
| Kapatma listesini işlemek | `python -m uygulama.kapatma_aktar veri/S1_kapatma_listesi.json` |
| Rota ve ulaşım hesapları | `python -m uygulama.hesap --help` |

Veriyi tekrar aktarmak güvenlidir: elle değiştirilen yol durumları ve geçmiş korunur.

## API

Uçları denemek için: http://localhost:8000/docs

| Yöntem | Adres | Ne yapar |
|---|---|---|
| GET | `/api/yerlesimler?ilce=&sirala=&yon=` | Yerleşim listesi. `sirala`: ad, rakim, nufus. `yon`: artan, azalan |
| GET | `/api/yerlesimler/{id}` | Yerleşim detayı, bağlı yollar, komşular |
| GET | `/api/yollar?durum=&tip=&hava_bolgesi=` | Yol listesi |
| GET | `/api/yollar/{id}` | Tek yol |
| PATCH | `/api/yollar/{id}/durum` | Durumu değiştirir. Gövde: `{"durum", "kim", "gerekce"}` |
| GET | `/api/yollar/{id}/gecmis` | Yolun değişiklik geçmişi |
| GET | `/api/ulasim/kesilen-koyler` | Hiçbir hastaneye gidemeyen köyler ve toplam nüfus |

Kullanılmayan filtreyi adrese hiç yazmayın. Hatalar `{"hata": "açıklama"}` biçiminde döner:

- **404:** böyle bir yol veya yerleşim yok
- **400:** geçersiz durum, eksik alan, boş isim veya gerekçe, ya da yol zaten o durumda

## Nasıl çalışıyor

```
veri/*.json → ice_aktar.py → SQLite → sorgular.py → main.py → web/
              denetler, yazar          iş kuralları  API       ekran
```

Teknolojiler: Python, FastAPI, SQLite, JavaScript, Leaflet, MapLibre, OpenStreetMap.

## Veriyle ilgili notlar

- **Y11 (Hizan - Yaylakonak) çelişkili:** en yüksek noktası 1950 m yazıyor, ama bağladığı Yaylakonak 2050 m'de. Veriyi değiştirmedik, aktarırken uyarı veriyoruz.
- İlçe merkezlerinin nüfusu veride yok. Sıfır saymıyoruz, "bilinmiyor" diye gösterip sıralamada sona koyuyoruz.
