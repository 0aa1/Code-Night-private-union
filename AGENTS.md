# Kış Kalkanı (takım: Private Union)

Köyleri ve yolları tanıyan (örnek veri Bitlis, `bolge_olustur` ile her bölge), riski hesaplayan ve köyden hastaneye güvenli yolu bulan karar destek sistemi. Python (FastAPI), SQLite, sade JavaScript ve MapLibre (harita). Son teslim 07.30.

Üç kişiyiz ve **kâğıt üzerinde yapay zekâsız anlatacağız**. Anlayamadığımız kod işimize yaramaz.

- En sade çözümü yaz. Kısa fonksiyon, açık Türkçe ad. Yeni kütüphane ekleme.
- Yazmadan önce ne yapacağını 3 cümleyle anlat. Bitince kodu kısaca açıkla ve bana 3 soru sor.
- Sadece görev dosyamdaki dosyalara dokun. Başkasının dosyasında değişiklik gerekiyorsa bana söyle.
- İş kuralı sadece `uygulama/` içinde: puan `risk.py`, rota `rota.py`, sorgu `sorgular.py`. Ekran ve ajan kural hesaplamaz.
- Birimi ada yaz (`uzunluk_km`, `rakim_m`). Boş değer 0 değildir, "bilinmiyor" diye göster.
- Veride çelişki görürsen sessizce düzeltme, bana söyle.
- Çalıştırma: `python -m uvicorn uygulama.main:app --reload` ve http://localhost:8000
- Ajan (ayrı pencere): `python -m uvicorn ajan.main:app --port 8001`. İkisi birden: `docker compose up`
- Test: `python -m pytest`
- `main`'e doğrudan gönderme. `feature/...` dalı aç, Pull Request ile birleştir.

## Hesap gereken görevlerde

- Sıfırdan kod yazma, önce `python -m uygulama.hesap --help` bak. Test edilmiş araçlar: yol, rota, hastane, hastaneler, kesilen, kritik. Saate göre hesap için `--saat 5` ekle, standart araç için `--risklisiz`.
- Hesap temiz veriden başlar (`yollar.json` + kapatma listeleri). `kis_kalkani.db` içinde bizim denemelerimiz var, cevap için kullanma.
- Önceki duyuruların hâlâ geçerli olup olmadığını görev metninden oku. Yazmıyorsa iki hali de hesapla ve bana sor.
- "DİKKAT, aynı uzaklıkta" uyarısı çıkarsa beraberliği bana söyle, kendin seçme.
- Cevabı ikinci ve bağımsız bir yöntemle doğrula. Tutmuyorsa teslim etme.
- Sağlama: S1'in doğru cevabı K03, K04, K05, K08 ve 915. Bunu bulamayan bir araca güvenme.
