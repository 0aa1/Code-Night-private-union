// Kişi 2: harita, yol detayı ve durum değiştirme. Görev: gorevler/kisi-2-harita.md

const yolCizgileri = new Map();
const yerlesimIsaretleri = [];
const yolDesenleri = { acik: null, riskli: "10 7", kapali: "1 8" };
let filtredekiYollar = null;
let harita2b = null;        // rota çizimi de bu haritayı kullanır
let yerlesimNoktalari = new Map(); // yerleşim id -> [lat, lon]

function yolRenginiGuncelle(yol) {
  yolCizgileri.get(yol.id)?.setStyle({
    color: DURUM_RENGI[yol.durum],
    dashArray: yolDesenleri[yol.durum],
  });
}

function yolCiz(harita, yol, noktalar) {
  const koordinatlar = [noktalar.get(yol.baslangic), noktalar.get(yol.bitis)];
  // Geniş, görünmez çizgiye dokunmak ince çizgiyi hedeflemekten daha kolay.
  const dokunmaAlani = L.polyline(koordinatlar, { weight: 22, opacity: 0 }).addTo(harita);
  dokunmaAlani.on("click", () => haberVer("yol-sec", yol.id));

  const cizgi = L.polyline(koordinatlar, {
    weight: 4, interactive: false, className: "yol-cizgi",
    opacity: filtredekiYollar && !filtredekiYollar.has(yol.id) ? 0.2 : 1,
  }).addTo(harita);
  cizgi.getElement().dataset.yol = yol.id;
  yolCizgileri.set(yol.id, cizgi);
  yolRenginiGuncelle(yol);
}

// Saat ya da durum değişince bütün çizgileri yeniden boyar.
let boyamaIstegi = 0;
async function yollariBoya() {
  const buIstek = ++boyamaIstegi;
  const yollar = await yollariGetir();
  if (buIstek === boyamaIstegi) yollar.forEach(yolRenginiGuncelle);
}
dinle("saat-degisti", yollariBoya);
dinle("durum-degisti", yollariBoya);

dinle("yol-filtresi", (idler) => {
  filtredekiYollar = idler == null ? null : new Set(idler);
  for (const [id, cizgi] of yolCizgileri) {
    cizgi.setStyle({ opacity: filtredekiYollar && !filtredekiYollar.has(id) ? 0.2 : 1 });
  }
});

function yerlesimCiz(harita, yerlesim) {
  const { id, ad, lat, lon, hastane } = yerlesim;
  const simge = el("span", { class: "yerlesim-simge", "aria-hidden": "true" }, hastane ? "H" : "●");
  const aciklama = hastane ? `${ad} (hastane)` : ad;
  const isaret = L.marker([lat, lon], {
    icon: L.divIcon({
      className: hastane ? "hastane-isareti" : "koy-isareti",
      html: simge, iconSize: [18, 18],
    }),
    title: aciklama,
    zIndexOffset: hastane ? 100 : 0,
  }).addTo(harita);
  isaret.getElement().setAttribute("aria-label", aciklama);
  isaret.bindTooltip(el("span", {}, ad), {
    permanent: true, direction: "right", offset: [10, 0], className: "koy",
  });
  const adiGoster = () => yerlesimAdlariniYerlestir(harita, isaret);
  const adlariSifirla = () => yerlesimAdlariniYerlestir(harita);
  isaret.on("mouseover", adiGoster).on("mouseout", adlariSifirla);
  isaret.getElement().addEventListener("focus", adiGoster);
  isaret.getElement().addEventListener("blur", adlariSifirla);
  isaret.on("click", () => {
    adiGoster();
    haberVer("yerlesim-sec", id);
  });
  yerlesimIsaretleri.push(isaret);
}

function kutularKesisiyor(a, b) {
  return a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
}

function yerlesimAdlariniYerlestir(harita, secili) {
  const konteyner = harita.getContainer();
  const alan = konteyner.getBoundingClientRect();
  const kontroller = [...konteyner.querySelectorAll(".leaflet-control")].map((e) => e.getBoundingClientRect());
  const yerAyrilanlar = yerlesimIsaretleri.map((isaret) => isaret.getElement().getBoundingClientRect());
  const sirali = secili ? [secili, ...yerlesimIsaretleri.filter((isaret) => isaret !== secili)] : yerlesimIsaretleri;
  // Tıklanan veya odaklanan işaretçinin adı önce yer alır; diğer adlar ona göre yerleşir.
  for (const isaret of sirali) {
    const etiket = isaret.getTooltip().getElement();
    const kutu = etiket.getBoundingClientRect();
    const sigiyor = kutu.left >= alan.left && kutu.right <= alan.right &&
      kutu.top >= alan.top && kutu.bottom <= alan.bottom;
    const engeller = isaret === secili ? kontroller : [...kontroller, ...yerAyrilanlar];
    const goster = sigiyor && !engeller.some((diger) => kutularKesisiyor(kutu, diger));
    etiket.style.visibility = goster ? "" : "hidden";
    if (goster) yerAyrilanlar.push(kutu);
  }
}

function lejantEkle(harita) {
  const lejant = L.control({ position: "topright" });
  lejant.onAdd = () => el("div", { class: "lejant", "aria-label": "Yol durumları" },
    ...Object.entries(DURUM_ADI).map(([durum, ad]) => {
      const ornek = el("span", { "aria-hidden": "true" });
      ornek.style.borderTop = `3px ${{ acik: "solid", riskli: "dashed", kapali: "dotted" }[durum]} ${DURUM_RENGI[durum]}`;
      ornek.style.width = "24px";
      return el("div", {}, ornek, ad);
    }));
  lejant.addTo(harita);
}

async function haritayiAc() {
  const harita = L.map("harita", { zoomSnap: 0.25 });
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(harita);

  try {
    const [yerlesimler, yollar] = await Promise.all([api("/yerlesimler"), api("/yollar")]);
    const noktalar = new Map(yerlesimler.map(({ id, lat, lon }) => [id, [lat, lon]]));
    harita2b = harita;
    yerlesimNoktalari = noktalar;
    harita.fitBounds([...noktalar.values()], { paddingTopLeft: [24, 24], paddingBottomRight: [24, 150] });
    for (const yol of yollar) yolCiz(harita, yol, noktalar);
    // Sınırlı etiket alanında hastanelere öncelik ver.
    for (const yerlesim of yerlesimler.toSorted((a, b) => Number(b.hastane) - Number(a.hastane))) {
      yerlesimCiz(harita, yerlesim);
    }
    lejantEkle(harita);
    harita.on("moveend zoomend", () => yerlesimAdlariniYerlestir(harita));
    new ResizeObserver(() => {
      harita.invalidateSize({ pan: false });
      yerlesimAdlariniYerlestir(harita);
    }).observe(harita.getContainer());
  } catch (hata) {
    harita.setView([38.4, 42.1], 9);
    const mesaj = L.control({ position: "topright" });
    mesaj.onAdd = () => el("div", { class: "lejant", role: "alert" }, hata.message);
    mesaj.addTo(harita);
  }
}

// Tarayıcı varsayılan favicon.ico adresini istemesin diye mevcut işaretçi simgesini kullan.
if (!document.querySelector('link[rel~="icon"]')) {
  document.head.append(el("link", { rel: "icon", href: "leaflet/images/marker-icon.png" }));
}
haritayiAc();

let secimSayaci = 0; // her yeni seçimde artar; geç gelen cevaplar paneli ezmesin diye
const devamEdenKayitlar = new Map();

dinle("yol-sec", yolDetayiniAc);
// Yerleşime tıklanınca paneli listeler.js doldurur; o zaman yoldan gelen geç cevap güncel değil.
dinle("yerlesim-sec", () => { secimSayaci += 1; });

// Yolun bilgilerini, formu ve geçmişi tek seferde getirir.
async function yolDetayiniAc(yolId) {
  const buSecim = ++secimSayaci;
  try {
    // Aynı yol tekrar açılırsa yeni panel, kayıttan sonraki veriyi okur.
    await devamEdenKayitlar.get(yolId);
    if (buSecim !== secimSayaci) return;
    const [yol, gecmis] = await Promise.all([api(`/yollar/${yolId}`), api(`/yollar/${yolId}/gecmis`)]);
    if (buSecim !== secimSayaci) return; // bu arada başka yol ya da yerleşim seçildi
    yolPaneliKur(yol, gecmis);
  } catch (hata) {
    if (buSecim !== secimSayaci) return;
    detayGoster(el("h2", {}, "Yol açılamadı"), el("p", { class: "mesaj hata" }, hata.message));
  }
}

// Paneli ve formu kurar. Başarılı kayıtta panel yeniden çizilmez,
// böylece formda yazılı değerler yerinde kalır.
function yolPaneliKur(yol, gecmis) {
  const riskKabi = el("div", {});
  acikYolRiski = { id: yol.id, kap: riskKabi };
  riskiYaz();
  const durumYeri = el("dd", {}, durumEtiketi(yol.durum));
  const gecmisKabi = el("div", {}, gecmisIcerigi(gecmis));
  const mesaj = el("p", { class: "mesaj", role: "status" });
  const dugme = el("button", { type: "submit", onclick: (olay) => {
    if (olay.detail > 1) olay.preventDefault();
  } }, "Kaydet");

  const durumGirdileri = Object.entries(DURUM_ADI).map(([durum, ad]) =>
    el("label", {},
      el("input", { type: "radio", class: durum, name: "durum", value: durum, checked: durum === yol.durum }),
      el("span", { class: durum }, ad)));

  const kimGirdi = el("input", { type: "text", name: "kim", autocomplete: "name", placeholder: "Örn. Ahmet Yılmaz" });
  const gerekceGirdi = el("textarea", { name: "gerekce", rows: 3, placeholder: "Örn. Kar kalınlığı 40 cm, köy yolu kapandı" });

  const form = el("form", { class: "degistir", onsubmit: (olay) => {
    olay.preventDefault();
    // Kilit ilk isteği başlatırken alınır; ikinci tıklama yeni istek gönderemez.
    if (devamEdenKayitlar.has(yol.id)) return;
    devamEdenKayitlar.set(yol.id, durumuKaydet());
  } },
    el("fieldset", { "aria-label": "Yeni durum" }, ...durumGirdileri),
    el("label", {}, "Değiştiren kişi", kimGirdi),
    el("label", {}, "Gerekçe", gerekceGirdi),
    dugme,
    mesaj);

  async function durumuKaydet() {
    dugme.disabled = true;
    mesajYaz(mesaj, "Kaydediliyor…");
    const secilen = new FormData(form);
    try {
      const guncel = await api(`/yollar/${yol.id}/durum`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          durum: secilen.get("durum"),
          kim: secilen.get("kim"),
          gerekce: secilen.get("gerekce"),
        }),
      });
      durumYeri.replaceChildren(durumEtiketi(guncel.durum));
      mesajYaz(mesaj, `Yol ${DURUM_ADI[guncel.durum]} olarak kaydedildi.`, "tamam");
      yolRenginiGuncelle(guncel);
      try {
        gecmisKabi.replaceChildren(gecmisIcerigi(await api(`/yollar/${guncel.id}/gecmis`)));
      } catch (hata) {
        mesajYaz(mesaj, `Durum kaydedildi ama geçmiş yenilenemedi: ${hata.message}`, "hata");
      } finally {
        haberVer("durum-degisti", guncel.id);
      }
    } catch (hata) {
      mesajYaz(mesaj, hata.message, "hata"); // sunucunun Türkçe mesajı; form değerleri yerinde
    } finally {
      devamEdenKayitlar.delete(yol.id);
      dugme.disabled = false;
    }
  }

  detayGoster(
    el("h2", {}, `${yol.baslangic_ad} → ${yol.bitis_ad}`),
    el("dl", {}, ...bilgiSatirlari(yol, durumYeri)),
    riskKabi,
    el("h3", {}, "Durum değiştir"),
    form,
    el("h3", {}, "Geçmiş"),
    gecmisKabi,
  );
}

// Yolun künyesi: dt/dd çiftleri. Durum satırı dışarıdan verilir ki sonra yerinde güncellenebilsin.
function bilgiSatirlari(yol, durumYeri) {
  const satir = (ad, deger) => [el("dt", {}, ad), el("dd", {}, deger)];
  return [
    satir("Yol", yol.id),
    [el("dt", {}, "Elle girilen durum"), durumYeri],
    satir("Uzunluk", sayi(yol.uzunluk_km, " km")),
    satir("Yol tipi", TIP_ADI[yol.tip] ?? "bilinmiyor"),
    satir("En yüksek rakım", sayi(yol.en_yuksek_rakim_m, " m")),
    satir("Hava bölgesi", yol.hava_bolgesi ?? "bilinmiyor"),
  ].flat();
}

// Saat seçiliyse puanın nereden geldiğini yazar. Form silinmesin diye sadece bu bölüm yenilenir.
const ETKEN_ADI = { yol_tipi: "Yol tipi", kar: "Kar", ruzgar: "Rüzgâr", rakim: "Rakım", buzlanma: "Buzlanma" };
let acikYolRiski = null;
async function riskiYaz() {
  if (!acikYolRiski) return;
  const { id, kap } = acikYolRiski;
  if (seciliSaat === null) return kap.replaceChildren();
  const saat = seciliSaat;
  const yol = await api(`/yollar/${id}?saat=${saat}`);
  if (kap !== acikYolRiski.kap || saat !== seciliSaat) return; // bu arada başka yol veya saat seçildi
  const { kar_cm, ruzgar_kmh, sicaklik_c } = yol.hava;
  kap.replaceChildren(
    el("h3", {}, `Saat ${saatYazisi(saat)} riski`),
    el("p", {}, durumEtiketi(yol.durum), ` ${yol.puan} puan`),
    el("p", {}, `${yol.hava_bolgesi}: kar ${sayi(kar_cm, " cm")}, rüzgâr ${sayi(ruzgar_kmh, " km/s")}, ${sayi(sicaklik_c, " °C")}`),
    el("dl", {}, ...Object.entries(yol.etkenler).flatMap(([etken, puan]) => [el("dt", {}, ETKEN_ADI[etken]), el("dd", {}, `+${puan}`)])));
}
dinle("saat-degisti", riskiYaz);
dinle("durum-degisti", riskiYaz);

function mesajYaz(yer, metin, tur = "") {
  yer.className = tur ? `mesaj ${tur}` : "mesaj";
  yer.textContent = metin;
}

// Geçmiş listesi; hiç değişiklik yoksa boş açıklama döner (ul içine p konmaz).
function gecmisIcerigi(gecmis) {
  if (gecmis.length === 0) return el("p", { class: "bos" }, "Bu yolda henüz durum değişikliği yok.");
  return el("ul", { class: "gecmis" }, ...gecmis.map(gecmisSatiri));
}

function gecmisSatiri(kayit) {
  return el("li", {},
    el("small", {}, `${zamanYaz(kayit.zaman)} · ${kayit.kim ?? "bilinmiyor"}`),
    el("p", {}, gecmisDurumEtiketi(kayit.eski_durum), " → ", gecmisDurumEtiketi(kayit.yeni_durum)),
    el("p", {}, kayit.gerekce ?? "bilinmiyor")); // gerekçe düz metin olarak eklenir, HTML olarak çalışmaz
}

// Sunucu UTC gönderir, tarayıcı kendi yerel saatine çevirir.
function zamanYaz(zaman) {
  const an = new Date(zaman);
  if (!zaman || Number.isNaN(an.getTime())) return "bilinmiyor";
  const tarih = an.toLocaleDateString("tr-TR", { day: "2-digit", month: "long", year: "numeric" });
  const saat = an.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  return `${tarih} ${saat}`;
}

const gecmisDurumEtiketi = (durum) => (durum in DURUM_ADI ? durumEtiketi(durum) : "bilinmiyor");
