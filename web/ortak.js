// Herkesin kullandığı yardımcılar. Değiştirmeden önce takıma haber ver.
const DURUM_ADI = { acik: "Açık", riskli: "Riskli", kapali: "Kapalı" };
const TIP_ADI = { asfalt: "Asfalt", stabilize: "Stabilize", toprak: "Toprak" };
const DURUM_RENGI = { acik: "#3ecb7e", riskli: "#ff9838", kapali: "#ff6257" };

// API'yi çağırır. Örnek: await api("/yollar?durum=kapali")
// Hata olursa sunucunun Türkçe mesajıyla Error fırlatır.
async function api(yol, secenekler) {
  let cevap;
  try { cevap = await fetch(`/api${yol}`, secenekler); }
  catch { throw new Error("Sunucuya ulaşılamadı. Çalıştığından emin olup tekrar deneyin."); }
  const veri = await cevap.json();
  if (!cevap.ok) throw new Error(veri.hata);
  return veri;
}

// Haritadaki saat çubuğunun seçimi. null: havaya bakma, yolun elle girilen durumunu göster.
let seciliSaat = null;

// Yolları getirir. Saat seçiliyse durumları o saatin havasına göre gelir. Örnek: yollariGetir({ tip: "toprak" })
function yollariGetir(filtre = {}) {
  const sorgu = new URLSearchParams(filtre);
  if (seciliSaat !== null) sorgu.set("saat", seciliSaat);
  return api(`/yollar?${sorgu}`);
}

// HTML öğesi üretir. Örnek: el("button", { onclick: kaydet }, "Kaydet")
// Metinler düz yazı olarak eklenir, kullanıcının yazdığı gerekçe asla kod olarak çalışmaz.
function el(etiket, ozellikler = {}, ...cocuklar) {
  const e = document.createElement(etiket);
  for (const [ad, deger] of Object.entries(ozellikler)) {
    if (ad.startsWith("on")) e.addEventListener(ad.slice(2), deger);
    else if (deger === true) e.setAttribute(ad, "");
    else if (deger !== false && deger != null) e.setAttribute(ad, deger);
  }
  e.append(...cocuklar.filter((c) => c != null));
  return e;
}

const sayi = (n, birim = "") => (n == null ? "bilinmiyor" : n.toLocaleString("tr-TR") + birim);
const durumEtiketi = (durum) => el("span", { class: `durum ${durum}` }, DURUM_ADI[durum]);

// Sağdaki detay panelini doldurur.
function detayGoster(...icerik) {
  const panel = document.querySelector("#detay");
  const kapat = el("button", { type: "button", class: "kapat", "aria-label": "Detayı kapat", onclick: () => { panel.hidden = true; } }, "×");
  panel.replaceChildren(kapat, ...icerik);
  panel.hidden = false;
}

// Dosyalar birbirini doğrudan çağırmaz, haberleşir:
//   haberVer("yol-sec", "Y01")        bir yola tıklandı       -> harita.js yol detayını açar
//   haberVer("yerlesim-sec", "K01")   bir yerleşime tıklandı  -> listeler.js yerleşim detayını açar
//   haberVer("yol-filtresi", ["Y01"]) listede kalan yollar    -> harita.js diğerlerini soluklaştırır
//   haberVer("durum-degisti", "Y01")  bir yolun durumu değişti -> herkes kendi görüntüsünü yeniler
//   haberVer("saat-degisti", 5)       başka saat seçildi (null: saat yok) -> herkes kendi görüntüsünü yeniler
//   haberVer("rota-cizilsin", rota)   rota bulundu (null: sil) -> haritalar rotayı çizer
const haberVer = (ad, bilgi) => document.dispatchEvent(new CustomEvent(ad, { detail: bilgi }));
const dinle = (ad, islev) => document.addEventListener(ad, (olay) => islev(olay.detail));

// Üstteki sayaçlar: kaç yol açık, riskli, kapalı
let ozetIstegi = 0;
async function ozetiYenile() {
  const buIstek = ++ozetIstegi;
  const yollar = await yollariGetir();
  if (buIstek !== ozetIstegi) return; // çubuk hızlı kaydırılırsa sadece son saat gösterilir
  document.querySelector("#ozet").replaceChildren(...Object.entries(DURUM_ADI).map(([durum, ad]) =>
    el("li", {}, `${yollar.filter((y) => y.durum === durum).length} ${ad.toLocaleLowerCase("tr")}`)));
}
dinle("durum-degisti", ozetiYenile);
dinle("saat-degisti", ozetiYenile);
ozetiYenile();

// Başlıktaki bölge adı: hangi bölgenin verisiyle çalışıldığını sunucu söyler.
api("/bolge").then(({ baslik }) => {
  document.querySelector("#bolge-basligi").textContent = baslik;
  document.title = `Kış Kalkanı · ${baslik}`;
}).catch(() => {}); // başlık gelmezse sayfa yine çalışır
