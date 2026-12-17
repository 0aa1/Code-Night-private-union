// Seçilen rotayı mavi, yedekleri gri çizer ve seçilenin üstünde ambulansı yürütür.
let rotaAraci = null;
let yurutme = 0; // her yeni rotada artar, eski animasyon kendiliğinden durur

dinle("rota-cizilsin", (rota) => {
  yurutme += 1;
  rotaAraci?.remove();
  rotaAraci = null;
  if (!harita) return;
  if (!rota) return harita.getSource("rota").setData(sekiller([]));
  const cizgi = rotaCizgisi(rota);
  const sekil = (coordinates, secili) => ({ type: "Feature", properties: { secili }, geometry: { type: "LineString", coordinates } });
  harita.getSource("rota").setData(sekiller([...rota.digerleri.map((yedek) => sekil(rotaCizgisi(yedek), false)), sekil(cizgi, true)])); // seçilen en üstte
  const simge = el("span", { class: "arac", title: ARAC_ADI[rota.arac] }, rota.arac === "4x4" ? "🚑" : "🚗");
  rotaAraci = new maplibregl.Marker({ element: simge }).setLngLat(cizgi[0]).addTo(harita);
  aracYurut(cizgi, yurutme);
});
dinle("harita-hazir", rotaBul); // harita rotadan sonra açılırsa rota bir kez daha çizilir

// Adımların çizgilerini uç uca ekler. Yol ters yönde gidiliyorsa çizgisi ters çevrilir.
function rotaCizgisi(rota) {
  return rota.yollar.flatMap((yolId, i) => {
    const cizgi = yolCizimleri[yolId].parcalar.flatMap((parca) => parca.cizgi);
    const [boylam, enlem] = yerlesimKonumlari.get(rota.duraklar[i]);
    const bastaMi = cizgi[0][0] === boylam && cizgi[0][1] === enlem;
    return bastaMi ? cizgi : cizgi.reverse();
  });
}

// Aracı çizgi üstünde sabit hızla yürütür, hastaneye varınca biraz bekleyip başa döner.
function aracYurut(cizgi, buYurutme) {
  const uzakliklar = [0]; // her noktaya kadar gidilen yol
  for (let i = 1; i < cizgi.length; i++) uzakliklar.push(uzakliklar[i - 1] + Math.hypot((cizgi[i][0] - cizgi[i - 1][0]) * 0.78, cizgi[i][1] - cizgi[i - 1][1]));
  const toplam = uzakliklar.at(-1), sure = 7000, basla = performance.now();
  if (HAREKET_AZ) return rotaAraci.setLngLat(cizgi.at(-1));
  function kare(simdi) {
    if (buYurutme !== yurutme) return;
    const gidilen = Math.min(((simdi - basla) % (sure + 1500)) / sure, 1) * toplam;
    const i = Math.max(1, uzakliklar.findIndex((uzaklik) => uzaklik >= gidilen));
    const oran = (gidilen - uzakliklar[i - 1]) / (uzakliklar[i] - uzakliklar[i - 1] || 1);
    const [a, b] = [cizgi[i - 1], cizgi[i]];
    rotaAraci.setLngLat([a[0] + (b[0] - a[0]) * oran, a[1] + (b[1] - a[1]) * oran]);
    requestAnimationFrame(kare);
  }
  requestAnimationFrame(kare);
}
