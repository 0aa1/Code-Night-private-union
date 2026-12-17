# Kış Kalkanı (takım: Private Union)

Bitlis köylerini ve yollarını tanıyan, riski hesaplayan ve köyden hastaneye güvenli yolu bulan karar destek sistemi. Python (FastAPI), SQLite, sade JavaScript ve Leaflet. Son teslim 07.30.

Üç kişiyiz ve **kâğıt üzerinde yapay zekâsız anlatacağız**. Anlayamadığımız kod işimize yaramaz.

- En sade çözümü yaz. Kısa fonksiyon, açık Türkçe ad. Yeni kütüphane ekleme.
- Yazmadan önce ne yapacağını 3 cümleyle anlat. Bitince kodu kısaca açıkla ve bana 3 soru sor.
- Sadece görev dosyamdaki dosyalara dokun. Başkasının dosyasında değişiklik gerekiyorsa bana söyle.
- İş kuralı sadece `uygulama/sorgular.py` içinde. Ekran kural hesaplamaz.
- Birimi ada yaz (`uzunluk_km`, `rakim_m`). Boş değer 0 değildir, "bilinmiyor" diye göster.
- Veride çelişki görürsen sessizce düzeltme, bana söyle.
- Çalıştırma: `python -m uvicorn uygulama.main:app --reload` ve http://localhost:8000
- Test: `python -m pytest`
