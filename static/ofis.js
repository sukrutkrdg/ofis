const $ = s => document.querySelector(s);
let ofis, sahne, modeller = {yerel: [], bulut: [], hata: ""}, aktif = null, kaynak = null, duzenlenen = null, sonRapor = "";

function el(tag, sinif, metin) {
  const e = document.createElement(tag);
  if (sinif) e.className = sinif;
  if (metin != null) e.textContent = metin;
  return e;
}
async function api(yol, secenek = {}) {
  const c = await fetch(yol, {headers: {"Content-Type": "application/json"}, ...secenek});
  const v = await c.json().catch(() => ({}));
  if (!c.ok) throw Error(Array.isArray(v.detail) ? v.detail.map(d => d.msg.replace("Value error, ", "")).join(", ") : v.detail || "Sunucu hatası");
  return v;
}
function uyar(metin) { $("#uyari").textContent = metin || ""; $("#uyari").hidden = !metin; }

/* ---------- Karakterler: kimlikten uretilir, ayni ajan hep ayni gorunur ---------- */
const TEN = ["#f3cfb3", "#e5b48f", "#c98f66", "#a06a45", "#774a30"];
const SAC = ["#2a211f", "#54382a", "#8d5a34", "#c99a52", "#a9adb8", "#7a2f27"];
const GIYSI = ["#3d6bd6", "#d65a4a", "#2f9470", "#8c5bc4", "#d98a24", "#2b8fa8", "#c44d86", "#5b6b88"];
const SAC_ARKA = ["", '<path d="M52 44c0-34 56-34 56 0v24H52z"/>', '<circle cx="80" cy="14" r="10"/>', "", ""];
const SAC_ON = [
  '<path d="M57 42c-3-30 49-30 46 0-4-10-12-14-23-14s-19 4-23 14z"/>',
  '<path d="M57 46c-4-34 50-34 46 0-3-12-10-17-19-18-8 6-20 6-27 18z"/>',
  '<path d="M57 42c-2-30 48-30 46 0-6-9-14-12-23-12s-17 3-23 12z"/>',
  '<path d="M56 44c-6-14 4-20 8-22 6-9 26-10 32 0 6 2 14 10 8 22-2-8-6-12-10-13-8 3-22 3-29 0-4 2-7 6-9 13z"/>',
  '<path d="M57 41c0-28 46-28 46 0-12-6-34-6-46 0z"/>',
];
function ozellik(id) {
  const sira = sahne.ajanlar.findIndex(a => a.id === id) + 1;
  let h = 7;
  for (const c of id) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return {ten: TEN[h % 5], sac: SAC[(h >>> 3) % 6], stil: (h >>> 6) % 5, gozluk: (h >>> 9) % 3 === 0, giysi: GIYSI[sira % 8]};
}
function kafa(o) {
  return `<g fill="${o.sac}">${SAC_ARKA[o.stil]}</g>
  <circle cx="58" cy="47" r="4" fill="${o.ten}"/><circle cx="102" cy="47" r="4" fill="${o.ten}"/>
  <rect x="58" y="22" width="44" height="48" rx="21" fill="${o.ten}"/><g fill="${o.sac}">${SAC_ON[o.stil]}</g>
  <circle cx="71" cy="47" r="2.4" fill="#26212a"/><circle cx="89" cy="47" r="2.4" fill="#26212a"/>
  ${o.gozluk ? '<g fill="none" stroke="#26212a" stroke-width="1.8"><circle cx="71" cy="47" r="7"/><circle cx="89" cy="47" r="7"/><path d="M78 46h4"/></g>' : ""}
  <path d="M74 58q6 5 12 0" fill="none" stroke="#26212a" stroke-width="1.9" stroke-linecap="round"/>`;
}
/* Sablonlara yalnizca sabit renkler girer; kullanici metni her zaman textContent ile yazilir. */
function masaCizimi(id) {
  const o = ozellik(id), t = el("template");
  t.innerHTML = `<svg viewBox="0 0 160 146" aria-hidden="true">
  <g class="kafa">${kafa(o)}</g>
  <path d="M42 112V96c0-14 12-22 26-23 4 5 20 5 24 0 14 1 26 9 26 23v16z" fill="${o.giysi}"/>
  <path class="huzme" d="M137 73l-34 33h56z"/>
  <path d="M143 106V80l-9-9" fill="none" stroke="var(--metal)" stroke-width="3" stroke-linecap="round"/><path class="lamba" d="M126 74l12-11 8 9-13 8z"/>
  <rect x="135" y="103" width="17" height="4" rx="2" fill="var(--metal)"/>
  <g fill="${o.ten}"><circle class="el" cx="50" cy="103" r="6"/><circle class="el" cx="110" cy="103" r="6"/></g>
  <rect x="55" y="77" width="50" height="30" rx="4" fill="var(--laptop)"/>
  <text x="80" y="98" text-anchor="middle" font-size="17"></text>
  <path d="M14 93h12v11a3 3 0 0 1-3 3h-6a3 3 0 0 1-3-3z" fill="${o.giysi}"/>
  <rect x="2" y="106" width="156" height="9" rx="3" fill="var(--masa)"/><rect x="9" y="115" width="142" height="22" fill="var(--masa-on)"/>
  </svg>`;
  return t.content.firstElementChild;
}
function masa(k, id) {
  const b = el("button", "masa"), s = masaCizimi(id);
  b.type = "button"; b.dataset.id = id; b.title = "Rolü düzenle";
  s.querySelector("text").textContent = k.simge;
  b.append(el("span", "balon"), el("span", "rozet", "✓"), s, el("span", "ad", k.ad), el("span", "rol", k.rol));
  if (sahne === ofis.ekip) b.onclick = () => pencereAc(id); else b.title = k.hedef;
  return b;
}
function ciz() {
  $("#mudurYeri").replaceChildren(masa(sahne.mudur, "mudur"));
  $("#masalar").replaceChildren(...sahne.ajanlar.map(a => masa(a, a.id)));
}
function masaDurum(id, sinif, baslik, metin) {
  const m = document.querySelector(`.masa[data-id="${CSS.escape(id || "")}"]`);
  if (!m) return;
  if (sinif != null) m.className = "masa " + sinif;
  if (baslik) {
    const kisa = (metin || "").replace(/\s+/g, " ").slice(0, 70);
    m.querySelector(".balon").replaceChildren(el("b", null, baslik), kisa ? " " + kisa + (metin.length > 70 ? "…" : "") : "");
  }
}
function planCiz(adimlar) {
  $("#plan").replaceChildren(...(adimlar ? adimlar.map(p => el("li", "", `${adi(p.ajan)}: ${p.ozet || p.gorev}`)) : [el("li", "bos", "Müdür işi böldüğünde plan bu tahtaya yazılır.")]));
}
function planDurum(no, sinif) {
  const li = $("#plan").children[no - 1];
  if (li) { li.className = sinif; if (sinif === "calisiyor") li.parentElement.parentElement.scrollTop = li.offsetTop - 40; }
}

/* ---------- Markdown: DOM dugumleriyle, HTML calistirmadan ---------- */
function satirIci(hedef, metin) {
  const parca = metin.split(/<br\s*\/?>/i);
  if (parca.length > 1) { parca.forEach((x, n) => { if (n) hedef.append(el("br")); satirIci(hedef, x); }); return hedef; }
  const r = /\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|(https?:\/\/[^\s<>)]+)|\*([^*\s][^*]*)\*/g;
  let i = 0, m;
  while ((m = r.exec(metin))) {
    hedef.append(metin.slice(i, m.index)); i = r.lastIndex;
    if (m[1]) hedef.append(el("strong", null, m[1]));
    else if (m[2]) hedef.append(el("code", null, m[2]));
    else if (m[6]) hedef.append(el("em", null, m[6]));
    else { const a = el("a", null, m[3] || m[5]); a.href = m[4] || m[5]; a.target = "_blank"; a.rel = "noopener noreferrer"; hedef.append(a); }
  }
  hedef.append(metin.slice(i));
  return hedef;
}
function markdown(metin) {
  const p = document.createDocumentFragment(), s = metin.replace(/\r/g, "").split("\n");
  const ozel = /^(#{1,6} |```|\s*[-*+] |\s*\d+[.)] |>|\||\s*(-{3,}|\*{3,})\s*$)/;
  for (let i = 0; i < s.length;) {
    let m;
    if (!s[i].trim() || /^\s*(-{3,}|\*{3,})\s*$/.test(s[i])) i++;
    else if (s[i].startsWith("```")) {
      const k = [], belge = /^```(markdown|md)\s*$/i.test(s[i]); i++;
      while (i < s.length && !s[i].startsWith("```")) k.push(s[i++]);
      i++;
      if (belge) { p.append(markdown(k.join("\n"))); continue; } // modeller metni kod blogu icinde verebiliyor
      const pre = el("pre"); pre.append(el("code", null, k.join("\n"))); p.append(pre);
    } else if ((m = s[i].match(/^(#{1,6}) +(.*)/))) { p.append(satirIci(el("h" + Math.min(5, m[1].length + 2)), m[2])); i++; }
    else if (s[i].startsWith("|") && /^\|[\s:|-]+$/.test(s[i + 1] || "")) {
      const t = el("table"), kutu = el("div", "tablo");
      for (let n = 0; i < s.length && s[i].startsWith("|"); i++, n++) {
        if (n === 1) continue;
        const tr = el("tr");
        for (const h of s[i].replace(/^\||\|\s*$/g, "").split("|")) tr.append(satirIci(el(n ? "td" : "th"), h.trim()));
        t.append(tr);
      }
      kutu.append(t); p.append(kutu);
    } else if ((m = s[i].match(/^\s*(?:[-*+]|(\d+)[.)]) /))) {
      const l = el(m[1] ? "ol" : "ul"), r = m[1] ? /^\s*\d+[.)] +/ : /^\s*[-*+] +/;
      if (m[1]) l.start = +m[1];
      while (i < s.length && r.test(s[i])) l.append(satirIci(el("li"), s[i++].replace(r, "")));
      p.append(l);
    } else if (s[i].startsWith(">")) {
      const k = [];
      while (i < s.length && s[i].startsWith(">")) k.push(s[i++].replace(/^> ?/, ""));
      p.append(satirIci(el("blockquote"), k.join(" ")));
    } else {
      const k = [s[i++]];
      while (i < s.length && s[i].trim() && !ozel.test(s[i])) k.push(s[i++]);
      p.append(satirIci(el("p"), k.join(" ")));
    }
  }
  return p;
}

/* ---------- Canli olaylar ---------- */
function mesgul(e) {
  $("#gonder").disabled = $("#yeni").disabled = $("#model").disabled = e;
  $("#durdur").hidden = !e; $("#durdur").disabled = false;
  $("#durum").textContent = e ? "Çalışıyor" : "Hazır"; $("#durum").className = "durum" + (e ? " calisiyor" : "");
}
function adi(id) { return id === "mudur" ? sahne.mudur.ad : (sahne.ajanlar.find(a => a.id === id) || {ad: id || "Ajan"}).ad; }
function satir(o, baslik, detay, sinif) {
  const li = el("li", sinif), kutu = $("#akis"), altta = kutu.scrollHeight - kutu.scrollTop - kutu.clientHeight < 40;
  li.append(el("time", null, o.saat));
  if (detay) { const d = el("details"); d.append(el("summary", null, baslik), el("pre", null, detay)); li.append(d); }
  else li.append(el("span", null, baslik));
  kutu.append(li);
  if (altta) kutu.scrollTop = kutu.scrollHeight;
}
function olay(o) {
  const a = o.ajan, arac = ofis.araclar[o.arac] || o.arac;
  switch (o.tur) {
    case "basladi": if (o.ekip) { sahne = o.ekip; ciz(); } satir(o, "Yeni iş geldi", `${o.metin}\n\nModel: ${o.model}`); break;
    case "mudur": masaDurum("mudur", "calisiyor", o.metin); satir(o, `${adi("mudur")}: ${o.metin}`); break;
    case "plan": masaDurum("mudur", ""); planCiz(o.adimlar); satir(o, `Plan hazır, ${o.adimlar.length} adım`); break;
    case "adim_basladi": masaDurum(a, "calisiyor", "Çalışıyor:", o.metin); planDurum(o.adim, "calisiyor"); satir(o, `${adi(a)} işe başladı`, o.metin); break;
    case "arac": masaDurum(a, null, arac); satir(o, `${adi(a)}: ${arac}`, o.metin); break;
    case "arac_hata": satir(o, `${adi(a)}: ${arac} hata verdi`, o.metin, "hata"); break;
    case "adim_bitti": masaDurum(a, "bitti"); planDurum(o.adim, "bitti"); satir(o, `${adi(a)} bitirdi`, o.metin); break;
    case "hata": satir(o, o.metin, null, "hata"); uyar(o.metin); break;
    case "son": {
      const iyi = o.durum === "bitti";
      document.querySelectorAll(".masa.calisiyor").forEach(m => masaDurum(m.dataset.id, iyi ? "bitti" : ""));
      satir(o, iyi ? `İş teslim edildi, ${o.token.toLocaleString("tr")} token` : "İş tamamlanamadı");
      sonRapor = o.rapor;
      $("#rapor").hidden = !o.rapor && !o.dosyalar.length;
      $("#raporMetin").replaceChildren(markdown(o.rapor)); $("#kopyala").hidden = !o.rapor;
      $("#dosyalar").replaceChildren(...o.dosyalar.map(d => {
        const l = el("a", null, d); l.href = `/api/isler/${aktif}/dosya/${d.split("/").map(encodeURIComponent).join("/")}`; return l;
      }));
      kaynak.close(); mesgul(false); gecmis();
    }
  }
}
function izle(id) {
  if (kaynak) kaynak.close();
  aktif = id; let son = -1;
  sahne = ofis.ekip; ciz(); planCiz(); $("#akis").replaceChildren(); $("#rapor").hidden = true; uyar();
  kaynak = new EventSource(`/api/isler/${id}/olaylar`);
  // Baglanti koparsa akis bastan gelir; gorulen olaylar atlanir.
  kaynak.onmessage = e => { const o = JSON.parse(e.data); if (o.no > son) { son = o.no; olay(o); } };
}
async function gecmis() {
  const l = await api("/api/isler");
  $("#gecmis").replaceChildren(...(l.length ? l.map(i => {
    const b = el("button"), iyi = i.durum === "bitti"; b.type = "button"; b.title = i.istek;
    b.append(el("span", iyi ? "bitti" : "hata", iyi ? "✓" : "✕"), el("span", null, i.istek));
    b.onclick = () => $("#durdur").hidden ? izle(i.id) : uyar("Önceki işleri, çalışan iş bitince açabilirsin.");
    return b;
  }) : ["Biten işler burada listelenir."]));
}
$("#isForm").onsubmit = async e => {
  e.preventDefault(); uyar();
  try { const {id} = await api("/api/isler", {method: "POST", body: JSON.stringify({istek: $("#istek").value})}); mesgul(true); izle(id); }
  catch (h) { uyar(h.message); }
};
$("#istek").onkeydown = e => { if (e.key === "Enter" && e.ctrlKey && !$("#gonder").disabled) $("#isForm").requestSubmit(); };
$("#durdur").onclick = async () => {
  try { await api(`/api/isler/${aktif}/durdur`, {method: "POST"}); $("#durdur").disabled = true; $("#durum").textContent = "Bu adım bitince duracak"; }
  catch (h) { uyar(h.message); }
};
$("#kopyala").onclick = async () => {
  try { await navigator.clipboard.writeText(sonRapor); $("#kopyala").textContent = "Kopyalandı"; }
  catch { $("#kopyala").textContent = "Kopyalanamadı"; }
  setTimeout(() => $("#kopyala").textContent = "Metni kopyala", 1800);
};

/* ---------- Model secimi ---------- */
function modelDoldur(secim, deger, bosMetin) {
  secim.replaceChildren();
  if (bosMetin) secim.append(new Option(bosMetin, ""));
  for (const [ad, liste] of [["Bu bilgisayarda (ücretsiz)", modeller.yerel], ["Claude API (ücretli)", modeller.bulut]]) {
    if (!liste.length) continue;
    const g = el("optgroup"); g.label = ad;
    g.append(...liste.map(m => new Option(m.boyut ? `${m.ad} (${m.boyut.toLocaleString("tr")} GB)` : m.ad, m.id)));
    secim.append(g);
  }
  if (deger && ![...secim.options].some(o => o.value === deger)) secim.append(new Option(deger, deger));
  secim.value = deger;
}
$("#model").onchange = async e => {
  uyar();
  try { ofis.model = (await api("/api/model", {method: "PUT", body: JSON.stringify({model: e.target.value})})).model; }
  catch (h) { uyar(h.message); e.target.value = ofis.model; }
};

/* ---------- Rol penceresi ---------- */
function pencereAc(id) {
  duzenlenen = id;
  const m = id === "mudur", k = m ? ofis.ekip.mudur : ofis.ekip.ajanlar.find(a => a.id === id) || {simge: "🙂", araclar: []}, f = $("#ajanForm");
  $("#pBaslik").textContent = id ? k.ad : "Yeni ajan";
  $("#pYuz").innerHTML = id ? `<svg viewBox="46 4 68 68" aria-hidden="true">${kafa(ozellik(id))}</svg>` : "";
  for (const n of ["simge", "ad", "rol", "hedef", "gecmis"]) f.elements[n].value = k[n] || "";
  modelDoldur(f.elements.model, k.model || "", "Ofisin modeli");
  $("#aracAlani").hidden = m;
  $("#aracSecim").replaceChildren(...Object.entries(ofis.araclar).map(([a, ad]) => {
    const l = el("label"), c = el("input"); c.type = "checkbox"; c.value = a; c.checked = (k.araclar || []).includes(a); l.append(c, ad); return l;
  }));
  $("#sil").hidden = !id || m; $("#sil").textContent = "Ajanı sil"; $("#pHata").textContent = "";
  $("#pencere").showModal();
}
async function ekipKaydet(e) {
  try { sahne = ofis.ekip = await api("/api/ekip", {method: "PUT", body: JSON.stringify(e)}); ciz(); $("#pencere").close(); }
  catch (h) { $("#pHata").textContent = h.message; }
}
$("#ajanForm").onsubmit = e => {
  e.preventDefault();
  const f = e.target, k = {}, y = structuredClone(ofis.ekip);
  for (const n of ["simge", "ad", "rol", "hedef", "gecmis", "model"]) k[n] = f.elements[n].value.trim();
  k.simge = k.simge || "🙂";
  if (duzenlenen === "mudur") y.mudur = k;
  else {
    k.araclar = [...document.querySelectorAll("#aracSecim input:checked")].map(c => c.value);
    k.id = duzenlenen || "ajan_" + Date.now().toString(36);
    const i = y.ajanlar.findIndex(a => a.id === k.id);
    if (i < 0) y.ajanlar.push(k); else y.ajanlar[i] = k;
  }
  ekipKaydet(y);
};
$("#sil").onclick = () => {
  const b = $("#sil");
  if (b.textContent === "Ajanı sil") { b.textContent = "Silmek için tekrar bas"; return; }
  const y = structuredClone(ofis.ekip); y.ajanlar = y.ajanlar.filter(a => a.id !== duzenlenen); ekipKaydet(y);
};
$("#vazgec").onclick = () => $("#pencere").close();
$("#yeni").onclick = () => pencereAc(null);

(async () => {
  try {
    ofis = await api("/api/ofis"); sahne = ofis.ekip; ciz(); planCiz(); mesgul(!!ofis.aktif);
    const istenen = new URLSearchParams(location.search).get("is");
    if (ofis.aktif || istenen) izle(ofis.aktif || istenen);
    modelDoldur($("#model"), ofis.model);
    await gecmis();
    modeller = await api("/api/modeller"); modelDoldur($("#model"), ofis.model);
    if (modeller.hata && ofis.model.startsWith("ollama/")) uyar(modeller.hata);
  } catch (h) { $("#durum").textContent = "Sunucuya ulaşılamadı"; $("#durum").className = "durum kopuk"; uyar(h.message); }
})();
