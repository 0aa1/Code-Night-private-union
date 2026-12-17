// Rota sekmesi: yerleşim, araç ve saat seçilir, sunucu en yakın hastaneye güvenli rotayı bulur.
// Hesap burada yapılmaz, uygulama/rota.py yapar. Bu dosya sorar, yazar ve haritalara çizdirir.
const ARAC_ADI = { "4x4": "Ambulans (4x4)", standart: "Standart araç" };
const rotaKaynagi = el("select", { name: "kaynak" });
const rotaSonucu = el("div", { class: "rota-sonucu", role: "status" });
const rotaFormu = el("form", { class: "filtre rota-formu", onchange: rotaBul, onsubmit: (olay) => { olay.preventDefault(); rotaBul(); } },
  el("label", {}, "Nereden", rotaKaynagi),
  el("label", {}, "Araç", el("select", { name: "arac" }, ...Object.entries(ARAC_ADI).map(([deger, ad]) => el("option", { value: deger }, ad)))));
const rotaPaneli = el("div", { role: "tabpanel", "aria-label": "Rota" }, rotaFormu, rotaSonucu);
let rotaAcik = false; // rota sekmesi açık değilken haritaya rota çizilmez
let rotaIstegi = 0;

async function rotaBul() {
  const buIstek = ++rotaIstegi;
  if (seciliSaat === null) {
    haberVer("rota-cizilsin", null);
    return rotaSonucu.replaceChildren(el("p", { class: "bos" }, "Haritadaki çubuktan bir saat seç. Yolların riski saate göre değişiyor."));
  }
  const secim = new URLSearchParams({ ...Object.fromEntries(new FormData(rotaFormu)), saat: seciliSaat });
  try {
    const rota = await api(`/rota?${secim}`);
    if (buIstek !== rotaIstegi) return; // bu arada başka bir seçim yapıldı
    rotaSonucu.replaceChildren(...rotaYazisi(rota));
    haberVer("rota-cizilsin", rotaAcik && rota.yollar.length ? rota : null);
  } catch (hata) {
    rotaSonucu.replaceChildren(el("p", { class: "mesaj hata" }, hata.message));
  }
}

function rotaYazisi(rota) {
  const baslik = `${rota.kaynak_ad}, saat ${saatYazisi(rota.saat)}`;
  if (rota.sonuc === "ULAŞILAMAZ") {
    return [el("h3", {}, baslik), el("p", { class: "ulasilamaz" }, "ULAŞILAMAZ"),
      el("p", {}, `${ARAC_ADI[rota.arac]} bu saatte hiçbir hastaneye gidemiyor.`)];
  }
  return [
    el("h3", {}, baslik),
    el("p", { class: "rota-hedef" }, `${rota.hastane_ad} hastanesi`),
    el("p", {}, `Maliyet ${sayi(rota.maliyet)}, yol ${sayi(rota.uzunluk_km, " km")}. Riskli yolun uzunluğu 1,5 kat sayılır.`),
    rota.ayni_maliyetli_hastaneler.length ? el("p", { class: "mesaj" }, "Aynı maliyette başka hastane de var.") : null,
    el("ol", { class: "satirlar" }, ...rota.adimlar.map((adim) => satir("yol-sec", adim.yol,
      el("b", {}, `${adim.nereden} → ${adim.nereye}`), durumEtiketi(adim.durum),
      el("small", {}, adim.yol), el("small", { class: "sag" }, sayi(adim.uzunluk_km, " km"))))),
  ].filter(Boolean);
}

async function rotayiBaslat() {
  const yerlesimler = await api("/yerlesimler");
  const koyler = yerlesimler.filter((yer) => yer.tur === "koy");
  const merkezler = yerlesimler.filter((yer) => yer.tur === "merkez");
  for (const [baslik, grup] of [["Köyler", koyler], ["İlçe merkezleri", merkezler]]) {
    rotaKaynagi.append(el("optgroup", { label: baslik }, ...grup.map((yer) => el("option", { value: yer.id }, yer.ad))));
  }
  rotaBul();
}
dinle("saat-degisti", rotaBul);
dinle("durum-degisti", rotaBul);
// Haritada ya da listede bir yere tıklanınca rotanın başlangıcı da orası olsun.
dinle("yerlesim-sec", (id) => { rotaKaynagi.value = id; rotaBul(); });
dinle("sekme-degisti", (ad) => { rotaAcik = ad === "Rota"; rotaBul(); });
rotayiBaslat();
