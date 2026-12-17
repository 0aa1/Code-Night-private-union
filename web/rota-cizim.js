// Bulunan rotayı iki haritaya da çizer ve üstünde ambulansı yürütür.
let sonRota = null;
let rotaCizgisi2b = null;
let arac2b = null;
let arac3b = null;
let yurutme = 0; // her yeni rotada artar, eski animasyon kendiliğinden durur

const aracSimgesi = (rota) => el("span", { class: "arac", title: ARAC_ADI[rota.arac] }, rota.arac === "4x4" ? "🚑" : "🚗");

dinle("rota-cizilsin", (rota) => {
  sonRota = rota;
  yurutme += 1;
  rotaCizgisi2b?.remove();
  arac2b?.remove();
  rotaCizgisi2b = arac2b = null;
  rotayiCiz3b(rota);
  if (!rota || !harita2b) return;
  const noktalar = rota.duraklar.map((id) => yerlesimNoktalari.get(id));
  rotaCizgisi2b = L.polyline(noktalar, { color: "#0b4ea2", weight: 14, opacity: 0.45, interactive: false }).addTo(harita2b).bringToBack();
  arac2b = L.marker(noktalar[0], { icon: L.divIcon({ className: "", html: aracSimgesi(rota), iconSize: [0, 0] }), interactive: false, zIndexOffset: 900 }).addTo(harita2b);
  aracYurut(noktalar, yurutme);
});

function rotayiCiz3b(rota) {
  if (!harita3b) return;
  arac3b?.remove();
  arac3b = null;
  const koordinatlar = rota ? rota.duraklar.map((id) => harita3b.konumlar.get(id)) : [];
  harita3b.getSource("rota").setData({ type: "FeatureCollection", features: rota ? [{ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: koordinatlar } }] : [] });
  if (rota) arac3b = new maplibregl.Marker({ element: aracSimgesi(rota) }).setLngLat(koordinatlar[0]).addTo(harita3b);
}

// Aracı duraklar arasında yürütür, hastaneye varınca biraz bekleyip başa döner.
function aracYurut(noktalar, buYurutme) {
  const parcaSuresi = 1600;
  const sure = parcaSuresi * (noktalar.length - 1);
  const basla = performance.now();
  const konumla = ([lat, lon]) => { arac2b?.setLatLng([lat, lon]); arac3b?.setLngLat([lon, lat]); };
  if (HAREKET_AZ || sure === 0) return konumla(noktalar.at(-1));
  function kare(simdi) {
    if (buYurutme !== yurutme) return;
    const gecen = Math.min((simdi - basla) % (sure + 1500), sure - 1);
    const parca = Math.floor(gecen / parcaSuresi);
    const oran = (gecen % parcaSuresi) / parcaSuresi;
    const [a, b] = [noktalar[parca], noktalar[parca + 1]];
    konumla([a[0] + (b[0] - a[0]) * oran, a[1] + (b[1] - a[1]) * oran]);
    requestAnimationFrame(kare);
  }
  requestAnimationFrame(kare);
}
