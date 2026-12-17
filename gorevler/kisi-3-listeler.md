# Kişi 3: listeler, yerleşim detayı, README (1.2, 1.3, 1.6 ve 1.8, 6 puan)

Aşağıdakini kendi yapay zekâna yapıştır. Proje klasöründe çalışıyorsa dosyaları kendisi okur, sohbette çalışıyorsan `web/ortak.js` ve `web/index.html` dosyalarını da ekle.

```
CLAUDE.md ve web/ortak.js dosyalarını oku. Ben Kişi 3'üm, sadece web/listeler.js ve README.md yazıyorum. ortak.js'deki api, el, sayi, durumEtiketi, detayGoster, haberVer ve dinle hazır.

#listeler içinde iki sekme olsun: Yollar ve Yerleşimler.

1.2 Yerleşim listesi (2 puan)
- GET /api/yerlesimler?ilce=Hizan&sirala=nufus&yon=azalan
- İlçe filtresi, sıralama (ad, rakim, nufus) ve yön (artan, azalan). Sıralamayı sunucu yapar, ekranda tekrar sıralama.
- Merkezlerin nüfusu veride yok (null). "bilinmiyor" yaz, 0 yazma.

1.3 Yol listesi (2 puan)
- GET /api/yollar?durum=kapali&tip=toprak&hava_bolgesi=Merkez
- Üç filtre birlikte çalışsın. "Hepsi" seçiliyse o parametreyi hiç gönderme.
- Filtre değişince haberVer("yol-filtresi", listede kalan id'ler). Yola tıklanınca haberVer("yol-sec", id).
- Sonuç yoksa boş ekran değil, ne yapılacağını söyleyen bir cümle göster.

1.6 Yerleşim detayı (1 puan)
- Listeden tıklanınca haberVer("yerlesim-sec", id). dinle("yerlesim-sec") ile GET /api/yerlesimler/{id} çağır, detayGoster ile aç.
- Bilgileri, komsular listesini ve bagli_yollar listesini göster. Komşuya tıklanınca onun detayı açılsın.

dinle("durum-degisti") gelince yol listesini yenile.

1.8 README.md (1 puan)
- Kısa açıklama, kullanılan teknolojiler, kurulum (pip install -r requirements.txt), çalıştırma, test komutu, API uçları tablosu, veride bulduğumuz Y11 çelişkisi.

Bitti sayılması için: tip toprak + hava bölgesi Merkez seçilince Y12, Y16, Y30 kalıyor. Nüfusa göre azalan sıralamada ilk sırada Gölkenarı (740), merkezler en sonda.
```

## Kâğıtta cevaplayabilmen gerekenler

- Üç filtre seçiliyken hangi adres çağrılıyor?
- Kuşkonağı'nın komşuları kim? Haritaya bakmadan `yollar.json`'dan bul. (Cevap: Karapınar, Ilıcak, Çatakbaşı)
- Sıralamayı neden ekranda değil sunucuda yapıyoruz?
