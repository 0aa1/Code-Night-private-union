// 3D dağ haritası. Zemin gerçek (OpenStreetMap + uydu yükseklik verisi), yollar ve köyler bizim verimiz.
// "3D" düğmesine basılınca açılır. Altındaki 2D harita aynen durur, 3D açılmazsa ona dönülür.

const DAG_ABARTMA = 2; // dağlar uzaktan düz göründüğü için yükseklik 2 kat çizilir, ekranda da yazar
const HAREKET_AZ = matchMedia("(prefers-reduced-motion: reduce)").matches;

const ikiBoyutlu = document.querySelector("#harita");
const ucBoyutlu = el("div", { id: "harita3b", "aria-label": "Bitlis 3D yol haritası", hidden: true });
const gorunumDugmesi = el("button", { type: "button", class: "gorunum-dugmesi", onclick: gorunumuDegistir }, "3D dağ görünümü");
const haritaAlani = el("div", { class: "harita-alani" });
ikiBoyutlu.replaceWith(haritaAlani);
haritaAlani.append(ikiBoyutlu, ucBoyutlu, gorunumDugmesi);

let harita3b = null;          // ilk basışta kurulur, sonra hep aynısı kullanılır
let filtredekiler3b = null;   // listede kalan yolların id'leri

async function gorunumuDegistir() {
  if (!ucBoyutlu.hidden) return gorunumuAyarla(false);
  gorunumDugmesi.disabled = true;
  gorunumDugmesi.textContent = "Dağlar yükleniyor…";
  try {
    gorunumuAyarla(true); // harita boyutunu bilsin diye önce alan açılır
    harita3b ??= await haritayiKur();
    harita3b.resize();
    await yollariGuncelle3b();
    rotayiCiz3b(sonRota);
  } catch (hata) {
    harita3b = null;
    gorunumuAyarla(false);
    gorunumDugmesi.textContent = `3D açılamadı: ${hata.message}`;
  } finally {
    gorunumDugmesi.disabled = false;
  }
}

function gorunumuAyarla(ucBoyut) {
  ucBoyutlu.hidden = !ucBoyut;
  gorunumDugmesi.textContent = ucBoyut ? "2D haritaya dön" : "3D dağ görünümü";
}

// Kütüphane büyük olduğu için sayfa açılırken değil, ilk 3D isteğinde yüklenir.
async function kutuphaneyiYukle() {
  if (window.maplibregl) return;
  document.head.append(el("link", { rel: "stylesheet", href: "maplibre/maplibre-gl.css" }));
  await new Promise((tamam, olmadi) => {
    const betik = el("script", { src: "maplibre/maplibre-gl.js", onload: tamam, onerror: () => olmadi(new Error("3D kütüphanesi yüklenemedi")) });
    document.head.append(betik);
  });
}

const yukseklikKaynagi = () => ({
  type: "raster-dem", encoding: "terrarium", tileSize: 256, maxzoom: 13,
  tiles: ["https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"],
  attribution: "Yükseklik: Mapzen / AWS",
});

// Katmanlar alttan üste doğru çizilir.
const dagStili = () => ({
  version: 8,
  sources: {
    zemin: { type: "raster", tileSize: 256, maxzoom: 19, tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' },
    arazi: yukseklikKaynagi(),
    golge: yukseklikKaynagi(), // MapLibre arazi ve gölge için ayrı kaynak öneriyor
  },
  layers: [
    { id: "zemin", type: "raster", source: "zemin", paint: { "raster-saturation": 0.35, "raster-contrast": 0.1 } },
    // Rakım yükseldikçe beyazlar. Gerçek kar ölçümü değildir, sadece yüksekliği gösterir.
    { id: "rakim", type: "color-relief", source: "golge", paint: { "color-relief-opacity": 0.38, "color-relief-color": [
      "interpolate", ["linear"], ["elevation"], 900, "#6f8f86", 1500, "#a9bcb6", 1900, "#e3ebee", 2300, "#ffffff"] } },
    { id: "golge", type: "hillshade", source: "golge", paint: {
      "hillshade-exaggeration": 0.6, "hillshade-shadow-color": "#2b4660", "hillshade-highlight-color": "#ffffff", "hillshade-accent-color": "#5d7a8f" } },
  ],
  terrain: { source: "arazi", exaggeration: DAG_ABARTMA },
  sky: { "sky-color": "#8fb4d6", "horizon-color": "#e9f1f6", "fog-color": "#e9f1f6", "sky-horizon-blend": 0.6, "horizon-fog-blend": 0.6, "fog-ground-blend": 0.8 },
});

async function haritayiKur() {
  const [yerlesimler] = await Promise.all([api("/yerlesimler"), kutuphaneyiYukle()]);
  const sinirlar = new maplibregl.LngLatBounds();
  for (const yer of yerlesimler) sinirlar.extend([yer.lon, yer.lat]);

  const harita = new maplibregl.Map({
    container: ucBoyutlu, style: dagStili(), bounds: sinirlar, fitBoundsOptions: { padding: 70 },
    maxPitch: 75, maxZoom: 15, minZoom: 7,
  });
  harita.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
  await new Promise((tamam, olmadi) => {
    harita.once("style.load", tamam);
    setTimeout(() => olmadi(new Error("harita zamanında yüklenemedi")), 15000);
  });

  const konumlar = new Map(yerlesimler.map((yer) => [yer.id, [yer.lon, yer.lat]]));
  harita.konumlar = konumlar;
  yolKatmanlariniEkle(harita);
  for (const yer of yerlesimler) yerlesimEkle3b(harita, yer);
  ucBoyutlu.append(el("p", { class: "harita-notu" }, `Dağların yüksekliği ${DAG_ABARTMA} kat abartılıdır. Döndürmek için sağ tuşla sürükle.`));

  // Düz bakıştan eğik bakışa yumuşak geçiş. Hareket istemeyen kullanıcıda anında olur.
  harita.easeTo({ pitch: 62, bearing: -25, zoom: harita.getZoom() + 0.35, duration: HAREKET_AZ ? 0 : 1800 });
  return harita;
}

function yolKatmanlariniEkle(harita) {
  harita.addSource("yollar", { type: "geojson", data: { type: "FeatureCollection", features: [] }, promoteId: "id" });
  const gorunurluk = ["case", ["boolean", ["feature-state", "soluk"], false], 0.15, 1];
  const yuvarlak = { "line-cap": "round", "line-join": "round" };
  harita.addSource("rota", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
  harita.addLayer({ id: "rota", type: "line", source: "rota", layout: yuvarlak, paint: { "line-color": "#0b4ea2", "line-width": 17 } });
  harita.addLayer({ id: "yol-kenar", type: "line", source: "yollar", layout: yuvarlak, paint: { "line-color": "#fff", "line-width": 9, "line-opacity": gorunurluk } });
  // Kesikli çizgi veriden gelemediği için her durumun kendi katmanı var. Renkler 2D haritayla aynı.
  const desenler = { acik: null, riskli: [2, 1.5], kapali: [0.1, 1.8] };
  for (const [durum, desen] of Object.entries(desenler)) {
    harita.addLayer({ id: `yol-${durum}`, type: "line", source: "yollar", filter: ["==", ["get", "durum"], durum], layout: yuvarlak,
      paint: { "line-color": DURUM_RENGI[durum], "line-width": 5, "line-opacity": gorunurluk, ...(desen && { "line-dasharray": desen }) } });
  }
  // Parmakla da tıklanabilsin diye geniş ve görünmez bir çizgi.
  harita.addLayer({ id: "yol-dokun", type: "line", source: "yollar", paint: { "line-width": 24, "line-opacity": 0 } });
  harita.on("click", "yol-dokun", (olay) => haberVer("yol-sec", olay.features[0].properties.id));
  harita.on("mouseenter", "yol-dokun", () => { harita.getCanvas().style.cursor = "pointer"; });
  harita.on("mouseleave", "yol-dokun", () => { harita.getCanvas().style.cursor = ""; });
  if (!HAREKET_AZ) riskliYollariCanlandir(harita);
}

// Riskli yollar yavaşça kalınlaşıp incelir, göz önce oraya gider. Açık ve kapalı yollar sabit kalır.
function riskliYollariCanlandir(harita) {
  harita.setPaintProperty("yol-riskli", "line-width-transition", { duration: 900 });
  let kalin = false;
  setInterval(() => {
    if (ucBoyutlu.hidden || document.hidden) return;
    kalin = !kalin;
    harita.setPaintProperty("yol-riskli", "line-width", kalin ? 9 : 5);
  }, 900);
}

function yerlesimEkle3b(harita, yer) {
  const isaret = el("button", { type: "button", class: `isaret3b ${yer.hastane ? "hastane" : "koy3b"}`, title: `${yer.ad}, ${sayi(yer.rakim_m, " m")}`,
    onclick: (olay) => { olay.stopPropagation(); haberVer("yerlesim-sec", yer.id); } },
    yer.hastane ? el("i", { "aria-hidden": "true" }, "H") : null, yer.ad);
  new maplibregl.Marker({ element: isaret, anchor: "bottom", offset: [0, -6] }).setLngLat([yer.lon, yer.lat]).addTo(harita);
}

let guncelleme3b = 0;
async function yollariGuncelle3b() {
  if (!harita3b) return;
  const buIstek = ++guncelleme3b;
  const yollar = await yollariGetir();
  if (buIstek !== guncelleme3b) return; // daha yeni bir saat seçildi
  harita3b.getSource("yollar").setData({ type: "FeatureCollection", features: yollar.map((yol) => ({
    type: "Feature", properties: { id: yol.id, durum: yol.durum },
    geometry: { type: "LineString", coordinates: [harita3b.konumlar.get(yol.baslangic), harita3b.konumlar.get(yol.bitis)] },
  })) });
  for (const yol of yollar) {
    harita3b.setFeatureState({ source: "yollar", id: yol.id }, { soluk: filtredekiler3b != null && !filtredekiler3b.has(yol.id) });
  }
}

dinle("yol-filtresi", (idler) => { filtredekiler3b = new Set(idler); yollariGuncelle3b(); });
dinle("durum-degisti", yollariGuncelle3b);
dinle("saat-degisti", yollariGuncelle3b);
// Detay paneli açılınca harita alanı daralır, 3D tuvali de ona uysun.
new ResizeObserver(() => { if (!ucBoyutlu.hidden) harita3b?.resize(); }).observe(haritaAlani);
