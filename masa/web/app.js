"use strict";
// Ajan mesajları güvenilmeyen veridir: yalnızca textContent ile yazılır, asla innerHTML.

const METIN = {
  tr: {
    title: "Tartışma Masası", new: "Yeni tartışma", topic: "Konu", rounds: "Tur sayısı",
    step: "Her turdan sonra beni bekle", start: "Başlat", empty: 'Henüz tartışma yok. "Yeni tartışma" ile başlayın.',
    pause: "Duraklat", resume: "Devam et", close: "Kapat", proposals: "Kör öneriler", timeline: "Tartışma",
    question: "Soru", objection: "İtiraz", constraint: "Kısıt", send: "Gönder",
    proposal: "Öneri", assumptions: "Varsayımlar", risks: "Riskler", falsification: "Şu olursa yanılırım",
    round: "Tur", paused: "duraklatıldı", object: "İtiraz et", to: "Hedef", cancel: "vazgeç",
    sourced: "kaynaklı", reasoning: "akıl yürütme", agrees: "Katıldığı", disagrees: "Katılmadığı",
    waiting: "bekliyor", offline: "bağlı değil", turn: "sırası", mustReply: "yanıt bekleniyor",
    closeAsk: "Tartışma uzlaşmasız kapatılsın mı?", notYet: "Henüz öneri yok.",
    st_blind: "kör tur", st_debating: "tartışma", st_final_proposed: "final önerildi",
    st_closed: "uzlaşıldı", st_unresolved: "uzlaşılamadı",
    k_argument: "argüman", k_final: "final özeti", k_final_response: "final yanıtı",
    k_moderator_reply: "moderatöre yanıt", k_question: "soru", k_objection: "itiraz", k_constraint: "kısıt",
    approve: "onayladı", reject: "reddetti", user: "Sen",
  },
  en: {
    title: "Debate Table", new: "New debate", topic: "Topic", rounds: "Rounds",
    step: "Wait for me after each round", start: "Start", empty: 'No debates yet. Start one with "New debate".',
    pause: "Pause", resume: "Resume", close: "Close", proposals: "Blind proposals", timeline: "Debate",
    question: "Question", objection: "Objection", constraint: "Constraint", send: "Send",
    proposal: "Proposal", assumptions: "Assumptions", risks: "Risks", falsification: "I'd be wrong if",
    round: "Round", paused: "paused", object: "Object", to: "Target", cancel: "cancel",
    sourced: "sourced", reasoning: "reasoning", agrees: "Agrees", disagrees: "Disagrees",
    waiting: "waiting", offline: "not connected", turn: "turn", mustReply: "reply pending",
    closeAsk: "Close this debate without agreement?", notYet: "No proposals yet.",
    st_blind: "blind round", st_debating: "debating", st_final_proposed: "final proposed",
    st_closed: "agreed", st_unresolved: "no agreement",
    k_argument: "argument", k_final: "final summary", k_final_response: "final response",
    k_moderator_reply: "reply to moderator", k_question: "question", k_objection: "objection", k_constraint: "constraint",
    approve: "approved", reject: "rejected", user: "You",
  },
};
const ALANLAR = ["proposal", "assumptions", "risks", "falsification"];
const AJANLAR = ["claude", "gemini"];

let dil = "tr";
try { dil = localStorage.getItem("masa.dil") || "tr"; } catch { /* gizli pencere */ }
let secili = null, sonVeri = "", hedef = null;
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
  const onceki = s.value;
  s.replaceChildren(...liste.map((d) => {
    const o = el("option", null, `#${d.id} · ${d.topic.slice(0, 60)}`);
    o.value = d.id;
    return o;
  }));
  if (secili == null && liste.length) secili = liste[0].id;
  s.value = secili ?? onceki;
  $("bos").hidden = liste.length > 0;
  $("tartisma").hidden = !liste.length;
}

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

  $("ajanlar").replaceChildren(...AJANLAR.map((a) => {
    const bilgi = d.agents[a];
    const kutu = el("div", "ajan ajan-" + a);
    kutu.append(el("strong", null, a));
    const parcalar = [];
    if (d.pending[a].length) parcalar.push(t("mustReply"));
    else if (bilgi.action) parcalar.push(t("turn"));
    parcalar.push(yas(bilgi.heartbeat_at) < 45 ? t("waiting") : t("offline"));
    kutu.append(el("span", "soluk", parcalar.join(" · ")));
    return kutu;
  }));

  const kisitlar = d.messages.filter((m) => m.kind === "constraint");
  $("kisitlar").replaceChildren(...kisitlar.map((m) => el("li", null, `${t("constraint")}: ${m.body.text}`)));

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
        const h = el("div", "hucre", oneriler[a]?.body[alan] ?? "…");
        h.dataset.ajan = a;
        tablo.append(h);
      }
    }
    tablo.append(el("div", "hucre alan"));
    for (const a of AJANLAR) {
      const h = el("div", "hucre");
      if (oneriler[a]) {
        h.append(kaynakRozet(oneriler[a].body));
        if (aktif) h.append(itirazDugmesi(oneriler[a]));
      }
      tablo.append(h);
    }
    k.replaceChildren(tablo);
  }

  const akis = d.messages.filter((m) => m.kind !== "proposal" && m.kind !== "constraint");
  $("akis").replaceChildren(...akis.map((m) => mesajCiz(m, aktif)));
}

function itirazDugmesi(m) {
  const b = el("button", "kucuk", t("object"));
  b.type = "button";
  b.addEventListener("click", () => {
    hedef = { id: m.id, from: m.from };
    document.querySelector('input[name="tur"][value="objection"]').checked = true;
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
  if (g.stance) ust.append(el("span", "rozet tutum-" + g.stance, g.stance));
  if (m.kind === "final_response") ust.append(el("span", "rozet", g.approve ? t("approve") : t("reject")));
  if (m.reply_to) {
    const a = el("a", "soluk", `↩ #${m.reply_to}`);
    a.href = "#m" + m.reply_to;
    ust.append(a);
  }
  if (m.kind === "argument") ust.append(kaynakRozet(g));
  ust.append(el("span", "bosluk"));
  if (aktif && m.from !== "user") ust.append(itirazDugmesi(m));
  li.append(ust, el("div", "govde", g.content ?? g.text ?? g.note ?? ""));
  for (const [alan, sinif] of [["agrees", "arti"], ["disagrees", "eksi"]]) {
    if (g[alan]?.length) {
      const ul = el("ul", "maddeler " + sinif);
      ul.setAttribute("aria-label", t(alan));
      ul.append(...g[alan].map((x) => el("li", null, x)));
      li.append(ul);
    }
  }
  return li;
}

function hedefCiz() {
  const h = $("hedef");
  const itiraz = document.querySelector('input[name="tur"]:checked')?.value === "objection";
  h.hidden = !(itiraz && hedef);
  if (hedef) {
    h.replaceChildren(el("span", null, `${t("to")}: #${hedef.id} (${hedef.from}) `));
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
    const d = await api(`/api/debates/${secili}`);
    const json = JSON.stringify(d);
    if (json !== sonVeri) { sonVeri = json; ciz(d); }
  } catch (e) {
    $("hata").textContent = e.message;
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
  const tur = document.querySelector('input[name="tur"]:checked').value;
  $("hata").textContent = "";
  try {
    await api(`/api/debates/${secili}/moderator`, {
      kind: tur, text: $("mesaj").value, reply_to: tur === "objection" ? hedef?.id ?? null : null,
    });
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
    try { await api(`/api/debates/${secili}/${eylem}`, {}); yenile(); }
    catch (err) { $("hata").textContent = err.message; }
  });
}

dilUygula();
yenile();
setInterval(yenile, 2000);
