// Küreme sekmesi: o saatte hangi yol önce açılmalı, hangisi açık tutulmalı? Sıralamayı uygulama/hesap.py yapar.
const kuremeSonucu = el("div", { class: "rota-sonucu", role: "status" });
const kuremePaneli = el("div", { role: "tabpanel", "aria-label": "Küreme" }, kuremeSonucu);
let kuremeAcik = false; // sekme kapalıyken boşuna hesap istenmez
let kuremeIstegi = 0;

async function kuremeyiGetir() {
  if (!kuremeAcik) return;
  const buIstek = ++kuremeIstegi;
  if (seciliSaat === null) {
    return kuremeSonucu.replaceChildren(el("p", { class: "bos" }, "Haritadaki çubuktan bir saat seç. Küreme sırası saate göre değişiyor."));
  }
  try {
    const veri = await api(`/ulasim/kureme-onceligi?saat=${seciliSaat}`);
    if (buIstek === kuremeIstegi) kuremeyiGoster(veri);
  } catch (hata) {
    if (buIstek === kuremeIstegi) kuremeSonucu.replaceChildren(el("p", { class: "mesaj hata" }, hata.message));
  }
}

function kuremeyiGoster(veri) {
  kuremeSonucu.replaceChildren(
    el("p", { class: "ajan-cevabi" }, veri.kesilen_koyler.length ? `${sayi(veri.kesilen_nufus)} kişi hastaneye ulaşamıyor` : "Her köy hastaneye ulaşabiliyor"),
    el("p", {}, veri.kesilen_koyler.join(", ")),
    ...kuremeListesi("Önce bu yolu aç", veri.once_acilacak, "kişi kavuşur", "Tek bir yolu açmak yeni bir köyü hastaneye kavuşturmuyor."),
    ...kuremeListesi("Bu yolu açık tut", veri.acik_tutulacak, "kişi kesilir", "Tek bir yolun kapanması yeni bir köyü kesmiyor."));
}

function kuremeListesi(baslik, yollar, etki, bosMesaji) {
  return [el("h3", {}, baslik), yollar.length === 0 ? el("p", {}, bosMesaji)
    : el("ol", { class: "satirlar" }, ...yollar.map((yol) => satir("yol-sec", yol.yol,
      el("b", {}, `${yol.baslangic_ad} - ${yol.bitis_ad}`), durumEtiketi(yol.durum),
      el("small", {}, `${yol.yol}: ${yol.koyler.join(", ")}`), el("small", { class: "sag" }, `${sayi(yol.nufus)} ${etki}`))))];
}
dinle("saat-degisti", kuremeyiGetir);
dinle("durum-degisti", kuremeyiGetir);
dinle("sekme-degisti", (ad) => { kuremeAcik = ad === "Küreme"; kuremeyiGetir(); });
