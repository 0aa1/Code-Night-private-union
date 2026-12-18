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

## Modül 2, Modül 3 ve S4 soruları

Puan tablosu: toprak 2, stabilize 1, asfalt 0. Kar 10/30/50 cm → 1/2/3. Rüzgâr 40/60 → 1/2. Rakım 1800+ → 1. −10 °C ve altı → 1. Gece (22-06) ve 1800+ → 1. Toprak ve 0 °C üstü → 1. Sonuç: 0-2 açık, 3-4 riskli, 5+ kapalı.

11. Y08: asfalt, en yüksek 1450 m, saat 03, kar 42 cm, rüzgâr 50, −12 °C. Kaç puan, durumu ne?
12. Y22: toprak, 2140 m, saat 12, kar 20 cm, rüzgâr 12, 3 °C. Kaç puan?
13. Y29: stabilize, 1840 m. Saat 05: kar 29, rüzgâr 38, −10 °C. Saat 06: kar 26, rüzgâr 33, −10 °C. Neden biri kapalı, biri riskli?
14. K15'ten saat 06'da ambulans Y29 (9 km, riskli) ve Y28 (6 km, açık) ile gider. Maliyet kaç?
15. Standart araç ile 4x4 hangi yollardan geçer?
16. Dijkstra ne yapar? İki cümleyle anlat.
17. Elle "açık" yapılan yol, hava kötüyse ne olur? Elle "kapalı" yapılan, hava iyiyse?
18. Neden iki servis var, ortak anahtar ne işe yarar?
19. Ajan neden maliyeti kendisi yazmıyor?
20. Hava verisi alınamazsa ne olur, kullanıcı bunu nereden anlar?

## Cevaplar (11-20)

11. Kar 2 + rüzgâr 1 + buzlanma 1 = **4, riskli**. Gece ama 1800 m'nin altında, gece puanı yok.
12. Toprak 2 + kar 1 + rakım 1 + çamur 1 = **5, kapalı**.
13. Saat 05: 1 + kar 1 + rakım 1 + buzlanma 1 + **gece 1** = 5, kapalı. Saat 06 gece sayılmaz: 4, riskli.
14. 9 × 1,5 + 6 = **19,5**.
15. Standart: sadece açık. 4x4: açık ve riskli. Kapalıdan ikisi de geçemez.
16. Başlangıçtan her seferinde en düşük maliyetle ulaşılan yere gider ve oradan komşuların maliyetini günceller. Böylece her yere en ucuz yol bulunur.
17. Elle açık havayı ezmez, yol yine kapanır. Elle kapalı her zaman kapalıdır.
18. Çekirdek hesaplar, ajan soruyu anlar. Anahtar, çekirdeğin iç kapısını yalnız ajanın kullanmasını sağlar. Anahtarsız istek **401** alır.
19. Sayı uydurmasın diye. Kural tek yerde, çekirdekte durur.
20. Ajan çökmez, son kayıtlı veriyle cevap verir. Cevaptaki `hava_verisi` alanında "son bilinen veri" ve saati yazar.
