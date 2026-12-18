# Modül 1 planı

| Kişi | İşi | İsterler | Puan | Dosyaları |
|---|---|---|---|---|
| 1 | Veritabanı, API, birleştirme, teslim | 1.1, 1.7 | 4 | `uygulama/`, `testler/`, `web/ortak.js` |
| 2 | Harita, yol detayı, durum değiştirme | 1.4, 1.5 | 5 | `web/harita.js` |
| 3 | Listeler, yerleşim detayı, README | 1.2, 1.3, 1.6, 1.8 | 6 | `web/listeler.js`, `README.md` |

`web/stil.css` ortak. Kendi bölümünün altına ekle, başkasınınkini değiştirme.

## Saatler

| Saat | Ne |
|---|---|
| 20.00'ye kadar | Kişi 1 temeli GitHub'a yükler. Herkes indirir ve açıldığını görür |
| 20.00 - 21.15 | Herkes kendi parçası |
| 21.15 - 21.40 | Birleştirme, baştan sona deneme, **ilk teslim** (sonradan güncellenebilir) |
| 21.40 - 22.00 | Herkes kendi kodunu diğer ikisine 5 dakika anlatır, birbirine soru sorar |

## Sürpriz görev gelince

Herkes elindekini bırakır. Biri kodu yazar, biri örnek veriyle elle hesaplayıp sonucu doğrular, biri metni takip edip teslim formunu doldurur. Her görevde roller değişir.

## Git

Modül 1'de `main` üzerinde çalıştık. Modül 2'den beri herkes kendi dalında çalışır, Pull Request ile birleştirir:

```
git checkout main
git pull
git checkout -b feature/isin-adi
git add .
git commit -m "Harita: yolları duruma göre renklendir"
git push -u origin feature/isin-adi
```
