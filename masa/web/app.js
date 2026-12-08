"use strict";
// Ajan mesajları güvenilmeyen veridir: yalnızca textContent ile yazılır, asla HTML ayrıştırılmaz.

const METIN = {
  tr: {
    title: "Tartışma Masası", debateSelect: "Tartışma", new: "Yeni tartışma", topic: "Konu", rounds: "Tur sayısı",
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
    title: "Debate Table", debateSelect: "Debate", new: "New debate", topic: "Topic", rounds: "Rounds",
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

class AgHatasi extends Error {}

let dil = "tr";
try {
  const kayitli = localStorage.getItem("masa.dil");
  if (kayitli && kayitli in METIN) dil = kayitli;
} catch { /* gizli pencere */ }
let secili = null, sonVeri = "", sonListe = "", hedef = null, son = null;
let surum = 0, aktifIstek = 0;
// Yalnızca yenilemenin koyduğu hata kendiliğinden silinir; düğme hataları kullanıcı görene kadar kalır.
let yenilemeHatasi = false;
const $ = (id) => document.getElementById(id);
const t = (k, dilKodu = dil) => (METIN[dilKodu] || METIN.en)[k] ?? k;

function el(etiket, sinif, metin) {
  const e = document.createElement(etiket);
  if (sinif) e.className = sinif;
  if (metin != null) e.textContent = metin;
  return e;
}

async function api(yol, govde) {
  let r;
  try {
    r = await fetch(yol, govde === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde),
    });
  } catch (e) {
    throw new AgHatasi(e?.message || "Network error");
  }
  let veri;
  try {
    veri = await r.json();
  } catch {
    throw new Error(`HTTP ${r.status}`);
  }
  if (!r.ok) throw new Error(veri.error || String(r.status));
  return veri;
}

// Sırası gelen ajan yazarken nabız göndermez (bekleme komutu çalışmıyor): ona 10 dk süre tanı.
function yas(zaman, simdi = Date.now()) {
  return zaman ? (simdi - Date.parse(zaman)) / 1000 : Infinity;
}

function bagli(bilgi, simdi = Date.now()) {
  return yas(bilgi?.heartbeat_at, simdi) < (bilgi?.action ? 600 : 45);
}

// Ham heartbeat_at her ~7.5-15 sn değişir; görünür bağlantı durumu değişmedikçe DOM'u silme.
function veriImzasi(d, simdi = Date.now()) {
  const agents = {};
  for (const a of AJANLAR) {
    const bilgi = d.agents?.[a] || {};
    const { heartbeat_at, ...gorunur } = bilgi;
    agents[a] = { ...gorunur, connected: bagli(bilgi, simdi) };
  }
  return JSON.stringify({ ...d, agents });
}

function listeImzasi(liste) {
  return JSON.stringify(liste.map((d) => [d.id, d.topic, d.status]));
}

// #sonuc ve #indirKarar yalnızca geçerli bir finali gösterir; reddedilip tartışmaya dönen eski finali değil.
function aktifFinal(d) {
  if (!d || !Array.isArray(d.messages)) return null;
  if (d.status === "blind" || d.status === "debating") return null;
  const final = d.messages.findLast((m) => m.kind === "final");
  if (!final) return null;
  if (d.status === "final_proposed" || d.status === "closed") return final;
  const sonraki = d.messages.filter((m) => m.id > final.id);
  if (sonraki.some((m) => m.kind === "argument")) return null;
  const yanit = sonraki.findLast((m) => m.kind === "final_response");
  if (yanit && !yanit.body?.approve) {
    if (sonraki.some((m) => m.id > yanit.id)) return null;
    const konusmalar = d.messages.filter((m) => m.kind === "argument" || m.kind === "final").length;
    if (typeof d.max_rounds === "number" && 2 + Math.floor(konusmalar / 2) <= d.max_rounds) {
      return null;
    }
  }
  return final;
}

function finalYaniti(mesajlar, final) {
  if (!final || !Array.isArray(mesajlar)) return null;
  return mesajlar.findLast((m) => m.kind === "final_response" && m.id > final.id) ?? null;
}

function kararDosyaAdi(id, dilKodu = dil) {
  return dilKodu === "tr" ? `debate-${id}-karar.md` : `debate-${id}-decision.md`;
}

function kararMarkdown(d, dilKodu = dil) {
  const final = aktifFinal(d);
  if (!final) return null;
  const yanit = finalYaniti(d.messages, final);
  const not = yanit?.body?.note;
  const durum = `${t("st_" + d.status, dilKodu)}` + (not ? ` — ${yanit.from}: ${not}` : "");
  return `# ${d.topic}\n\n_${durum}_\n\n${final.body.content}\n`;
}

function dilUygula() {
  document.documentElement.lang = dil;
  document.querySelectorAll("[data-t]").forEach((e) => { e.textContent = t(e.dataset.t); });
  $("secici").setAttribute("aria-label", t("debateSelect"));
  $("dil").textContent = dil === "tr" ? "EN" : "TR";
  document.title = t("title");
  sonVeri = "";
  hedefCiz();
}

async function listeYenile(buSurum) {
  const liste = await api("/api/debates");
  if (buSurum !== surum) return false;
  const s = $("secici");
  const imza = listeImzasi(liste);
  if (imza !== sonListe) {
    sonListe = imza;
    s.replaceChildren(...liste.map((d) => {
      const o = el("option", null, `#${d.id} · ${d.topic.slice(0, 60)}`);
      o.value = String(d.id);
      return o;
    }));
  }
  // Seçili tartışma silinmişse (başka sekmeden ya da CLI'dan) en yenisine dön.
  if (!liste.some((d) => d.id === secili)) {
    secili = liste[0]?.id ?? null;
    son = null;
    sonVeri = "";
    hedef = null;
    hedefCiz();
  }
  const hedefDeger = secili == null ? "" : String(secili);
  if (s.value !== hedefDeger) s.value = hedefDeger;
  $("bos").hidden = liste.length > 0;
  if (!liste.length) {
    $("tartisma").hidden = true;
    $("moderator").hidden = true;
  }
  return true;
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
  for (const satir of String(metin ?? "").split("\n")) {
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

function kaynakBileseni(govde) {
  const k = Array.isArray(govde?.sources) ? govde.sources : [];
  if (!k.length) {
    return { rozet: el("span", "rozet akil", t("reasoning")), liste: null };
  }
  const b = el("button", "rozet kaynakli", `${t("sourced")} (${k.length})`);
  b.type = "button";
  b.setAttribute("aria-expanded", "false");
  const ul = el("ul", "kaynak-liste");
  ul.hidden = true;
  for (const x of k) {
    const li = el("li");
    li.append(el("code", null, x.ref ?? ""));
    if (x.note) li.append(el("span", "soluk", ` — ${x.note}`));
    ul.append(li);
  }
  b.addEventListener("click", () => {
    const acik = ul.hidden;
    ul.hidden = !acik;
    b.setAttribute("aria-expanded", String(acik));
  });
  return { rozet: b, liste: ul };
}

function ciz(d) {
  $("tartisma").hidden = false;
  const aktif = !["closed", "unresolved"].includes(d.status);
  const final = aktifFinal(d);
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
  $("indirKarar").hidden = !final;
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
        if (alan === ALANLAR[0] && oneriler[a]) h.id = "m" + oneriler[a].id;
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
        const kaynak = kaynakBileseni(oneriler[a].body);
        h.append(kaynak.rozet);
        if (aktif) h.append(itirazDugmesi(oneriler[a]));
        if (kaynak.liste) h.append(kaynak.liste);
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
  const kaynak = m.kind === "argument" ? kaynakBileseni(g) : null;
  if (kaynak) ust.append(kaynak.rozet);
  ust.append(el("span", "bosluk"));
  if (aktif && m.from !== "user") ust.append(itirazDugmesi(m));
  li.append(ust);
  if (kaynak?.liste) li.append(kaynak.liste);
  li.append(metinCiz(g.content ?? g.text ?? g.note ?? ""), ...maddelerCiz(g));
  return li;
}

function hedefCiz() {
  // Hedef seçiliyken mesaj itirazdır; soru/kısıt seçimi devre dışı kalır.
  const h = $("hedef");
  const turler = document.querySelectorAll('input[name="tur"]');
  turler.forEach((r) => { r.disabled = !!hedef; });
  const seciliTur = [...turler].find((r) => r.checked)?.value || "question";
  $("mesaj").placeholder = t("h_" + (hedef ? "objection" : seciliTur));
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
  const buSurum = ++surum;
  aktifIstek++;
  try {
    if (!(await listeYenile(buSurum))) return;
    if (secili == null) {
      $("tartisma").hidden = true;
      $("moderator").hidden = true;
      $("baglanti").hidden = true;
      if (yenilemeHatasi) { $("hata").textContent = ""; yenilemeHatasi = false; }
      return;
    }
    const istenen = secili;
    const d = await api(`/api/debates/${istenen}`);
    if (buSurum !== surum || istenen !== secili) return; // bu sırada başka tartışma seçildi: geç gelen cevabı at
    son = d;
    const imza = veriImzasi(d);
    if (imza !== sonVeri) { sonVeri = imza; ciz(d); }
    $("baglanti").hidden = true;
    if (yenilemeHatasi) { $("hata").textContent = ""; yenilemeHatasi = false; }
  } catch (e) {
    if (buSurum !== surum) return;
    // Yalnızca fetch ağ hataları (AgHatasi) sunucunun kapalı olduğunu gösterir; çizim hataları ayrı raporlanır.
    if (e instanceof AgHatasi) {
      $("baglanti").textContent = t("serverDown");
      $("baglanti").hidden = false;
    } else {
      $("hata").textContent = e?.message || String(e);
      yenilemeHatasi = true;
    }
  } finally {
    aktifIstek--;
  }
}

async function kilitle(dugme, is) {
  if (!dugme || dugme.disabled) return;
  dugme.disabled = true;
  try { return await is(); }
  finally { dugme.disabled = false; }
}

function indir(ad, metin, tur) {
  const url = URL.createObjectURL(new Blob([metin], { type: tur }));
  const a = el("a");
  a.href = url;
  a.download = ad;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

if (typeof document !== "undefined") {
  $("dil").addEventListener("click", () => {
    dil = dil === "tr" ? "en" : "tr";
    try { localStorage.setItem("masa.dil", dil); } catch { /* yoksay */ }
    dilUygula();
    yenile();
  });
  $("yeniAc").addEventListener("click", () => { $("yeniForm").hidden = !$("yeniForm").hidden; $("konu").focus(); });
  $("secici").addEventListener("change", (e) => {
    secili = Number(e.target.value);
    son = null;
    sonVeri = "";
    hedef = null;
    hedefCiz();
    yenile();
  });
  $("yeniForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const dugme = $("yeniForm").querySelector('button[type="submit"]');
    await kilitle(dugme, async () => {
      $("hata").textContent = "";
      try {
        const r = await api("/api/debates", {
          topic: $("konu").value, max_rounds: Number($("tur").value), step_mode: $("adim").checked,
        });
        secili = r.id;
        son = null;
        sonVeri = "";
        hedef = null;
        hedefCiz();
        $("konu").value = "";
        $("yeniForm").hidden = true;
        yenile();
      } catch (err) { $("hata").textContent = err.message; }
    });
  });
  document.querySelectorAll('input[name="tur"]').forEach((r) => r.addEventListener("change", hedefCiz));
  $("moderator").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!son) return;
    const dugme = $("moderator").querySelector('button[type="submit"]');
    await kilitle(dugme, async () => {
      if (!son) return;
      const did = son.id;
      const tur = hedef ? "objection" : (document.querySelector('input[name="tur"]:checked')?.value || "question");
      $("hata").textContent = "";
      try {
        await api(`/api/debates/${did}/moderator`, { kind: tur, text: $("mesaj").value, reply_to: hedef?.id ?? null });
        $("mesaj").value = "";
        hedef = null;
        hedefCiz();
        yenile();
      } catch (err) { $("hata").textContent = err.message; }
    });
  });
  $("mesaj").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("moderator").requestSubmit();
  });
  for (const [id, eylem] of [["duraklat", "pause"], ["devam", "resume"], ["kapat", "close"]]) {
    $(id).addEventListener("click", async () => {
      const dugme = $(id);
      if (!son || dugme.disabled) return;
      const did = son.id;
      if (eylem === "close" && !confirm(t("closeAsk"))) return;
      await kilitle(dugme, async () => {
        $("hata").textContent = "";
        try { await api(`/api/debates/${did}/${eylem}`, {}); yenile(); }
        catch (err) { $("hata").textContent = err.message; }
      });
    });
  }

  $("indirKarar").addEventListener("click", () => {
    if (!son) return;
    const md = kararMarkdown(son, dil);
    if (!md) return;
    indir(kararDosyaAdi(son.id, dil), md, "text/markdown");
  });
  $("indirTum").addEventListener("click", () => {
    if (!son) return;
    indir(`debate-${son.id}.json`, JSON.stringify(son, null, 2), "application/json");
  });
  $("sil").addEventListener("click", async () => {
    const dugme = $("sil");
    // Ekranda görünen tartışma silinir (son), seçicideki değil.
    if (!son || dugme.disabled) return;
    const { id, topic } = son;
    if (!confirm(`#${id} · ${topic.slice(0, 80)}\n\n${t("deleteAsk")}`)) return;
    await kilitle(dugme, async () => {
      $("hata").textContent = "";
      try {
        await api(`/api/debates/${id}/delete`, {});
        secili = null;
        son = null;
        sonVeri = "";
        hedef = null;
        hedefCiz();
        yenile();
      } catch (err) { $("hata").textContent = err.message; }
    });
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
  setInterval(() => { if (aktifIstek === 0) yenile(); }, 2000);
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    METIN, ALANLAR, AJANLAR, AgHatasi,
    yas, bagli, veriImzasi, listeImzasi,
    aktifFinal, finalYaniti, kararDosyaAdi, kararMarkdown,
    satirIci, metinCiz, kaynakBileseni, mesajCiz,
  };
}
