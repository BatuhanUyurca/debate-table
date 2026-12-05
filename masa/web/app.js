"use strict";
// Ajan mesajları güvenilmeyen veridir: yalnızca textContent ile yazılır, asla innerHTML.

const METIN = {
  tr: {
    title: "Tartışma Masası", new: "Yeni tartışma", topic: "Konu", rounds: "Tur sayısı",
    step: "Her turdan sonra beni bekle", start: "Başlat", empty: 'Henüz tartışma yok. "Yeni tartışma" ile başlayın.',
    pause: "Duraklat", resume: "Devam et", close: "Kapat", proposals: "Kör öneriler", timeline: "Tartışma",
    question: "Soru", objection: "İtiraz", constraint: "Kısıt", send: "Gönder",
    proposal: "Öneri", assumptions: "Varsayımlar", risks: "Riskler", falsification: "Şu olursa yanılırım",
    round: "Tur", paused: "duraklatıldı", object: "İtiraz et", cancel: "vazgeç",
    sourced: "kaynaklı", reasoning: "akıl yürütme", agrees: "Katıldığı", disagrees: "Katılmadığı",
    waiting: "bekliyor", offline: "bağlı değil",
    joinHint: "Ajanları bağlamak için ikisine de yaz:", serverDown: "Sunucu kapatıldı. Yeniden açmak için terminalde: debate ui", turn: "sırası", mustReply: "yanıt bekleniyor",
    closeAsk: "Tartışma uzlaşmasız kapatılsın mı?", notYet: "Henüz öneri yok.",
    st_blind: "kör tur", st_debating: "tartışma", st_final_proposed: "final önerildi",
    st_closed: "uzlaşıldı", st_unresolved: "uzlaşılamadı",
    k_argument: "argüman", k_final: "final özeti", k_final_response: "final yanıtı",
    k_moderator_reply: "moderatöre yanıt", k_question: "soru", k_objection: "itiraz", k_constraint: "kısıt",
    approve: "onayladı", reject: "reddetti", user: "Sen", result: "Final özeti", standing: "Son duruş",
    s_katiliyorum: "katılıyor", s_kismen: "kısmen", s_karsiyim: "karşı",
    h_question: "İki ajan da yanıtlar", h_objection: "İtirazının gerekçesi",
    dlFinal: "Kararı indir", dlAll: "Tümünü indir", delete: "Sil", deleteAsk: "Bu tartışma kalıcı olarak silinsin mi? Geri alınamaz.", h_constraint: "Her turda iki ajana da gösterilir",
  },
  en: {
    title: "Debate Table", new: "New debate", topic: "Topic", rounds: "Rounds",
    step: "Wait for me after each round", start: "Start", empty: 'No debates yet. Start one with "New debate".',
    pause: "Pause", resume: "Resume", close: "Close", proposals: "Blind proposals", timeline: "Debate",
    question: "Question", objection: "Objection", constraint: "Constraint", send: "Send",
    proposal: "Proposal", assumptions: "Assumptions", risks: "Risks", falsification: "I'd be wrong if",
    round: "Round", paused: "paused", object: "Object", cancel: "cancel",
    sourced: "sourced", reasoning: "reasoning", agrees: "Agrees", disagrees: "Disagrees",
    waiting: "waiting", offline: "not connected",
    joinHint: "To connect the agents, tell both:", serverDown: "The server was stopped. To start it again, run: debate ui", turn: "turn", mustReply: "reply pending",
    closeAsk: "Close this debate without agreement?", notYet: "No proposals yet.",
    st_blind: "blind round", st_debating: "debating", st_final_proposed: "final proposed",
    st_closed: "agreed", st_unresolved: "no agreement",
    k_argument: "argument", k_final: "final summary", k_final_response: "final response",
    k_moderator_reply: "reply to moderator", k_question: "question", k_objection: "objection", k_constraint: "constraint",
    approve: "approved", reject: "rejected", user: "You", result: "Final summary", standing: "Latest positions",
    s_katiliyorum: "agrees", s_kismen: "partly", s_karsiyim: "disagrees",
    h_question: "Both agents reply", h_objection: "Why you object",
    dlFinal: "Download decision", dlAll: "Download all", delete: "Delete", deleteAsk: "Delete this debate permanently? This cannot be undone.", h_constraint: "Shown to both agents every round",
  },
};
const ALANLAR = ["proposal", "assumptions", "risks", "falsification"];
const AJANLAR = ["claude", "gemini"];

let dil = "tr";
try { dil = localStorage.getItem("masa.dil") || "tr"; } catch { /* gizli pencere */ }
let secili = null, sonVeri = "", hedef = null, son = null;
// Yalnızca yenilemenin koyduğu hata kendiliğinden silinir; düğme hataları kullanıcı görene kadar kalır.
let yenilemeHatasi = false;
const $ = (id) => document.getElementById(id);
const t = (k) => METIN[dil][k] ?? k;

function el(etiket, sinif, metin) {
  const e = document.createElement(etiket);
  if (sinif) e.className = sinif;
  if (metin != null) e.textContent = metin;
  return e;
}

async function api(yol, govde) {
  const r = await fetch(yol, govde === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde),
  });
  const veri = await r.json();
  if (!r.ok) throw new Error(veri.error || r.status);
  return veri;
}

function dilUygula() {
  document.documentElement.lang = dil;
  document.querySelectorAll("[data-t]").forEach((e) => { e.textContent = t(e.dataset.t); });
  $("dil").textContent = dil === "tr" ? "EN" : "TR";
  document.title = t("title");
  sonVeri = "";
  hedefCiz();
}

async function listeYenile() {
  const liste = await api("/api/debates");
  const s = $("secici");
  s.replaceChildren(...liste.map((d) => {
    const o = el("option", null, `#${d.id} · ${d.topic.slice(0, 60)}`);
    o.value = d.id;
    return o;
  }));
  // Seçili tartışma silinmişse (başka sekmeden ya da CLI'dan) en yenisine dön.
  if (!liste.some((d) => d.id === secili)) { secili = liste[0]?.id ?? null; sonVeri = ""; hedef = null; }
  s.value = secili ?? "";
  $("bos").hidden = liste.length > 0;
  $("tartisma").hidden = !liste.length;
}

// Markdown alt kümesi: ## başlık, - madde, **kalın**, `kod`. DOM düğümü üretir, HTML yorumlamaz.
// shortcut: iç içe liste, tablo ve bağlantı düz metin kalır; ajanlar bunları sık kullanırsa genişlet.
function satirIci(e, metin) {
  for (const p of metin.split(/(\*\*[^*]+\*\*|`[^`]+`)/)) {
    if (/^\*\*[^*]+\*\*$/.test(p)) e.append(el("strong", null, p.slice(2, -2)));
    else if (/^`[^`]+`$/.test(p)) e.append(el("code", null, p.slice(1, -1)));
    else if (p) e.append(p);
  }
  return e;
}

function metinCiz(metin) {
  const kutu = el("div", "govde");
  let ul = null, paragraf = null;
  for (const satir of metin.split("\n")) {
    const b = /^#{1,6}\s+(.+)$/.exec(satir), m = /^\s*[-*]\s+(.+)$/.exec(satir);
    if (m) {
      if (!ul) kutu.append(ul = el("ul"));
      ul.append(satirIci(el("li"), m[1]));
      paragraf = null;
      continue;
    }
    ul = null;
    if (b) { kutu.append(satirIci(el("h4"), b[1])); paragraf = null; }
    else if (!satir.trim()) paragraf = null;
    else {
      if (paragraf) paragraf.append("\n"); else kutu.append(paragraf = el("p"));
      satirIci(paragraf, satir);
    }
  }
  return kutu;
}

function maddelerCiz(g) {
  return [["agrees", "arti"], ["disagrees", "eksi"]].filter(([alan]) => g[alan]?.length).map(([alan, sinif]) => {
    const ul = el("ul", "maddeler " + sinif);
    ul.setAttribute("aria-label", t(alan));
    ul.append(...g[alan].map((x) => satirIci(el("li"), x)));
    return ul;
  });
}

// Ajanın karşı taraf hakkındaki son duruşu: son argümanı. Eski itirazlar geri çekilmiş olabilir.
function sonDurus(mesajlar, ajan) {
  return mesajlar.findLast((m) => m.kind === "argument" && m.from === ajan);
}

function tutumRozet(s) { return el("span", "rozet tutum-" + s, t("s_" + s)); }

function durusCiz(m, ajan) {
  const kart = el("div", "kart");
  const ust = el("div", "satir");
  ust.append(el("strong", "ajan-" + ajan, ajan));
  if (m) {
    const a = el("a", "soluk", `#${m.id}`);
    a.href = "#m" + m.id;
    ust.append(tutumRozet(m.body.stance), a);
  }
  kart.append(ust, ...(m ? maddelerCiz(m.body) : []));
  return kart;
}

// Sırası gelen ajan yazarken nabız göndermez (bekleme komutu çalışmıyor): ona 10 dk süre tanı.
function bagli(bilgi) { return yas(bilgi.heartbeat_at) < (bilgi.action ? 600 : 45); }

function yas(zaman) { return zaman ? (Date.now() - Date.parse(zaman)) / 1000 : Infinity; }

function kaynakRozet(govde) {
  const k = govde.sources || [];
  const r = el("span", "rozet " + (k.length ? "kaynakli" : "akil"), k.length ? t("sourced") : t("reasoning"));
  if (k.length) r.title = k.map((x) => x.ref + (x.note ? ` — ${x.note}` : "")).join("\n");
  return r;
}

function ciz(d) {
  const aktif = !["closed", "unresolved"].includes(d.status);
  $("baslikKonu").textContent = d.topic;
  const rozet = $("durumRozet");
  rozet.textContent = t("st_" + d.status) + (d.paused ? ` · ${t("paused")}` : "");
  rozet.className = "rozet durum-" + d.status;
  const tur = Math.max(...AJANLAR.map((a) => d.agents[a].round));
  $("turBilgi").textContent = d.status === "blind" || !aktif ? "" : `${t("round")} ${Math.min(tur, d.max_rounds)} / ${d.max_rounds}`;
  $("duraklat").hidden = !aktif || !!d.paused;
  $("devam").hidden = !aktif || !d.paused;
  $("kapat").hidden = !aktif;
  $("moderator").hidden = !aktif;
  $("indirKarar").hidden = !d.messages.some((m) => m.kind === "final");
  $("sil").hidden = aktif;

  $("katil").hidden = !aktif || AJANLAR.every((a) => bagli(d.agents[a]));
  $("katil").textContent = `${t("joinHint")} "join debate ${d.id}"`;
  $("ajanlar").replaceChildren(...AJANLAR.map((a) => {
    const bilgi = d.agents[a];
    const kutu = el("div", "ajan ajan-" + a);
    kutu.append(el("strong", null, a));
    const parcalar = [];
    if (d.pending[a].length) parcalar.push(t("mustReply"));
    else if (bilgi.action) parcalar.push(t("turn"));
    if (aktif) parcalar.push(bagli(bilgi) ? t("waiting") : t("offline"));
    kutu.append(el("span", "soluk", parcalar.join(" · ")));
    return kutu;
  }));

  const kisitlar = d.messages.filter((m) => m.kind === "constraint");
  $("kisitlar").replaceChildren(...kisitlar.map((m) => el("li", null, `${t("constraint")}: ${m.body.text}`)));

  const final = d.status === "debating" ? null : d.messages.findLast((m) => m.kind === "final");
  $("sonucBolum").hidden = !final;
  $("sonuc").replaceChildren(...(final ? [mesajCiz(final, aktif)] : []));

  const duruslar = AJANLAR.map((a) => sonDurus(d.messages, a));
  $("durusBolum").hidden = !duruslar.some(Boolean);
  $("durus").replaceChildren(...AJANLAR.map((a, i) => durusCiz(duruslar[i], a)));

  // Kör öneriler yan yana, alan alan.
  const oneriler = Object.fromEntries(d.messages.filter((m) => m.kind === "proposal").map((m) => [m.from, m]));
  const k = $("karsilastirma");
  if (!Object.keys(oneriler).length) {
    k.replaceChildren(el("p", "soluk", t("notYet")));
  } else {
    const tablo = el("div", "tablo");
    tablo.append(el("div", "hucre bas"), ...AJANLAR.map((a) => el("div", "hucre bas ajan-" + a, a)));
    for (const alan of ALANLAR) {
      tablo.append(el("div", "hucre alan", t(alan)));
      for (const a of AJANLAR) {
        const h = el("div", "hucre");
        h.append(metinCiz(oneriler[a]?.body[alan] ?? "…"));
        h.dataset.ajan = a;
        tablo.append(h);
      }
    }
    tablo.append(el("div", "hucre alan"));
    for (const a of AJANLAR) {
      const h = el("div", "hucre");
      h.dataset.ajan = a;
      if (oneriler[a]) {
        h.append(kaynakRozet(oneriler[a].body));
        if (aktif) h.append(itirazDugmesi(oneriler[a]));
      }
      tablo.append(h);
    }
    k.replaceChildren(tablo);
  }

  const akis = d.messages.filter((m) => m.kind !== "proposal" && m.kind !== "constraint" && m !== final);
  $("akis").replaceChildren(...akis.map((m) => mesajCiz(m, aktif)));
}

function itirazDugmesi(m) {
  const b = el("button", "kucuk", t("object"));
  b.type = "button";
  b.addEventListener("click", () => {
    hedef = { id: m.id, from: m.from };
    hedefCiz();
    $("mesaj").focus();
  });
  return b;
}

function mesajCiz(m, aktif) {
  const li = el("li", "mesaj mesaj-" + m.from);
  li.id = "m" + m.id;
  const ust = el("div", "satir");
  ust.append(el("strong", null, m.from === "user" ? t("user") : m.from), el("span", "soluk", `#${m.id} · ${t("k_" + m.kind)}`));
  const g = m.body;
  if (g.stance) ust.append(tutumRozet(g.stance));
  if (m.kind === "final_response") ust.append(el("span", "rozet", g.approve ? t("approve") : t("reject")));
  if (m.reply_to) {
    const a = el("a", "soluk", `↩ #${m.reply_to}`);
    a.href = "#m" + m.reply_to;
    ust.append(a);
  }
  if (m.kind === "argument") ust.append(kaynakRozet(g));
  ust.append(el("span", "bosluk"));
  if (aktif && m.from !== "user") ust.append(itirazDugmesi(m));
  li.append(ust, metinCiz(g.content ?? g.text ?? g.note ?? ""), ...maddelerCiz(g));
  return li;
}

function hedefCiz() {
  // Hedef seçiliyken mesaj itirazdır; soru/kısıt seçimi devre dışı kalır.
  const h = $("hedef");
  const turler = document.querySelectorAll('input[name="tur"]');
  turler.forEach((r) => { r.disabled = !!hedef; });
  $("mesaj").placeholder = t("h_" + (hedef ? "objection" : [...turler].find((r) => r.checked).value));
  h.hidden = !hedef;
  if (hedef) {
    h.replaceChildren(el("span", null, `${t("objection")}: #${hedef.id} (${hedef.from}) `));
    const v = el("button", "kucuk", t("cancel"));
    v.type = "button";
    v.addEventListener("click", () => { hedef = null; hedefCiz(); });
    h.append(v);
  }
}

async function yenile() {
  try {
    await listeYenile();
    if (secili == null) return;
    const istenen = secili;
    const d = await api(`/api/debates/${istenen}`);
    if (istenen !== secili) return; // bu sırada başka tartışma seçildi: geç gelen cevabı at
    son = d;
    // Bağlantı durumu zamanla değişir; veri aynı kalsa bile yeniden çizilmeli.
    const json = JSON.stringify([d, AJANLAR.map((a) => bagli(d.agents[a]))]);
    if (json !== sonVeri) { sonVeri = json; ciz(d); }
    $("baglanti").hidden = true;
    if (yenilemeHatasi) { $("hata").textContent = ""; yenilemeHatasi = false; }
  } catch (e) {
    // fetch sunucuya ulaşamayınca TypeError atar (Ctrl+C ile kapatılmış); 2 sn'de bir denemeye devam eder.
    if (e instanceof TypeError) {
      $("baglanti").textContent = t("serverDown");
      $("baglanti").hidden = false;
    } else { $("hata").textContent = e.message; yenilemeHatasi = true; }
  }
}

$("dil").addEventListener("click", () => {
  dil = dil === "tr" ? "en" : "tr";
  try { localStorage.setItem("masa.dil", dil); } catch { /* yoksay */ }
  dilUygula();
  yenile();
});
$("yeniAc").addEventListener("click", () => { $("yeniForm").hidden = !$("yeniForm").hidden; $("konu").focus(); });
$("secici").addEventListener("change", (e) => { secili = Number(e.target.value); sonVeri = ""; hedef = null; yenile(); });
$("yeniForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const r = await api("/api/debates", {
      topic: $("konu").value, max_rounds: Number($("tur").value), step_mode: $("adim").checked,
    });
    secili = r.id; sonVeri = ""; $("konu").value = ""; $("yeniForm").hidden = true;
    yenile();
  } catch (err) { alert(err.message); }
});
document.querySelectorAll('input[name="tur"]').forEach((r) => r.addEventListener("change", hedefCiz));
$("moderator").addEventListener("submit", async (e) => {
  e.preventDefault();
  const tur = hedef ? "objection" : document.querySelector('input[name="tur"]:checked').value;
  $("hata").textContent = "";
  try {
    await api(`/api/debates/${son.id}/moderator`, { kind: tur, text: $("mesaj").value, reply_to: hedef?.id ?? null });
    $("mesaj").value = ""; hedef = null; hedefCiz();
    yenile();
  } catch (err) { $("hata").textContent = err.message; }
});
$("mesaj").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("moderator").requestSubmit();
});
for (const [id, eylem] of [["duraklat", "pause"], ["devam", "resume"], ["kapat", "close"]]) {
  $(id).addEventListener("click", async () => {
    if (eylem === "close" && !confirm(t("closeAsk"))) return;
    try { await api(`/api/debates/${son.id}/${eylem}`, {}); yenile(); }
    catch (err) { $("hata").textContent = err.message; }
  });
}

function indir(ad, metin, tur) {
  const a = el("a");
  a.href = URL.createObjectURL(new Blob([metin], { type: tur }));
  a.download = ad;
  a.click();
  URL.revokeObjectURL(a.href);
}
$("indirKarar").addEventListener("click", () => {
  const final = son.messages.findLast((m) => m.kind === "final");
  const yanit = son.messages.findLast((m) => m.kind === "final_response");
  const durum = `${t("st_" + son.status)}` + (yanit?.note ? ` — ${yanit.from}: ${yanit.note}` : "");
  indir(`debate-${son.id}-karar.md`, `# ${son.topic}\n\n_${durum}_\n\n${final.body.content}\n`, "text/markdown");
});
$("indirTum").addEventListener("click", () => {
  indir(`debate-${son.id}.json`, JSON.stringify(son, null, 2), "application/json");
});
$("sil").addEventListener("click", async () => {
  // Ekranda görünen tartışma silinir (son), seçicideki değil.
  const { id, topic } = son;
  if (!confirm(`#${id} · ${topic.slice(0, 80)}\n\n${t("deleteAsk")}`)) return;
  try { await api(`/api/debates/${id}/delete`, {}); secili = null; sonVeri = ""; yenile(); }
  catch (err) { $("hata").textContent = err.message; }
});

// Mesaj kutusu alttan sabit: tutamaç sağ üstte, yukarı çekince büyür.
$("tutamac").addEventListener("pointerdown", (e) => {
  const m = $("mesaj"), y0 = e.clientY, h0 = m.offsetHeight;
  e.target.setPointerCapture(e.pointerId);
  const tasi = (ev) => {
    m.style.height = Math.min(innerHeight * 0.6, Math.max(48, h0 + y0 - ev.clientY)) + "px";
    document.body.style.paddingBottom = $("moderator").offsetHeight + 32 + "px";
  };
  e.target.addEventListener("pointermove", tasi);
  e.target.addEventListener("pointerup", () => e.target.removeEventListener("pointermove", tasi), { once: true });
});

dilUygula();
yenile();
setInterval(yenile, 2000);
