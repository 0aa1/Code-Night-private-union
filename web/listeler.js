// Kişi 3: yol ve yerleşim listeleri, filtreler, yerleşim detayı.
// Kural burada değil: filtreleme ve sıralamayı sunucu yapar, bu dosya sadece ister ve gösterir.

// ---------- Küçük parçalar ----------
// Örnek: secimKutusu("Durum", "durum", [["", "Hepsi"], ["acik", "Açık"]])
function secimKutusu(baslik, ad, secenekler) {
  return el("label", {}, baslik,
    el("select", { name: ad }, ...secenekler.map(([deger, yazi]) => el("option", { value: deger }, yazi))));
}

// Tıklanınca diğer dosyalara haber veren liste satırı.
function satir(olayAdi, id, ...icerik) {
  return el("li", {}, el("button", { type: "button", onclick: () => haberVer(olayAdi, id) }, ...icerik));
}

// Formdaki dolu alanları { durum: "acik", tip: "toprak" } olarak verir.
// "Hepsi"nin değeri boştur. Boş olanı göndermiyoruz, yoksa sunucu geçersiz durum sanıp 400 verir.
function doluAlanlar(form) {
  return Object.fromEntries([...new FormData(form)].filter(([, deger]) => deger !== ""));
}

// Listeyi sunucudan doldurur ve gelen kayıtları döndürür.
async function listeyiDoldur(liste, getir, satirYap) {
  // Filtre hızlı değişirse eski cevap yeniden sonra gelebilir. Sadece son isteğin cevabı gösterilir.
  const istekNo = (liste.sonIstek ?? 0) + 1;
  liste.sonIstek = istekNo;
  let kayitlar = [];
  let bosMesaji = "Bu filtreye uyan kayıt yok. Filtrelerden birini Hepsi yapın.";
  try {
    kayitlar = await getir();
  } catch (hata) {
    bosMesaji = hata.message;
  }
  if (istekNo !== liste.sonIstek) return null;
  const satirlar = kayitlar.map(satirYap);
  liste.replaceChildren(...(satirlar.length ? satirlar : [el("li", { class: "bos" }, bosMesaji)]));
  return kayitlar;
}

// ---------- 1.3 Yol listesi ----------
const ilceKutusu = secimKutusu("İlçe", "ilce", [["", "Hepsi"]]);          // ilçeler aşağıda eklenir
const havaKutusu = secimKutusu("Hava bölgesi", "hava_bolgesi", [["", "Hepsi"]]);

const yolFormu = el("form", { class: "filtre", onchange: yollariYenile },
  secimKutusu("Durum", "durum", [["", "Hepsi"], ...Object.entries(DURUM_ADI)]),
  secimKutusu("Tip", "tip", [["", "Hepsi"], ...Object.entries(TIP_ADI)]),
  havaKutusu);
const yolListesi = el("ul", { class: "satirlar" });

const yolSatiri = (yol) => satir("yol-sec", yol.id,
  el("b", {}, `${yol.baslangic_ad} - ${yol.bitis_ad}`), durumEtiketi(yol.durum),
  el("small", {}, `${yol.id}, ${TIP_ADI[yol.tip].toLocaleLowerCase("tr")}, hava: ${yol.hava_bolgesi}`),
  el("small", { class: "sag" }, sayi(yol.uzunluk_km, " km")));

async function yollariYenile() {
  const yollar = await listeyiDoldur(yolListesi, () => yollariGetir(doluAlanlar(yolFormu)), yolSatiri);
  if (yollar) haberVer("yol-filtresi", yollar.map((yol) => yol.id)); // harita diğer yolları soluklaştırır
}

// ---------- 1.2 Yerleşim listesi ----------
const yerlesimFormu = el("form", { class: "filtre", onchange: yerlesimleriYenile },
  ilceKutusu,
  secimKutusu("Sırala", "sirala", [["ad", "Ada göre"], ["rakim", "Rakıma göre"], ["nufus", "Nüfusa göre"]]),
  secimKutusu("Yön", "yon", [["artan", "Artan"], ["azalan", "Azalan"]]));
const yerlesimListesi = el("ul", { class: "satirlar" });

const yerlesimSatiri = (yer) => satir("yerlesim-sec", yer.id,
  el("b", {}, yer.ad), el("span", { class: "sag" }, sayi(yer.rakim_m, " m")),
  el("small", {}, yer.tur === "merkez" ? "İlçe merkezi, hastane var" : `Köy, ${yer.ilce}`),
  // Merkezlerin nüfusu veride yok. 0 yazmak yanlış bilgi olur.
  el("small", { class: "sag" }, yer.nufus == null ? "nüfus bilinmiyor" : `${sayi(yer.nufus)} kişi`));

function yerlesimleriYenile() {
  return listeyiDoldur(yerlesimListesi, () => api(`/yerlesimler?${new URLSearchParams(doluAlanlar(yerlesimFormu))}`), yerlesimSatiri);
}

// ---------- 1.6 Yerleşim detayı ----------
async function yerlesimDetayiAc(id) {
  let yer;
  try {
    yer = await api(`/yerlesimler/${encodeURIComponent(id)}`);
  } catch (hata) {
    return detayGoster(el("h2", {}, "Yerleşim açılamadı"), el("p", { class: "mesaj hata" }, hata.message));
  }
  const bilgiler = [["İlçe", yer.ilce], ["Rakım", sayi(yer.rakim_m, " m")], ["Nüfus", sayi(yer.nufus)], ["Hastane", yer.hastane ? "Var" : "Yok"]];
  detayGoster(
    el("h2", {}, yer.ad),
    el("dl", {}, ...bilgiler.flatMap(([ad, deger]) => [el("dt", {}, ad), el("dd", {}, deger)])),
    el("h3", {}, `Komşu yerleşimler (${yer.komsular.length})`),
    el("ul", { class: "satirlar" }, ...yer.komsular.map((komsu) => satir("yerlesim-sec", komsu.id,
      el("b", {}, komsu.ad), durumEtiketi(komsu.durum), el("small", {}, `${komsu.yol_id} yoluyla ${sayi(komsu.uzunluk_km, " km")}`)))),
    el("h3", {}, `Bağlı yollar (${yer.bagli_yollar.length})`),
    el("ul", { class: "satirlar" }, ...yer.bagli_yollar.map(yolSatiri)));
}

// ---------- Sekmeler ----------
function sekmeYap(ad, panel, acik) {
  panel.hidden = !acik;
  const dugme = el("button", { type: "button", role: "tab", "aria-selected": String(acik) }, ad);
  dugme.addEventListener("click", () => {
    for (const sekme of sekmeler) {
      sekme.panel.hidden = sekme.dugme !== dugme;
      sekme.dugme.setAttribute("aria-selected", String(sekme.dugme === dugme));
    }
    haberVer("sekme-degisti", ad);
  });
  return { dugme, panel };
}
const sekmeler = [
  sekmeYap("Yollar", el("div", { role: "tabpanel", "aria-label": "Yollar" }, yolFormu, yolListesi), true),
  sekmeYap("Yerleşimler", el("div", { role: "tabpanel", "aria-label": "Yerleşimler" }, yerlesimFormu, yerlesimListesi), false),
  sekmeYap("Rota", rotaPaneli, false), // rota.js hazırlar
  sekmeYap("Küreme", kuremePaneli, false), // kureme.js hazırlar
  sekmeYap("Sor", sorPaneli, false), // sor.js hazırlar
];
document.querySelector("#listeler").append(
  el("div", { class: "sekmeler", role: "tablist" }, ...sekmeler.map((s) => s.dugme)),
  ...sekmeler.map((s) => s.panel));

// ---------- Başlangıç ----------
async function listeleriBaslat() {
  yollariYenile();
  const yerlesimler = (await yerlesimleriYenile()) ?? [];
  // İlçe adlarını elle yazmıyoruz, veriden çıkarıyoruz. Set aynı adı bir kez tutar.
  const ilceler = [...new Set(yerlesimler.map((yer) => yer.ilce))].sort((a, b) => a.localeCompare(b, "tr"));
  for (const kutu of [ilceKutusu, havaKutusu]) {
    kutu.querySelector("select").append(...ilceler.map((ilce) => el("option", { value: ilce }, ilce)));
  }
}
dinle("yerlesim-sec", yerlesimDetayiAc);
dinle("durum-degisti", yollariYenile);
dinle("saat-degisti", yollariYenile);
listeleriBaslat();
