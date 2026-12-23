# Kış Kalkanı

Kar ve tipi köy yollarını saatler içinde kapatabiliyor. Kış Kalkanı köyleri ve yolları tanıyan, yolların durumunu takip eden ve köyden hastaneye güvenli yolu bulan bir karar destek sistemidir.

Bitlis için yazıldı (CodeNight v2.0 görevi), ama **her bölgede çalışır**: köyler, hastaneler ve yollar OpenStreetMap'ten, rakım ve hava Open-Meteo'dan tek komutla gelir. Bkz. [Kendi bölgende kullanmak](#kendi-bölgende-kullanmak).

**Takım:** Private Union

## Hızlı başlangıç

**Docker ile (önerilen).** Docker Desktop açıkken proje klasöründe tek komut yeter, başka ayar gerekmez:

```
docker compose up --build
```

**Docker olmadan.** Python 3.10 veya üstü gerekir. Önce paketler kurulur, sonra iki servis iki ayrı pencerede açılır:

```
pip install -r requirements.txt
python -m uvicorn uygulama.main:app --port 8000
```

```
python -m uvicorn ajan.main:app --port 8001
```

İki yolda da aynı adresler açılır:

| Ne | Adres |
|---|---|
| **Program (harita ve bütün ekranlar)** | **http://localhost:8000** |
| Çekirdeğin uçlarını denemek | http://localhost:8000/docs |
| Ajanın uçlarını denemek | http://localhost:8001/docs |
| Sağlık kontrolü | http://localhost:8000/health ve http://localhost:8001/health |

**2 dakikada denemek için:**

1. Haritadaki saat çubuğunu 05:00'e getirin, yollar o saatin havasına göre renklenir.
2. **Küreme** sekmesi: o saatte kaç kişinin hastaneye ulaşamadığı ve önce açılacak yollar.
3. **Rota** sekmesi: Bozdağ'ı seçin. 05:00'te ulaşılamaz, 06:00'da Güroymak'a gidilir.
4. **Sor** sekmesi: "Saat 10:00'da Taşlıyamaç'tan ambulans çıkarsa hangi hastaneye gider, hangi yoldan?"
5. Bir yola tıklayın: puanın nereden geldiği, durum değiştirme ve geçmiş sağda açılır.
6. **3D görünüm** ve **Uydu görünümü** düğmeleri haritanın sağındadır (zemin için internet gerekir).

Testler: `python -m pytest`. Hangi isterin hangi dosyada olduğu en alttaki tablodadır.

## Kendi bölgende kullanmak

Bitlis örneği hazır gelir (`veri/` klasörü). Başka bir yer için kimse elle yol çizmez, tek komut yeter (internet gerekir, anahtar gerekmez):

```
python -m uygulama.bolge_olustur --ad Hizan --yaricap 20
```

Bu komut `bolgeler/hizan/` klasörünü kurar:

| Dosya | Nereden | Ne |
|---|---|---|
| `yerlesimler.json` | OpenStreetMap | Kasaba ve şehirler ilçe merkezi, köyler köy olur. Hastanesi olan yer hastane sayılır. Nüfus OSM'de yazmıyorsa "bilinmiyor" kalır, uydurulmaz |
| `yollar.json` | OpenStreetMap | Her yerleşim yol ağı üzerinden en yakın üç komşusuna bağlanır. Uzunluk gerçek yoldan ölçülür. Yüzeyi asfalt, stabilize ya da toprak olarak okunur; yolun dörtte biri toprak ise yol toprak sayılır |
| `yol-cizimleri.json` | OpenStreetMap | Haritadaki çizgiler gerçek güzergâhı izler |
| `hava.json` | Open-Meteo | Her ilçe merkezinin seçilen günkü 24 saati: kar, rüzgâr, sıcaklık |
| `bolge.json` | | Bölgenin adı ve ekranda görünen başlık |

Rakımlar (yerleşimler ve her yolun en yüksek noktası) Open-Meteo'dan gelir. Sonra o bölgeyle çalıştırmak için:

```
BOLGE_KLASORU=bolgeler/hizan python -m uvicorn uygulama.main:app        (Linux, macOS)
set BOLGE_KLASORU=bolgeler\hizan && python -m uvicorn uygulama.main:app  (Windows)
```

Docker ile: `.env` dosyasına `BOLGE_KLASORU=bolgeler/hizan` yazıp `docker compose up --build`.

| Seçenek | Ne |
|---|---|
| `--merkez 39.905,41.267` | Ad haritada bulunamazsa ya da başka bir nokta isteniyorsa |
| `--yaricap 35` | km cinsinden alan (varsayılan 25) |
| `--tarih 2027-01-15` | Hangi günün havası: tarih, `bugun` ya da `yarin`. Gelecek 16 güne kadar tahmin, geçmiş günler için arşiv kullanılır |
| `--en-cok-koy 60` | En fazla kaç köy (varsayılan 40, en kalabalıklar alınır) |
| `--sadece-hava bolgeler/hizan` | Var olan bölgenin sadece havasını yeniler, yol durumlarına dokunmaz |

Her bölgenin kendi veritabanı olur (`kis_kalkani_hizan.db`), Bitlis'teki yol durumları ve geçmiş karışmaz. Kurulan veri bir başlangıçtır: yol tiplerini, nüfusları ve hastaneleri yerel bilgiyle kontrol edin. Komut neyi alamadığını (yol ağına uzak köy, hastanesi olmayan alan, nüfusu bilinmeyen köy) sonunda yazar.

Veri kaynakları: © OpenStreetMap katkıcıları (ODbL), Open-Meteo (CC BY 4.0).

## Neler yapıyor (Modül 1)

- 7 ilçe merkezi, 16 köy ve 30 yolu JSON dosyalarından okuyup veritabanına yazar.
- Yerleşimleri ilçeye göre filtreler, rakıma ve nüfusa göre sıralar.
- Yolları duruma, tipe ve hava bölgesine göre filtreler.
- Haritada yolları duruma göre renklendirir: açık yeşil, riskli turuncu, kapalı kırmızı.
- Yol durumunu değiştirir. Kimin, ne zaman, neyi, neden değiştirdiği geçmişe yazılır.
- Her yerleşimin komşularını ve bağlı yollarını gösterir.
- Sade bir haritada gerçek arazi, sokak ve binaları gösterir. "3D görünüm" aynı haritayı eğer, dağlar ve binalar yükselir (zemin için internet gerekir).
- Valiliğin kapatma listesini sisteme işler, hastaneye ulaşımı kesilen köyleri bulur.

## Modül 2: Risk motoru ve rota

- **Saat seçici:** haritadaki çubukla 15 Ocak 2027'nin bir saati seçilir, yollar o saatin havasına göre renklenir. "Geceyi oynat" 24 saati sırayla gösterir.
- **Risk puanı:** her yol kendi `hava_bolgesi` ilçesinin o saatteki havasıyla puanlanır. 0-2 açık, 3-4 riskli, 5 ve üstü kapalı.

| Etken | Koşul | Puan |
|---|---|---|
| Yol tipi | asfalt / stabilize / toprak | 0 / 1 / 2 |
| Kar | 10-29 cm / 30-49 cm / 50 cm ve üstü | 1 / 2 / 3 |
| Rüzgâr | 40-59 km/s / 60 km/s ve üstü | 1 / 2 |
| Rakım | en yüksek nokta 1800 m ve üstü | 1 |
| Buzlanma | −10 °C ve altı | 1 |
| Gece (Valilik) | 22:00-06:00 arası ve en yüksek nokta 1800 m ve üstü | 1 |
| Çamur (Valilik) | toprak yol ve 0 °C'nin üstü | 1 |

- **Elle girilen durum:** elle kapatılan yol hep kapalıdır. Elle riskli yapılan yol en az risklidir. Elle "açık" havanın kararını değiştirmez.
- **Rota:** bir yerleşimden en düşük maliyetli hastaneyi Dijkstra ile bulur. Standart araç sadece açık yoldan, 4x4 açık ve riskli yoldan gider. Riskli yolun uzunluğu 1,5 kat sayılır. Yol yoksa sonuç `ULAŞILAMAZ` olur.
- **Yedek rotalar:** bulunan rotalardan birer yol kapatılıp yeniden aranır, en iyiden sonraki en ucuz iki rota gösterilir. Yedeği olmayan yol varsa ekranda uyarı çıkar.
- `veri/ornek_testler.json` içindeki 5 yol ve 2 rota örneği testlerde her seferinde denetlenir.

## Modül 3: Docker ile çalıştırma

Docker, bir uygulamayı ve ihtiyaç duyduğu Python paketlerini bir arada çalıştırır. Docker Compose, çekirdek ve ajanı tek komutla yönetir. Docker ve Compose kuruluysa proje klasöründe çalıştır:

```sh
docker compose up
```

`.env` dosyası isteğe bağlıdır. Kod değişikliğinden sonra görüntüyü yeniden hazırlamak için `docker compose up --build` kullan.

```text
Tarayıcı → http://localhost:8000 → çekirdek → yol ve hava verisi
Soru     → http://localhost:8001 → ajan → http://cekirdek:8000
```

Her servis kendi `/health` adresine Python ile istek göndererek çalışıp çalışmadığını kontrol eder. Compose, ajanı başlatmadan önce çekirdeğin bu kontrolü geçmesini bekler.

Ortam değişkenleri, program açılırken verilen ayarlardır. Değerleri değiştirmek için `.env.ornek` dosyasını `.env` adıyla kopyalayabilirsin. Gerçek anahtarları yerel `.env` dosyanda tut.

| Ayar | Kim kullanır? | Varsayılan ve görevi |
|---|---|---|
| `SERVIS_ANAHTARI` | İkisi de | `gelistirme-anahtari`. İki servis aynı anahtarı kullanır. |
| `BOLGE_KLASORU` | Çekirdek | `veri` (Bitlis örneği). `bolge_olustur` ile kurulan bölgenin klasörü, örnek `bolgeler/hizan`. |
| `HAVA_KAYNAGI` | Çekirdek | Boş: bölge klasöründeki `hava.json`. Başka bir hava dosyası verilebilir. |
| `CEKIRDEK_ADRESI` | Ajan | `http://cekirdek:8000`. Compose bu adresi ayarlar. |
| `YAPAY_ZEKA_ANAHTARI` | Ajan | İsteğe bağlı. Dış yapay zekâ hizmetinin anahtarı. |
| `YAPAY_ZEKA_ADRESI` | Ajan | İsteğe bağlı. Dış yapay zekâ hizmetinin adresi. |
| `YAPAY_ZEKA_MODELI` | Ajan | İsteğe bağlı. Dış yapay zekâ hizmetinde kullanılacak model. |

Örnek soru “Dereboyu'ndan saat 03.00'te 4×4 ile hangi hastaneye gidebilirim?” Ajana şöyle sorulur:

```sh
curl -X POST http://localhost:8001/soru \
  -H 'Content-Type: application/json' \
  -d '{"soru":"Dereboyu’ndan saat 03.00’te 4x4 ile hangi hastaneye gidebilirim?"}'
```

Haritadaki "Sor" sekmesinden de ajana soru sorulabilir. Windows'ta en kolayı http://localhost:8001/docs sayfasından denemektir.

Ajan soruyu anlar, sayıları çekirdekten alır, sonra gerekçeyi yazar. Cevapta yedek rotaları, yedeği olmayan yolları ve soruyu nasıl anladığını (`anlasilan`) da yazar. Yapay zekâ anahtarı varsa kuralların çözemediği cümlede yapay zekâdan köy, saat ve araç önerisi alır, öneriyi denetler. Anahtar yoksa soruyu yazılı kurallarla çözer. Hava verisi alınamazsa cevapta `hava_verisi` alanı "son bilinen veri" olur ve alındığı saati yazar.

Google Gemini kullanmak için anahtarı https://aistudio.google.com adresinden alıp `.env` dosyasına yazın, ajanı yeniden başlatın. Anahtar GitHub'a gitmez.

```
YAPAY_ZEKA_ANAHTARI=(kendi anahtarınız)
YAPAY_ZEKA_ADRESI=https://generativelanguage.googleapis.com/v1beta/openai
YAPAY_ZEKA_MODELI=gemini-3.8-flash
```

## İstenenlerin dışında eklediklerimiz

| Ekstra | Ne işe yarar | Nerede |
|---|---|---|
| **Küreme önceliği** | O saatte kaç kişinin hastaneye ulaşamadığını, hangi yol açılırsa en çok kişinin kavuşacağını ve hangi yolun açık tutulması gerektiğini sıralar | "Küreme" sekmesi, `GET /api/ulasim/kureme-onceligi?saat=05`, `uygulama/hesap.py` |
| **Yedek rotalar** | En iyi rotadan sonraki iki rotayı ve kapanırsa ulaşımı kesecek yolları gösterir. Ajan da söyler | "Rota" sekmesi, `uygulama/rota.py` |
| **Haritadan ajana soru** | Soru ekrandan sorulur, cevabın yanında ajanın ne anladığı yazar | "Sor" sekmesi, `web/sor.js` |
| **Kanıtlı yapay zekâ** | Yapay zekâ önerisini sorudaki hangi sözden çıkardığını göstermezse öneri reddedilir | `ajan/cozumleyici.py` |
| **Geceyi oynat** | 24 saati sırayla oynatır, yolların kapanıp açılması izlenir | Saat çubuğu, `web/saat.js` |
| **3D arazi ve uydu görünümü** | Dağlar yükselir, zemine gerçek uydu fotoğrafı gelir, ambulans rotada ilerler | Haritadaki düğmeler, `web/harita.js`, `web/rota-cizim.js` |
| **Gerçek yol güzergâhları** | 21 yol düz çizgi değil, gerçek yolun kıvrımlarını izler | `veri/yol-cizimleri.json` |
| **Bozuk veri raporu** | Hatalı dosyada çökmez, bütün sorunları listeler, eldeki veriye dokunmaz | `uygulama/veri_denetle.py` |
| **Komut satırı hesap aracı** | Veritabanına dokunmadan "şu yol kapansa" denemesi yapar | `python -m uygulama.hesap --help` |
| **Her bölgede çalışır** | Başka bir ilçe ya da şehir tek komutla kurulur: köyler, hastaneler, yollar, rakım ve hava internetten gelir | `python -m uygulama.bolge_olustur --help`, `uygulama/bolge.py` |

## Kurulum ve çalıştırma

Çalıştırma adımları en üstteki "Hızlı başlangıç" bölümündedir. Veritabanı (`kis_kalkani.db`) ilk açılışta kendiliğinden oluşur.

| Ne için | Komut |
|---|---|
| Testler | `python -m pytest` |
| Veriyi tekrar aktarmak | `python -m uygulama.ice_aktar` |
| Kapatma listesini işlemek | `python -m uygulama.kapatma_aktar veri/S1_kapatma_listesi.json` |
| Rota ve ulaşım hesapları | `python -m uygulama.hesap --help` |
| Başka bir bölge kurmak | `python -m uygulama.bolge_olustur --ad Hizan --yaricap 20` |

Veriyi tekrar aktarmak güvenlidir: elle değiştirilen yol durumları ve geçmiş korunur.

## API

Uçları denemek için: http://localhost:8000/docs

| Yöntem | Adres | Ne yapar |
|---|---|---|
| GET | `/api/yerlesimler?ilce=&sirala=&yon=` | Yerleşim listesi. `sirala`: ad, rakim, nufus. `yon`: artan, azalan |
| GET | `/api/yerlesimler/{id}` | Yerleşim detayı, bağlı yollar, komşular |
| GET | `/api/yollar?durum=&tip=&hava_bolgesi=&saat=` | Yol listesi. `saat` verilirse her yolun puanı, etkenleri ve o saatteki durumu gelir |
| GET | `/api/yollar/{id}?saat=` | Tek yol |
| PATCH | `/api/yollar/{id}/durum` | Durumu değiştirir. Gövde: `{"durum", "kim", "gerekce"}` |
| GET | `/api/yollar/{id}/gecmis` | Yolun değişiklik geçmişi |
| GET | `/hava?ilce=Hizan&saat=05` | İlçenin o saatteki havası (`/api/hava` da olur) |
| GET | `/api/rota?kaynak=K06&arac=4x4&saat=07` | En yakın hastane, maliyet, yol listesi, yedek rotalar ve yedeği olmayan yollar. `arac`: 4x4, standart |
| GET | `/api/ulasim/kesilen-koyler` | Hiçbir hastaneye gidemeyen köyler ve toplam nüfus |
| GET | `/api/bolge` | Hangi bölgenin verisiyle çalışıldığı (ad, başlık) |
| GET | `/api/yol-cizimleri` | Haritadaki yol çizgileri |

Kullanılmayan filtreyi adrese hiç yazmayın. Hatalar `{"hata": "açıklama"}` biçiminde döner:

- **404:** böyle bir yol veya yerleşim yok
- **400:** geçersiz durum, eksik alan, boş isim veya gerekçe, ya da yol zaten o durumda

## Nasıl çalışıyor

```
Soru → ajan/ → /ic/karar (anahtarlı) → sorgular.py

bölge/*.json → ice_aktar.py → SQLite → sorgular.py → main.py → web/
              denetler, yazar          ↑             API       ekran
                                       risk.py (puan), rota.py (en yakın hastane)
```

Teknolojiler: Python, FastAPI, SQLite, JavaScript, MapLibre, OpenStreetMap (OpenFreeMap). Uydu görünümü Sentinel-2 cloudless 2024 fotoğrafıdır (EOX, CC BY-NC-SA 4.0, ticari olmayan kullanım).

## Haritadaki yol çizgileri

Veride sadece yolların iki ucu var. Bitlis'in çizgileri `veri/yol-cizimleri.json` dosyasında durur ve bir kez hazırlanmıştır:

- 21 yol gerçek güzergâhını izler (OpenStreetMap). Her 10 metrede yön ölçülür, dönen yerlere 2 metrede bir eğri noktası konur.
- 9 köy yolu temsilidir: gerçek yolun uzunluğu verideki km'ye uymuyor. Var olan köy yollarını izler, yol yoksa dağın eğimine göre kıvrılır. Yol detayında "temsili" yazar.
- Aynı yolu paylaşan kayıtlar yan yana çizilir, renkleri karışmaz.

Kendi kurulan bölgelerde çizgiler `bolge_olustur` tarafından gerçek yol ağından çıkarılır. Çizimi olmayan yol iki ucu arasında düz çizgiyle gösterilir.

Çizgiler sadece görünüm içindir. Risk ve rota her zaman verideki `uzunluk_km` ile hesaplanır.

## Veriyle ilgili notlar

- **Y11 (Hizan - Yaylakonak) çelişkili:** en yüksek noktası 1950 m yazıyor, ama bağladığı Yaylakonak 2050 m'de. Veriyi değiştirmedik, aktarırken uyarı veriyoruz.
- **Y14 (Karapınar - Kuşkonağı) çelişkili:** uzunluğu 12 km yazıyor, ama verilen konumlar arası kuş uçuşu 17,2 km. Değiştirmedik, hesaplarda 12 km kullanılır.
- İlçe merkezlerinin nüfusu veride yok. Sıfır saymıyoruz, "bilinmiyor" diye gösterip sıralamada sona koyuyoruz.

## Hangi ister nerede

Çekirdek servis `uygulama/`, ajan servisi `ajan/` klasöründedir. Ekran dosyaları `web/` içindedir.

| İster | Ne | Dosya | Uç nokta veya komut |
|---|---|---|---|
| 1.1 | Veriyi içe aktarma ve veritabanı | `uygulama/ice_aktar.py`, `uygulama/veritabani.py` | `python -m uygulama.ice_aktar` |
| 1.2 | Yerleşim listesi, filtre ve sıralama | `uygulama/sorgular.py`, `web/listeler.js` | `GET /api/yerlesimler` |
| 1.3 | Yol listesi ve filtreler | `uygulama/sorgular.py`, `web/listeler.js` | `GET /api/yollar` |
| 1.4 | Renkli harita | `web/harita.js` | `GET /` |
| 1.5 | Durum değiştirme ve geçmiş | `uygulama/sorgular.py`, `web/harita.js` | `PATCH /api/yollar/{id}/durum`, `GET /api/yollar/{id}/gecmis` |
| 1.6 | Yerleşim detayı, komşular | `uygulama/sorgular.py`, `web/listeler.js` | `GET /api/yerlesimler/{id}` |
| 1.7 | API ve hata kodları (404, 400) | `uygulama/main.py` | `GET /docs` |
| 1.8 | README | `README.md` | |
| 2.1 | Hava verisi | `uygulama/main.py`, `uygulama/sorgular.py` | `GET /hava?ilce=Hizan&saat=05` |
| 2.2 | Risk motoru | `uygulama/risk.py` | `GET /api/yollar?saat=03` |
| 2.3 | En yakın hastane rotası | `uygulama/rota.py`, `web/rota.js` | `GET /api/rota?kaynak=K06&arac=4x4&saat=07` |
| 2.4 | Haritada saat seçici | `web/saat.js` | `GET /` |
| 2.5 | Risk ve rota testleri | `testler/test_modul2.py` | `python -m pytest` |
| 2.6 | Git dalları ve Pull Request | GitHub: `main`, `dev`, `feature/*` | |
| 2.7 | Her push'ta otomatik test | `.github/workflows/testler.yml` | |
| 3.1 | İki servis ve ortak anahtar | `uygulama/ic_servis.py`, `ajan/main.py` | `GET /ic/karar` (`X-Servis-Anahtari` başlığı ister) |
| 3.2 | Soruyu çözüp gerekçeli cevap verme | `ajan/cozumleyici.py`, `ajan/main.py`, `web/sor.js` | `POST :8001/soru` |
| 3.3 | Sayılar sadece motordan | `uygulama/sorgular.py` (`karar_bilgisi`), `ajan/main.py` | `GET /ic/karar` |
| 3.4 | Tek komut, sağlık ve adım kaydı | `docker-compose.yml`, `Dockerfile`, `ajan/main.py` | `docker compose up`, `GET :8000/health`, `GET :8001/health` |
| 3.5 | Hava alınamazsa son bilinen veri | `uygulama/hava_kaynagi.py` | `POST :8001/soru` cevabındaki `hava_verisi` |
| S1 | Fırtına kapatma listesi | `uygulama/kapatma_aktar.py` | `GET /api/ulasim/kesilen-koyler` |
| S5 | Kirli veriyi yakalayıp raporlama | `uygulama/veri_denetle.py`, `testler/test_s5_kirli_veri.py` | `python -m uygulama.ice_aktar veri/S5_yerlesimler_v2.json veri/S5_yollar_v2.json` |
| S4 | Valiliğin gece ve çamur kuralları | `uygulama/risk.py`, `testler/test_s4_valilik.py` | `GET /api/yollar?saat=12` |

Yapılmayan ister yok. Bilinmesi gerekenler:

- **2.2 ve S4:** Valilik kuralları gece puanlarını artırdı. Bu yüzden `ornek_testler.json` içindeki iki gece örneği artık bir puan fazla çıkar: Y26 01:00'de 4 yerine 5 (kapalı), Y29 03:00'te 6 yerine 7. Testler bu iki ek puanı çıkarıp 5 örneğin de tuttuğunu denetler.
- **3.2:** Yapay zekâ anahtarı girilmemişse ajan soruyu yazılı kurallarla çözer. Yapay zekâ bağlantısı kodda var, gerçek bir anahtarla denenmedi.
