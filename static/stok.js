const $ = s => document.querySelector(s);
const SEBEP = {benzer: "Benzer içerik", kalite: "Kalite", yz_isareti: "YZ kutusu işaretsiz", telif: "Fikri mülkiyet"};
let liste = [], gosterilen = 24, sonAday = -1, onayli = 0;
function el(tag, sinif, metin) { const e = document.createElement(tag); if (sinif) e.className = sinif; if (metin != null) e.textContent = metin; return e; }
function uyar(m) { $("#uyari").textContent = m || ""; $("#uyari").hidden = !m; }
async function api(yol, govde) {
  const c = await fetch(yol, govde === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(govde)});
  const v = await c.json().catch(() => ({}));
  if (!c.ok) throw Error(typeof v.detail === "string" ? v.detail : "Sunucu hatası");
  return v;
}
function dugme(metin, sinif, is) {
  const b = el("button", sinif, metin); b.type = "button";
  b.onclick = async () => { uyar(); b.disabled = true; try { await is(b); } catch (h) { uyar(h.message); } b.disabled = false; };
  return b;
}
function ozetCiz(o) {
  const a = o.adobe, r = Object.entries(o.ret).sort((x, y) => y[1] - x[1]), en = Math.max(1, ...r.map(x => x[1]));
  $("#veriTarihi").textContent = a.tarih ? `Adobe'dan okunma: ${new Date(a.tarih).toLocaleDateString("tr")}` : "Adobe verisi henüz okunmadı";
  $("#oran").textContent = o.kabul_orani == null ? "Veri yok" : `%${o.kabul_orani}`;
  $("#oranNot").textContent = a.kabul == null ? "" : `${a.kabul} kabul, ${r.reduce((t, x) => t + x[1], 0)} ret, ${a.indirme} indirme. Yüklenip gönderilmemiş ${a.yuklenen_bekleyen} dosya var.`;
  $("#retler").replaceChildren(...r.map(([k, n]) => { const d = el("div", "cubuk"), i = el("i"); i.style.width = 100 * n / en + "%"; d.append(el("span", null, SEBEP[k] || k), i, el("b", null, n)); return d; }));
  $("#takvim").replaceChildren(...o.takvim.map(t => { const l = el("li", null, t.ad + " "); l.append(el("span", null, `${new Date(t.tarih).toLocaleDateString("tr", {day: "numeric", month: "long"})}, ${t.hafta} hafta sonra`)); return l; }));
  const s = a.cok_satan; $("#satanHafta").textContent = s ? s.hafta : "";
  $("#satan").replaceChildren(...(s ? s.kaliplar : []).map(k => { const l = el("li"); l.append(el("strong", null, k.ad + ". "), el("span", null, k.aciklama)); return l; }));
}
function fikirCiz(o) {
  $("#fikirUret").disabled = o.mesgul;
  $("#fikirler").replaceChildren(...(o.fikirler.length ? o.fikirler.map(f => {
    const k = el("article", "fikir"), d = el("details"), g = el("div", "dugmeler");
    d.append(el("summary", null, `Prompt, ${f.oran}`), el("p", null, f.prompt));
    const karar = onay => async () => { await api(`/api/stok/fikir/${f.id}`, {onay}); k.remove(); if (!$("#fikirler").children.length) yenile(); };
    g.append(dugme("Vazgeç", "", karar(false)), dugme("Üretime gönder", "ana", karar(true)));
    k.append(el("h3", null, f.konu), el("p", null, f.neden), d, g); return k;
  }) : [el("p", "not", o.mesgul ? "Ajanlar çalışıyor. İlerlemeyi Ofis ekranında izleyebilirsin." : "Bekleyen fikir yok.")]));
}
function otomatikCiz(o) {
  $("#otomatik").checked = o.otomatik.acik; $("#otomatikNot").hidden = !o.otomatik.acik;
  $("#sonFikir").textContent = o.otomatik.son_fikir ? `Sıradaki: ${new Date((o.otomatik.son_fikir + 86400) * 1000).toLocaleDateString("tr", {day: "numeric", month: "long", hour: "2-digit", minute: "2-digit"})}` : "";
}
$("#otomatik").onchange = async e => {
  uyar(); try { await fetch("/api/stok/otomatik", {method: "PUT", headers: {"Content-Type": "application/json"}, body: JSON.stringify({acik: e.target.checked})}); } catch (h) { uyar(h.message); } yenile();
};
function paketCiz(o) {
  $("#paketBolumu").hidden = !o.paketler.length;
  $("#paketler").replaceChildren(...o.paketler.map(p => {
    const l = el("li"), s = p.sayi;
    l.append(el("strong", null, p.ad + " "), el("span", null, `${(s.insansiz || 0) + (s.insan_var || 0)} görsel${s.insan_var ? `, ${s.insan_var} tanesinde insan var` : ""} `),
      dugme("Adobe'a yükledim", "", async () => { await api("/api/stok/yuklendi", {ad: p.ad}); await yenile(); }));
    return l;
  }));
}
function dugmeDurumu() { $("#paketle").disabled = !onayli; $("#paketle").textContent = onayli ? `Onaylı ${onayli} görseli paketle` : "Onaylıları paketle"; }
function kart(g) {
  const k = el("article", "gorsel " + g.karar), r = el("img"), d = el("div", "dugmeler");
  r.src = `/api/stok/kucuk/${encodeURIComponent(g.ad)}`; r.loading = "lazy"; r.alt = g.baslik;
  const yap = deger => async () => {
    const yeni = g.karar === deger ? "" : deger; await api("/api/stok/karar", {ad: g.ad, karar: yeni});
    onayli += (yeni === "onay") - (g.karar === "onay"); g.karar = yeni; k.className = "gorsel " + yeni; bas(); dugmeDurumu();
  };
  const o = dugme("Onayla", "", yap("onay")), e = dugme("Ele", "", yap("ret"));
  const bas = () => { o.setAttribute("aria-pressed", g.karar === "onay"); e.setAttribute("aria-pressed", g.karar === "ret"); }; bas();
  d.append(o, e); k.append(r, el("p", null, g.baslik));
  if (g.supheli) k.append(el("small", "dikkat", "Kontrol et: " + g.supheli));
  if (g.insan) k.append(el("small", null, "İnsan var: ayrı pakete girer"));
  k.append(d); return k;
}
function galeriCiz() { $("#galeri").replaceChildren(...liste.slice(0, gosterilen).map(kart)); $("#dahaFazla").hidden = liste.length <= gosterilen; }
function denetimCiz(o) {
  const i = o.ilerleme, d = o.denetim, p = $("#ilerleme");
  p.hidden = !i.calisiyor; if (i.toplam) { p.max = i.toplam; p.value = i.n; } else p.removeAttribute("value");
  $("#denetle").textContent = i.calisiyor ? "Denetimi durdur" : "Klasörü denetle"; $("#denetle").dataset.dur = i.calisiyor ? "1" : "";
  const say = d.aday ? `${d.aday} aday. Dışarıda kalanlar: ${d.benzer || 0} tekrar, ${d.yuklendi || 0} daha önce yüklenmiş, ${d.teknik || 0} teknik sorunlu.` : "Klasör henüz denetlenmedi.";
  $("#denetimNot").textContent = (i.calisiyor ? `${i.asama}: ${i.n} / ${i.toplam}. ` : i.hata ? `Denetim durdu: ${i.hata}. ` : "") + say;
}
async function yenile() {
  try {
    const o = await api("/api/stok"); ozetCiz(o); denetimCiz(o); paketCiz(o); otomatikCiz(o); onayli = o.onayli; dugmeDurumu();
    if (!$("#fikirler details[open]")) fikirCiz(o);
    const l = await api("/api/stok/adaylar");
    if (l.length !== sonAday) { const ilk = liste.length; liste = l; sonAday = l.length; if (ilk < gosterilen || l.length < ilk) galeriCiz(); else $("#dahaFazla").hidden = false; }
    return o.ilerleme.calisiyor || o.mesgul;
  } catch (h) { uyar(h.message); return false; }
}
async function dongu() { const c = await yenile(); setTimeout(dongu, c ? 6000 : 20000); }
$("#denetle").onclick = async e => { uyar(); try { await api(e.target.dataset.dur ? "/api/stok/denetimi-durdur" : "/api/stok/denetle", {}); setTimeout(yenile, 600); } catch (h) { uyar(h.message); } };
$("#paketle").onclick = async () => { uyar(); try { const s = await api("/api/stok/paketle", {}); await yenile(); uyar(`Paket hazır: ${s.klasor}`); } catch (h) { uyar(h.message); } };
$("#fikirUret").onclick = async () => { uyar(); try { const {id} = await api("/api/stok/fikir-uret", {}); location.href = "/?is=" + id; } catch (h) { uyar(h.message); } };
$("#dahaFazla").onclick = () => { gosterilen += 24; galeriCiz(); };
dongu();
