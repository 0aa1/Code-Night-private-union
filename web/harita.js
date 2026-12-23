// Kişi 2: harita, yol detayı ve durum değiştirme. Görev: gorevler/kisi-2-harita.md
// Zemin (arazi, göl, sokaklar, binalar) OpenStreetMap'ten hazır gelir. Bizim 30 yol ve yerleşimler üstüne çizilir.
// Yolların çizgileri bölge klasöründeki yol-cizimleri.json'da durur (/api/yol-cizimleri). Sadece görünüm içindir: risk ve rota, verideki uzunluk_km ile hesaplanır.

const HAREKET_AZ = matchMedia("(prefers-reduced-motion: reduce)").matches;
const ARABA_YOLLARI = ["motorway", "trunk", "primary", "secondary", "tertiary", "minor", "service", "track"];
const yolDesenleri = { acik: null, riskli: [2, 1.4], kapali: [0.1, 1.7] }; // düz, kesikli, noktalı
const yerlesimKonumlari = new Map(); // yerleşim id -> [boylam, enlem]
let harita = null;          // harita yüklenince dolar
let yolCizimleri = {};      // yol id -> { gercek, parcalar: [{ kay, cizgi }] }
let filtredekiYollar = null;

const sekiller = (features) => ({ type: "FeatureCollection", features });

// Sokak genişliği: uzaktan ince, yaklaştıkça gerçek genişliğine yakın. "kenar" iki yandaki koyu çizgidir.
function sokakGenisligi(kenar) {
  const sinif = (anaYol, araYol, sokak, patika) => ["match", ["get", "class"],
    ["motorway", "trunk", "primary"], anaYol + kenar, ["secondary", "tertiary"], araYol + kenar * 0.8, ["minor", "service"], sokak + kenar * 0.7, patika + kenar * 0.4];
  return ["interpolate", ["exponential", 1.7], ["zoom"], 8, sinif(1.4, 0.7, 0.1, 0), 12, sinif(3.4, 2.2, 1, 0.5), 16, sinif(13, 10, 7, 3), 19, sinif(52, 40, 28, 12)];
}

const yukseklikKaynagi = () => ({ type: "raster-dem", encoding: "terrarium", tileSize: 256, maxzoom: 13, attribution: "Yükseklik: Mapzen / AWS",
  tiles: ["https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"] });

function haritaStili() {
  const sokak = (id, renk, kenar) => ({ id, type: "line", source: "osm", "source-layer": "transportation", filter: ["in", ["get", "class"], ["literal", ARABA_YOLLARI]],
    layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": renk, "line-width": sokakGenisligi(kenar) } });
  const yazi = (id, katman, boyut, renk, ek = {}, minzoom = 0) => ({ id, minzoom, type: "symbol", source: "osm", "source-layer": katman,
    layout: { "text-field": ["coalesce", ["get", "name:tr"], ["get", "name"]], "text-font": ["Noto Sans Regular"], "text-size": boyut, ...ek }, paint: { "text-color": renk, "text-halo-color": "#08100f", "text-halo-width": 1.5 } });
  return {
    version: 8,
    glyphs: "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf",
    sources: {
      osm: { type: "vector", url: "https://tiles.openfreemap.org/planet" },
      golgeKaynagi: yukseklikKaynagi(), // harita motoru gölge ve 3D arazi için ayrı kaynak istiyor
      araziKaynagi: yukseklikKaynagi(),
      // 2024 fotoğrafı eski yıllardan daha keskin. tileSize 128: ekrana iki kat sık nokta gelir, görüntü netleşir.
      uydu: { type: "raster", tileSize: 128, maxzoom: 14, tiles: ["https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2024_3857/default/g/{z}/{y}/{x}.jpg"],
        attribution: '<a href="https://s2maps.eu">Sentinel-2 cloudless</a> by <a href="https://eox.at">EOX IT Services GmbH</a> (Contains modified Copernicus Sentinel data 2024)' },
    },
    layers: [ // alttan üste doğru çizilir
      { id: "arazi", type: "background", paint: { "background-color": "#1a2a27" } },
      { id: "orman", type: "fill", source: "osm", "source-layer": "landcover", filter: ["==", ["get", "class"], "wood"], paint: { "fill-color": "#1f3a30" } },
      { id: "golge", type: "hillshade", source: "golgeKaynagi", paint: { "hillshade-exaggeration": 0.24, "hillshade-shadow-color": "#060d0c", "hillshade-highlight-color": "#54706a" } },
      { id: "uydu", type: "raster", source: "uydu", layout: { visibility: "none" } },
      { id: "su", type: "fill", source: "osm", "source-layer": "water", paint: { "fill-color": "#0d3a47" } },
      sokak("sokak-kenari", "#0d1715", 2),
      sokak("sokak", ["match", ["get", "class"], ["motorway", "trunk", "primary"], "#7d7350", "#45574f"], 0),
      { id: "bina-kenari", type: "line", source: "osm", "source-layer": "building", minzoom: 13, paint: { "line-color": "#0d1715", "line-width": 1.6 } },
      { id: "bina", type: "fill-extrusion", source: "osm", "source-layer": "building", minzoom: 13,
        paint: { "fill-extrusion-color": "#5d6f66", "fill-extrusion-height": ["max", 6, ["coalesce", ["get", "render_height"], 0]] } },
      yazi("sokak-adi", "transportation_name", 12, "#b9cbc3", { "symbol-placement": "line" }, 13.5), // uzaktan yol çizgisini bölmesin
      yazi("su-adi", "water_name", 14, "#7fc0d4"),
    ],
  };
}

async function haritayiAc() {
  const kap = document.querySelector("#harita");
  try {
    const [yerlesimler, cizimler, yollar] = await Promise.all([api("/yerlesimler"), fetch("/api/yol-cizimleri").then((cevap) => cevap.json()), api("/yollar")]);
    yolCizimleri = cizimler;
    const sinirlar = new maplibregl.LngLatBounds();
    for (const { id, lon, lat } of yerlesimler) {
      yerlesimKonumlari.set(id, [lon, lat]);
      sinirlar.extend([lon, lat]);
    }
    // Çizimi olmayan yol iki ucu arasında düz çizgi olarak gösterilir, detayda "temsili" yazar.
    for (const { id, baslangic, bitis } of yollar) {
      yolCizimleri[id] ??= { gercek: false, parcalar: [{ kay: 0, cizgi: [yerlesimKonumlari.get(baslangic), yerlesimKonumlari.get(bitis)] }] };
    }
    const yeni = new maplibregl.Map({ container: kap, style: haritaStili(), bounds: sinirlar, fitBoundsOptions: { padding: kap.clientWidth > 700 ? { top: 40, left: 60, right: 150, bottom: 110 } : { top: 60, left: 40, right: 50, bottom: 80 } },
      minZoom: 7.5, maxZoom: 19, maxPitch: 70, attributionControl: { compact: true }, canvasContextAttributes: { antialias: true } });
    yeni.addControl(new maplibregl.NavigationControl(), "top-left");
    await new Promise((tamam) => { yeni.once("style.load", tamam); });
    yolKatmanlariniEkle(yeni);
    yerlesimKatmanlariniEkle(yeni, yerlesimler);
    harita = yeni;
    await yollariBoya();
    haberVer("harita-hazir");
  } catch (hata) {
    kap.replaceChildren(el("p", { class: "bos", role: "alert" }, `Harita açılamadı: ${hata.message}`));
  }
}

function yolKatmanlariniEkle(harita) {
  harita.addSource("yollar", { type: "geojson", data: sekiller([]), tolerance: 0.7 });
  harita.addSource("rota", { type: "geojson", data: sekiller([]) });
  const yuvarlak = { "line-cap": "round", "line-join": "round" };
  // Aynı yolu paylaşan iki kayıt üst üste binmesin diye "kay" kadar yana çizilir. Baştan sona aynı kalır, yoksa çizgi kırık görünür.
  const yanaKaydir = ["interpolate", ["linear"], ["zoom"], 8, ["*", ["get", "kay"], 4], 13, ["*", ["get", "kay"], 7]];
  const gorunurluk = ["case", ["get", "soluk"], 0.18, 1];
  const ust = "sokak-adi"; // yollarımız binaların üstünde, yazıların altında
  harita.addLayer({ id: "rota", type: "line", source: "rota", layout: yuvarlak, paint: {
    "line-color": ["case", ["get", "secili"], "#ffcf33", "#6f8d85"], "line-width": ["case", ["get", "secili"], 16, 12] } }, ust);
  harita.addLayer({ id: "yol-kenari", type: "line", source: "yollar", layout: yuvarlak, paint: { "line-color": "#08100f", "line-width": 8, "line-offset": yanaKaydir, "line-opacity": gorunurluk } }, ust);
  for (const [durum, desen] of Object.entries(yolDesenleri)) {
    harita.addLayer({ id: `yol-${durum}`, type: "line", source: "yollar", filter: ["==", ["get", "durum"], durum], layout: yuvarlak,
      paint: { "line-color": DURUM_RENGI[durum], "line-width": 4.5, "line-offset": yanaKaydir, "line-opacity": gorunurluk, ...(desen && { "line-dasharray": desen }) } }, ust);
  }
  // Parmakla da tıklanabilsin diye geniş ve görünmez bir çizgi.
  harita.addLayer({ id: "yol-dokun", type: "line", source: "yollar", paint: { "line-width": 22, "line-opacity": 0, "line-offset": yanaKaydir } }, ust);
}

function yerlesimKatmanlariniEkle(harita, yerlesimler) {
  harita.addSource("yerlesimler", { type: "geojson", data: sekiller(yerlesimler.map(({ id, ad, hastane, lon, lat }) => (
    { type: "Feature", properties: { id, ad, hastane }, geometry: { type: "Point", coordinates: [lon, lat] } }))) });
  const hastaneMi = ["get", "hastane"];
  harita.addLayer({ id: "yer-nokta", type: "circle", source: "yerlesimler", paint: {
    "circle-radius": ["case", hastaneMi, 10, 6], "circle-color": ["case", hastaneMi, "#ffcf33", "#edf3ee"], "circle-stroke-color": "#08100f", "circle-stroke-width": 2 } });
  harita.addLayer({ id: "yer-h", type: "symbol", source: "yerlesimler", filter: hastaneMi,
    layout: { "text-field": "H", "text-font": ["Noto Sans Bold"], "text-size": 13, "text-allow-overlap": true, "text-ignore-placement": true }, paint: { "text-color": "#221a00" } });
  // Adlar sığmazsa harita bazılarını kendisi gizler. Önce hastaneler yazılır.
  harita.addLayer({ id: "yer-ad", type: "symbol", source: "yerlesimler", layout: { "text-field": ["get", "ad"], "text-font": ["Noto Sans Bold"],
    "text-size": ["case", hastaneMi, 15, 13], "text-variable-anchor": ["left", "right", "top", "bottom"], "text-radial-offset": 0.95, "symbol-sort-key": ["case", hastaneMi, 0, 1] },
    paint: { "text-color": ["case", hastaneMi, "#ffcf33", "#edf3ee"], "text-halo-color": "#08100f", "text-halo-width": 2.2 } });

  const yerler = ["yer-nokta", "yer-ad"], tiklanabilir = [...yerler, "yol-dokun"];
  harita.on("click", (olay) => { // yerleşim yolun üstündeyse yerleşim seçilir
    const secilen = harita.queryRenderedFeatures(olay.point, { layers: yerler })[0] ?? harita.queryRenderedFeatures(olay.point, { layers: ["yol-dokun"] })[0];
    if (secilen) haberVer(secilen.source === "yollar" ? "yol-sec" : "yerlesim-sec", secilen.properties.id);
  });
  harita.on("mousemove", (olay) => { harita.getCanvas().style.cursor = harita.queryRenderedFeatures(olay.point, { layers: tiklanabilir }).length ? "pointer" : ""; });
}

// Yolları sunucudan gelen durumlarla yeniden çizer. Saat, durum veya filtre değişince çalışır.
let boyamaIstegi = 0;
async function yollariBoya() {
  if (!harita) return;
  const buIstek = ++boyamaIstegi;
  const yollar = await yollariGetir();
  if (buIstek !== boyamaIstegi) return; // daha yeni bir saat seçildi
  harita.getSource("yollar").setData(sekiller(yollar.flatMap(({ id, durum }) => yolCizimleri[id].parcalar.map(({ kay, cizgi }) => (
    { type: "Feature", properties: { id, durum, kay, soluk: filtredekiYollar !== null && !filtredekiYollar.has(id) }, geometry: { type: "LineString", coordinates: cizgi } })))));
}
dinle("saat-degisti", yollariBoya);
dinle("durum-degisti", yollariBoya);
dinle("yol-filtresi", (idler) => { filtredekiYollar = idler == null ? null : new Set(idler); yollariBoya(); });

// Düz ve 3D görünüm aynı haritadır: 3D'de harita eğilir, dağlar ve binalar yükselir.
const bakisDugmesi = el("button", { type: "button", class: "bakis-dugmesi", onclick: bakisiDegistir }, "3D görünüm");
function bakisiDegistir() {
  if (!harita) return;
  const egilecek = harita.getPitch() < 10;
  harita.setTerrain(egilecek ? { source: "araziKaynagi", exaggeration: 1 } : null);
  harita.easeTo({ pitch: egilecek ? 48 : 0, bearing: egilecek ? -20 : 0, duration: HAREKET_AZ ? 0 : 1200 });
  // 3D'de yol yamaca yapışır ve yandan bakınca ince görünür, o yüzden kalın çizilir.
  const kalinlik = egilecek ? 1.7 : 1;
  harita.setPaintProperty("yol-kenari", "line-width", 8 * kalinlik);
  for (const durum of Object.keys(yolDesenleri)) harita.setPaintProperty(`yol-${durum}`, "line-width", 4.5 * kalinlik);
  bakisDugmesi.textContent = egilecek ? "Düz görünüm" : "3D görünüm";
}

// Uydu görünümü: çizim zemin gizlenir, yerine gerçek uydu fotoğrafı gelir. Yollarımız ve yerleşimler üstte kalır.
const CIZIM_KATMANLARI = ["orman", "golge", "su", "sokak-kenari", "sokak"];
const uyduDugmesi = el("button", { type: "button", class: "bakis-dugmesi uydu-dugmesi", "aria-pressed": "false", onclick: uyduyuDegistir }, "Uydu görünümü");
function uyduyuDegistir() {
  if (!harita) return;
  const uyduAcilacak = uyduDugmesi.getAttribute("aria-pressed") === "false";
  harita.setLayoutProperty("uydu", "visibility", uyduAcilacak ? "visible" : "none");
  for (const katman of CIZIM_KATMANLARI) harita.setLayoutProperty(katman, "visibility", uyduAcilacak ? "none" : "visible");
  uyduDugmesi.setAttribute("aria-pressed", String(uyduAcilacak));
  uyduDugmesi.textContent = uyduAcilacak ? "Çizim harita" : "Uydu görünümü";
}

const lejant = el("div", { class: "lejant", "aria-label": "Yol durumları" }, ...Object.entries(DURUM_ADI).map(([durum, ad]) => {
  const ornek = el("span", { "aria-hidden": "true" });
  ornek.style.borderTop = `4px ${{ acik: "solid", riskli: "dashed", kapali: "dotted" }[durum]} ${DURUM_RENGI[durum]}`;
  return el("div", {}, ornek, ad);
}));
document.querySelector("#harita").parentElement.append(lejant, bakisDugmesi, uyduDugmesi);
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
    satir("Haritadaki çizgi", yolCizimleri[yol.id]?.gercek ? "gerçek yol" : "temsili"),
  ].flat();
}

// Saat seçiliyse puanın nereden geldiğini yazar. Form silinmesin diye sadece bu bölüm yenilenir.
const ETKEN_ADI = { yol_tipi: "Yol tipi", kar: "Kar", ruzgar: "Rüzgâr", rakim: "Rakım", buzlanma: "Buzlanma", gece: "Gece", camur: "Çamur" };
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
