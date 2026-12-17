# Kişi 2: harita ve durum değiştirme (1.4 ve 1.5, 5 puan)

Aşağıdakini kendi yapay zekâna yapıştır. Proje klasöründe çalışıyorsa dosyaları kendisi okur, sohbette çalışıyorsan `web/ortak.js` ve `web/index.html` dosyalarını da ekle.

```
CLAUDE.md ve web/ortak.js dosyalarını oku. Ben Kişi 2'yim, sadece web/harita.js yazıyorum. Leaflet yüklü, ortak.js'deki api, el, detayGoster, haberVer ve dinle hazır.

1.4 Harita (3 puan)
- #harita içine OpenStreetMap altlıklı Leaflet haritası kur, kaynak yazısı görünsün.
- GET /api/yerlesimler: merkezler (tur "merkez", hastane true) ve köyler farklı işaretlensin. Haritayı hepsi sığacak şekilde aç.
- GET /api/yollar: her yol baslangic ve bitis yerleşimlerinin lat/lon noktaları arasında çizgi. Renk DURUM_RENGI'nden: açık yeşil, riskli turuncu, kapalı kırmızı. Renk körü biri için çizgi biçimi de farklı olsun.
- Renklerin anlamını gösteren küçük bir açıklama kutusu koy.
- Yerleşime tıklanınca haberVer("yerlesim-sec", id), yola tıklanınca haberVer("yol-sec", id).
- dinle("yol-filtresi", idler): listede olmayan yollar soluklaşsın.

1.5 Durum değiştirme (2 puan)
- dinle("yol-sec", id): detayGoster ile yolun bilgileri, durum değiştirme formu ve geçmişi açılsın.
- Form: yeni durum, değiştiren kişi, gerekçe. PATCH /api/yollar/{id}/durum, gövde {"durum","kim","gerekce"}.
- Hata gelirse sunucunun mesajını formda göster. Başarılıysa çizginin rengi ve geçmiş hemen yenilensin, haberVer("durum-degisti", id) çağır.
- Geçmiş: GET /api/yollar/{id}/gecmis. Kim, ne zaman (yerel saatle), eski → yeni durum, gerekçe.

Bitti sayılması için: Y01'i kapalı yapınca harita, sayaç ve geçmiş sayfa yenilenmeden değişiyor. Aynı durumu tekrar kaydedince anlaşılır hata çıkıyor.
```

## Kâğıtta cevaplayabilmen gerekenler

- Yolun rengi nereden geliyor, kim karar veriyor?
- Formu gönderince sırayla ne oluyor? (ekran → API → veritabanı → ekran)
- Gerekçeye `<b>` yazılırsa ne olur, neden?
