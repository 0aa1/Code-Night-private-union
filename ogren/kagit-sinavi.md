# Kâğıt sınavı provası

Biri sorsun, diğerleri telefonsuz kâğıda yazsın. Sonra cevaba bakın. Kura kime çıkarsa çıksın yazabilmeli.

## Sorular

1. Bir yolun durumu değişince hangi iki şey veritabanına yazılır? Neden birlikte?
2. Olmayan yol ile geçersiz durum neden farklı kod döndürür? Hangileri?
3. İlçe merkezlerinin nüfusu neden 0 değil "bilinmiyor"?
4. S1'de K16 Kuşkonağı'nın iki yolu kapalıydı. Neden listeye girmedi?
5. S1'de ulaşımı kesilen köyleri hangi yöntemle bulduk?
6. K12 Süphanaltı'nın en yakın hastanesi hangisi, kaç km? Fırtınadan önce ve sonra hesapla.
7. K10 Kartalkaya'nın en yakın hastanesi hangisi? Dikkat et.
8. K16'dan Bitlis Merkez'e iki yol var. Hangisi kısa?
9. Fırtınadan sonra Y17 de kapanırsa kaç kişi daha hastanesiz kalır?
10. Veritabanımız nerede duruyor, neden SQLite?

## Cevaplar

1. Yeni durum ve geçmiş kaydı. Biri yazılamazsa ikisi de geri alınır, yoksa kimin değiştirdiği belli olmayan bir yol kalırdı.
2. Olmayan yol **404**: aranan şey yok. Geçersiz durum **400**: istek yanlış yazılmış.
3. Veride yok. 0 yazmak "kimse yaşamıyor" demek olurdu, toplamları ve sıralamayı bozardı.
4. Y12 ve Y14 kapalı, ama **riskli yol geçilir**: Y16 ile K02'ye, Y15 ile Bitlis'e.
5. Hastanelerden başladık, kapalı olmayan yollardan gidilebilen her yeri işaretledik. İşaretsiz kalan köyün yolu yok.
6. Adilcevaz. Önce: Y27 ile doğrudan **15 km**. Sonra Y27 kapandı: Y26 + Y25 = 12 + 7 = **19 km**.
7. Berabere. Ahlat: Y24 + Y23 = 16 + 6 = 22. Tatvan: Y22 + Y21 = 13 + 9 = 22. Fırtınadan sonra Y22 kapalı, sadece Ahlat kalır.
8. Y16 + Y15 = 9 + 10 = **19 km**. Y14 + Y13 = 12 + 8 = 20 km. Kısa olan riskli yoldan geçiyor.
9. K06 ve K07: 230 + 610 = **840**. Mutki'ye çıkan diğer yol Y20 zaten kapalı.
10. Proje klasöründeki `kis_kalkani.db` dosyasında. Ayrı sunucu istemez, tek dosyadır, kurulumu yoktur.
