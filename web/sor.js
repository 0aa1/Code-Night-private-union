// Sor sekmesi: soruyu ajan servisine gönderir, cevabı ve gerekçeyi yazar. Burada hiçbir şey hesaplanmaz.
const AJAN_ADRESI = `http://${location.hostname}:8001/soru`;
const soruKutusu = el("textarea", { name: "soru", rows: 3, required: true, placeholder: "Saat 10:00'da Taşlıyamaç'tan ambulans çıkarsa hangi hastaneye gider?" });
const sorDugmesi = el("button", { type: "submit" }, "Sor");
const ajanCevabi = el("div", { class: "rota-sonucu", role: "status" });
const sorFormu = el("form", { class: "filtre sor-formu", onsubmit: (olay) => { olay.preventDefault(); sor(); } },
  el("label", {}, "Sorunuz", soruKutusu), sorDugmesi);
const sorPaneli = el("div", { role: "tabpanel", "aria-label": "Sor" }, sorFormu, ajanCevabi);

async function ajanaSor(soru) {
  let cevap;
  try { cevap = await fetch(AJAN_ADRESI, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ soru }) }); }
  catch { throw new Error("Ajana ulaşılamadı. Ajan servisinin (8001) çalıştığından emin olun."); }
  const veri = await cevap.json();
  if (!cevap.ok) throw new Error(veri.hata);
  return veri;
}

async function sor() {
  sorDugmesi.disabled = true;
  ajanCevabi.replaceChildren(el("p", { class: "bos" }, "Soruluyor…"));
  try {
    ajanCevabiniGoster(await ajanaSor(soruKutusu.value));
  } catch (hata) {
    ajanCevabi.replaceChildren(el("p", { class: "mesaj hata" }, hata.message));
  } finally {
    sorDugmesi.disabled = false;
  }
}

function ajanCevabiniGoster(veri) {
  ajanCevabi.replaceChildren(
    el("p", {}, `Anlaşılan: ${veri.anlasilan}`),
    el("p", { class: "ajan-cevabi" }, veri.cevap),
    veri.rota.length ? el("p", {}, `Rota: ${veri.rota.join(" → ")}`) : "",
    el("p", {}, `Hava verisi: ${veri.hava_verisi}`),
    el("h3", {}, "Gerekçe"),
    el("ul", { class: "satirlar" }, ...veri.gerekce.map(gerekceSatiri)));
}

// Gerekçede yol adı geçiyorsa satıra tıklanınca o yolun detayı açılır.
function gerekceSatiri(metin) {
  const yolId = metin.match(/Y\d+/)?.[0];
  return yolId && !metin.startsWith("Yede") ? satir("yol-sec", yolId, el("span", {}, metin)) : el("li", {}, metin);
}
