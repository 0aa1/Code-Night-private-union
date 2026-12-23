// Saat seçici: hava dosyasındaki günün bir saati seçilince yollar o saatin havasına göre renklenir.
// Seçim ortak.js'deki seciliSaat'te durur, değişince herkese haber verilir.
const saatYazisi = (saat) => `${String(saat).padStart(2, "0")}:00`;

const saatCubugu = el("input", { type: "range", min: 0, max: 23, step: 1, value: 0, "aria-label": "Saat", oninput: () => saatSec(Number(saatCubugu.value)) });
const saatEtiketi = el("output", {}, "");
const oynatDugmesi = el("button", { type: "button", onclick: oynatDurdur }, "Geceyi oynat");
const kayitliDugmesi = el("button", { type: "button", onclick: () => saatSec(null) }, "Kayıtlı durum");
document.querySelector("#harita").parentElement.append(
  el("div", { class: "saat-secici", role: "group", "aria-label": "Saat seçici" }, saatEtiketi, saatCubugu, oynatDugmesi, kayitliDugmesi));

let oynatici = null;

function saatSec(saat) {
  seciliSaat = saat;
  if (saat === null) durdur();
  else saatCubugu.value = saat;
  saatiYaz();
  haberVer("saat-degisti", saat);
}

function saatiYaz() {
  saatEtiketi.textContent = seciliSaat === null ? "Elle girilen durum" : saatYazisi(seciliSaat);
  kayitliDugmesi.hidden = seciliSaat === null;
}

function durdur() {
  clearInterval(oynatici);
  oynatici = null;
  oynatDugmesi.textContent = "Geceyi oynat";
}

function oynatDurdur() {
  if (oynatici) return durdur();
  oynatDugmesi.textContent = "Durdur";
  saatSec(((seciliSaat ?? -1) + 1) % 24);
  oynatici = setInterval(() => saatSec((seciliSaat + 1) % 24), 1500);
}
saatiYaz();
