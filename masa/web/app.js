"use strict";
// Ajan mesajları güvenilmeyen veridir: yalnızca textContent ile yazılır, asla HTML ayrıştırılmaz.

const METIN = {
  tr: {
    title: "Tartışma Masası", debateSelect: "Tartışma", new: "Yeni tartışma", topic: "Konu", rounds: "Tur sayısı",
    step: "Her turdan sonra beni bekle", stepHint: "İlk tartışman mı? Ajanlar birkaç dakikada bitirir. Araya girmek istersen \"Her turdan sonra beni bekle\" seçeneğini işaretle.", start: "Başlat", empty: 'Henüz tartışma yok. "Yeni tartışma" ile başlayın.',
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
    approve: "onayladı", reject: "reddetti", user: "Sen", result: "Final özeti", standing: "Nerede duruyorlar",
    boardOpen: "Açık anlaşmazlıklar", boardLast: "Final öncesi son itirazlar", boardAgreed: "Uzlaşılanlar", boardNone: "Açık anlaşmazlık yok.", stanceChanged: "fikir değiştirdi", more: "Diğer",
    s_katiliyorum: "katılıyor", s_kismen: "kısmen", s_karsiyim: "karşı",
    h_question: "İki ajan da yanıtlar", h_objection: "İtirazının gerekçesi",
    dlFinal: "Kararı indir", dlAdr: "ADR indir", dlAll: "Tümünü indir", cpFinal: "Kararı kopyala", cpAdr: "ADR kopyala", cpAll: "Tümünü kopyala", copyFailed: "Panoya kopyalanamadı.", closeSure: "Emin misin?", deleteSure: "Kalıcı silinsin mi?", delete: "Sil", deleteAsk: "Bu tartışma kalıcı olarak silinsin mi? Geri alınamaz.", h_constraint: "Her turda iki ajana da gösterilir",
    copy: "Kopyala", copied: "Kopyalandı", titlePaused: "Duraklatıldı", titleDone: "Bitti",
    template: "Şablon", tpl_custom: "Özel", tpl_architecture: "Mimari Karar", tpl_critique: "Tasarım Eleştirisi", tpl_tradeoff: "Trade-off",
    initialContext: "Başlangıç bağlamı (isteğe bağlı)", contextLabel: "Bağlam / özet",
    contextFilesLabel: "Referans dosya yolları (satır başına bir yol)",
    initialConstraintsLabel: "Başlangıç kısıtları (satır başına bir kısıt)",
    contextFiles: "Referans dosyalar",
    finalAgreed: "Uzlaşılanlar", finalDisagreements: "Ayrışmalar", finalUserDecisions: "Sana bırakılan kararlar",
    finalDecision: "Nihai Karar", finalDecisionPlaceholder: "Bu tartışma sonucunda aldığın nihai kararı not et...",
    decisionHint: "Karar sonradan doğru ya da yanlış çıktıysa buraya not düşebilirsin.",
    saveDecision: "Kararı kaydet", decisionSaved: "Kaydedildi", decisionCleared: "Karar notu temizlendi",
    adrStatus: "Durum", adrDate: "Tarih", adrContext: "Bağlam", adrConstraints: "Kısıtlar",
    adrProposals: "Değerlendirilen Seçenekler (Kör Öneriler)",
    adrRejected: "Final Önerisi (Reddedildi)", adrProposedBy: "Öneren", adrRejectedBy: "Reddeden", adrReason: "Gerekçe",
    adrPropAgreed: "Önerilen uzlaşma maddeleri", adrPropDisagreements: "Önerilen ayrışma maddeleri",
    stanceStrip: "Tutum çizelgesi",
    filterSearchPlaceholder: "Mesajlarda ara...", filterAllAuthors: "Tüm yazarlar", filterAllKinds: "Tüm türler",
    filterAuthorLabel: "Yazara göre filtrele", filterKindLabel: "Türe göre filtrele",
    moderatorKind: "Mesaj türü", moderatorMessage: "Moderatör mesajı",
    filterStanceAgree: "tutum: katılıyor", filterStancePartly: "tutum: kısmen", filterStanceDisagree: "tutum: karşı",
    filterClear: "Temizle", filterEmpty: "Filtreye uyan mesaj yok.",
    seats: "Koltuklar", seat1: "Koltuk 1", seat2: "Koltuk 2",
    seatHint: "Küçük harf, rakam, - veya _ (örn. codex)",
  },
  en: {
    title: "Debate Table", debateSelect: "Debate", new: "New debate", topic: "Topic", rounds: "Rounds",
    step: "Wait for me after each round", stepHint: "First debate? The agents finish in a few minutes. Tick \"Wait for me after each round\" if you want time to step in.", start: "Start", empty: 'No debates yet. Start one with "New debate".',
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
    approve: "approved", reject: "rejected", user: "You", result: "Final summary", standing: "Where they stand",
    boardOpen: "Open disagreements", boardLast: "Last objections before the final", boardAgreed: "Agreed points", boardNone: "No open disagreements.", stanceChanged: "changed position", more: "More",
    s_katiliyorum: "agrees", s_kismen: "partly", s_karsiyim: "disagrees",
    h_question: "Both agents reply", h_objection: "Why you object",
    dlFinal: "Download decision", dlAdr: "Download ADR", dlAll: "Download all", cpFinal: "Copy decision", cpAdr: "Copy ADR", cpAll: "Copy all", copyFailed: "Could not copy to the clipboard.", closeSure: "Are you sure?", deleteSure: "Delete permanently?", delete: "Delete", deleteAsk: "Delete this debate permanently? This cannot be undone.", h_constraint: "Shown to both agents every round",
    copy: "Copy", copied: "Copied", titlePaused: "Paused", titleDone: "Done",
    template: "Template", tpl_custom: "Custom", tpl_architecture: "Architectural Decision", tpl_critique: "Design Critique", tpl_tradeoff: "Trade-off",
    initialContext: "Initial context (optional)", contextLabel: "Context / seed brief",
    contextFilesLabel: "Referenced file paths (one per line)",
    initialConstraintsLabel: "Initial constraints (one per line)",
    contextFiles: "Referenced files",
    finalAgreed: "Agreed", finalDisagreements: "Disagreements", finalUserDecisions: "Decisions left to you",
    finalDecision: "Final Decision", finalDecisionPlaceholder: "Record your final decision after this debate...",
    decisionHint: "Come back later and note here whether it turned out right or wrong.",
    saveDecision: "Save decision", decisionSaved: "Saved", decisionCleared: "Decision note cleared",
    adrStatus: "Status", adrDate: "Date", adrContext: "Context", adrConstraints: "Constraints",
    adrProposals: "Options Considered (Blind Proposals)",
    adrRejected: "Final Proposal (Rejected)", adrProposedBy: "Proposed by", adrRejectedBy: "Rejected by", adrReason: "Reason",
    adrPropAgreed: "Proposed Agreed", adrPropDisagreements: "Proposed Disagreements",
    stanceStrip: "Stance progression",
    filterSearchPlaceholder: "Search messages...", filterAllAuthors: "All authors", filterAllKinds: "All types",
    filterAuthorLabel: "Filter by author", filterKindLabel: "Filter by type",
    moderatorKind: "Message type", moderatorMessage: "Moderator message",
    filterStanceAgree: "stance: agrees", filterStancePartly: "stance: partly", filterStanceDisagree: "stance: disagrees",
    filterClear: "Clear", filterEmpty: "No messages match the current filter.",
    seats: "Seats", seat1: "Seat 1", seat2: "Seat 2",
    seatHint: "Lowercase letters, digits, - or _ (e.g. codex)",
  },
};
const ALANLAR = ["proposal", "assumptions", "risks", "falsification"];
const VARSAYILAN_KOLTUKLAR = ["claude", "gemini"];
const SABLON_ANAHTARLARI = ["architecture", "critique", "tradeoff"];
const YOKLAMA_ACIK_MS = 2000;
const YOKLAMA_GIZLI_MS = 15000;
const DEGISMEDI = Symbol("degismedi");

class AgHatasi extends Error {}

function varsayilanDil(depo, tarayiciDili) {
  try {
    const kayitli = depo?.getItem("masa.dil");
    if (kayitli && kayitli in METIN) return kayitli;
  } catch { /* gizli pencere */ }
  const d = String(tarayiciDili || "").toLowerCase();
  return d.startsWith("tr") ? "tr" : "en";
}

let dil = varsayilanDil(
  typeof localStorage !== "undefined" ? localStorage : null,
  typeof navigator !== "undefined" ? navigator.language : "",
);
let secili = null, sonVeri = "", sonListe = "", hedef = null, son = null;
let surum = 0, aktifIstek = 0;
// Yalnızca yenilemenin koyduğu hata kendiliğinden silinir; düğme hataları kullanıcı görene kadar kalır.
let yenilemeHatasi = false;
const etaglar = new Map();
let yoklamaZamanlayici = null;
let kararNotuKirli = false, kararNotuTartismaId = null, kararNotuTemizlendi = false;
// Kaydedilmemiş karar notları: başka tartışmaya geçip dönünce yazılan kaybolmasın.
const kararTaslaklari = new Map();
let katlamaAsamasi = "", zincirId = null, isaretliId = null;
const filtre = { q: "", yazar: "", tur: "" };
const $ = (id) => document.getElementById(id);
const t = (k, dilKodu = dil) => (METIN[dilKodu] || METIN.en)[k] ?? k;

function el(etiket, sinif, metin) {
  const e = document.createElement(etiket);
  if (sinif) e.className = sinif;
  if (metin != null) e.textContent = metin;
  return e;
}

function yoklamaAraligi(gorunurluk) {
  return gorunurluk === "hidden" ? YOKLAMA_GIZLI_MS : YOKLAMA_ACIK_MS;
}

async function api(yol, govde, secenek = {}) {
  if (typeof window !== "undefined" && typeof window.__MASA_TRANSPORT__ === "function") {
    return await window.__MASA_TRANSPORT__(yol, govde, secenek);
  }
  const getMi = govde === undefined;
  const etagKullan = Boolean(getMi && secenek.etag);
  const depo = secenek.etagDepo || etaglar;
  let init;
  if (getMi) {
    const onceki = etagKullan ? depo.get(yol) : null;
    init = onceki ? { headers: { "If-None-Match": onceki } } : {};
  } else {
    init = {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(govde),
    };
  }
  let r;
  try {
    r = await fetch(yol, init);
  } catch (e) {
    throw new AgHatasi(e?.message || "Network error");
  }
  if (etagKullan && r.status === 304) {
    const yeniEtag = r.headers?.get?.("etag");
    if (yeniEtag) depo.set(yol, yeniEtag);
    return DEGISMEDI;
  }
  let veri;
  try {
    veri = await r.json();
  } catch {
    throw new Error(`HTTP ${r.status}`);
  }
  if (!r.ok) throw new Error(veri.error || String(r.status));
  if (etagKullan) {
    const yeniEtag = r.headers?.get?.("etag");
    if (yeniEtag) depo.set(yol, yeniEtag);
  }
  return veri;
}

// Sırası gelen ajan yazarken nabız göndermez (bekleme komutu çalışmıyor): ona 10 dk süre tanı.
function yas(zaman, simdi = Date.now()) {
  return zaman ? (simdi - Date.parse(zaman)) / 1000 : Infinity;
}

function bagli(bilgi, simdi = Date.now()) {
  return yas(bilgi?.heartbeat_at, simdi) < (bilgi?.action ? 600 : 45);
}

function koltuklar(d) {
  if (Array.isArray(d?.seats) && d.seats.length === 2 && d.seats.every((s) => typeof s === "string" && s.trim())) {
    return d.seats;
  }
  return VARSAYILAN_KOLTUKLAR;
}

function varsayilanKoltukMu(liste) {
  return Array.isArray(liste) && liste.length === 2
    && liste[0] === VARSAYILAN_KOLTUKLAR[0] && liste[1] === VARSAYILAN_KOLTUKLAR[1];
}

function kimlikSinifi(kim, koltukListe = VARSAYILAN_KOLTUKLAR) {
  const parcalar = [];
  if (kim) parcalar.push(kim);
  const idx = Array.isArray(koltukListe) ? koltukListe.indexOf(kim) : -1;
  if (idx >= 0) parcalar.push("koltuk-" + idx);
  return parcalar.join(" ");
}

// Ham heartbeat_at her ~7.5-15 sn değişir; görünür bağlantı durumu değişmedikçe DOM'u silme.
function veriImzasi(d, simdi = Date.now()) {
  const agents = {};
  for (const a of koltuklar(d)) {
    const bilgi = d.agents?.[a] || {};
    const { heartbeat_at, ...gorunur } = bilgi;
    agents[a] = { ...gorunur, connected: bagli(bilgi, simdi) };
  }
  return JSON.stringify({ ...d, agents });
}

function listeImzasi(liste) {
  return JSON.stringify(liste.map((d) => [d.id, d.topic, d.status, Boolean(d.paused), d.template || "", koltuklar(d)]));
}

function sablonEtiketi(sablon, dilKodu = dil) {
  if (!sablon || !SABLON_ANAHTARLARI.includes(sablon)) return "";
  return t("tpl_" + sablon, dilKodu);
}

function satirlariAyir(metin) {
  return String(metin ?? "")
    .split(/\r?\n/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function yeniTartismaYuk(formVeri) {
  const yuk = {
    topic: String(formVeri?.topic ?? ""),
    max_rounds: Number(formVeri?.max_rounds ?? 4),
    step_mode: Boolean(formVeri?.step_mode),
    template: String(formVeri?.template ?? "").trim(),
    context: String(formVeri?.context ?? "").trim(),
    context_files: satirlariAyir(formVeri?.context_files),
    constraints: satirlariAyir(formVeri?.constraints),
  };
  if (Array.isArray(formVeri?.seats)) {
    const temiz = formVeri.seats.map((s) => String(s ?? "").trim());
    if (temiz.some(Boolean)) yuk.seats = temiz;
  }
  return yuk;
}

function seciciEtiketi(d, dilKodu = dil) {
  const durumlar = [t("st_" + d.status, dilKodu)];
  if (d.paused) durumlar.push(t("paused", dilKodu));
  const koltuk = koltuklar(d);
  const koltukEki = varsayilanKoltukMu(koltuk) ? "" : ` [${koltuk[0]} vs ${koltuk[1]}]`;
  return `#${d.id} — ${d.topic.slice(0, 60)}${koltukEki} (${durumlar.join(", ")})`;
}

function sayfaBasligi(d, dilKodu = dil) {
  const temel = t("title", dilKodu);
  if (!d) return temel;
  if (d.status === "closed" || d.status === "unresolved") return `[${t("titleDone", dilKodu)}] ${temel}`;
  if (d.paused) return `[${t("titlePaused", dilKodu)}] ${temel}`;
  return temel;
}

function katilKomutu(id) {
  return `join debate ${id}`;
}

function yapiliFinalVarMi(g) {
  if (!g || typeof g !== "object") return false;
  return ["agreed", "disagreements", "user_decisions"].some((k) => Array.isArray(g[k]));
}

function sentezFinalMetni(g) {
  const bolumler = [];
  for (const [baslik, alan] of [
    ["Agreed", "agreed"],
    ["Disagreements", "disagreements"],
    ["User Decisions", "user_decisions"],
  ]) {
    const maddeler = Array.isArray(g?.[alan]) ? g[alan].filter(Boolean) : [];
    if (maddeler.length) {
      bolumler.push(`## ${baslik}\n${maddeler.map((m) => `- ${m}`).join("\n")}`);
    }
  }
  return bolumler.join("\n\n");
}

function finalAnlatisiVarMi(g) {
  const icerik = String(g?.content ?? "").trim();
  if (!icerik) return false;
  if (!yapiliFinalVarMi(g)) return true;
  return icerik !== sentezFinalMetni(g).trim();
}

function finalMetniBicimle(g, dilKodu = dil) {
  if (!g) return "";
  if (!yapiliFinalVarMi(g)) return String(g.content ?? "");
  const parcalar = [];
  if (finalAnlatisiVarMi(g)) parcalar.push(String(g.content).trim());
  for (const [alan, etiket] of [
    ["agreed", "finalAgreed"],
    ["disagreements", "finalDisagreements"],
    ["user_decisions", "finalUserDecisions"],
  ]) {
    const maddeler = Array.isArray(g[alan]) ? g[alan].filter(Boolean) : [];
    if (maddeler.length) {
      parcalar.push(`## ${t(etiket, dilKodu)}\n${maddeler.map((x) => `- ${x}`).join("\n")}`);
    }
  }
  return parcalar.join("\n\n");
}

function finalKopyaMetni(d, dilKodu = dil) {
  return finalMetniBicimle(aktifFinal(d)?.body, dilKodu);
}

function zamanBicimle(zaman, dilKodu = dil) {
  if (!zaman) return "";
  const tarih = new Date(zaman);
  if (Number.isNaN(tarih.getTime())) return "";
  const yerel = dilKodu === "tr" ? "tr-TR" : "en-US";
  return tarih.toLocaleString(yerel, {
    month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

async function panoyaKopyala(metin) {
  const yazi = String(metin ?? "");
  try {
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(yazi);
      return true;
    }
  } catch { /* yedek yola gec */ }
  try {
    if (typeof document !== "undefined" && document.body) {
      const alan = el("textarea");
      alan.value = yazi;
      alan.setAttribute("readonly", "");
      if (alan.style) {
        alan.style.position = "fixed";
        alan.style.opacity = "0";
        alan.style.pointerEvents = "none";
      }
      document.body.append(alan);
      if (typeof alan.select === "function") alan.select();
      const ok = typeof document.execCommand === "function" && document.execCommand("copy");
      if (typeof alan.remove === "function") alan.remove();
      return Boolean(ok);
    }
  } catch { /* yoksay */ }
  return false;
}

function kopyalaDugmesi(metinAl) {
  const b = el("button", "kucuk kopyala", t("copy"));
  b.type = "button";
  let zamanlayici = null;
  b.addEventListener("click", async () => {
    const yazi = typeof metinAl === "function" ? metinAl() : metinAl;
    const ok = await panoyaKopyala(yazi);
    if (!ok) return;
    b.textContent = t("copied");
    b.className = "kucuk kopyala kopyalandi";
    if (zamanlayici && typeof clearTimeout === "function") clearTimeout(zamanlayici);
    zamanlayici = setTimeout(() => {
      b.textContent = t("copy");
      b.className = "kucuk kopyala";
      zamanlayici = null;
    }, 1500);
  });
  return b;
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
  const govde = finalMetniBicimle(final.body, dilKodu);
  const koltuk = koltuklar(d);
  const koltukSatiri = varsayilanKoltukMu(koltuk) ? "" : `_${t("seats", dilKodu)}: ${koltuk.join(", ")}_\n\n`;
  let md = `# ${d.topic}\n\n${koltukSatiri}_${durum}_\n\n${govde}\n`;
  const kararNotu = String(d.decision_note ?? "").trim();
  if (kararNotu) {
    md += `\n## ${t("finalDecision", dilKodu)}\n\n${kararNotu}\n`;
  }
  return md;
}

function adrDosyaAdi(id) {
  return `debate-${id}-adr.md`;
}

function tarihKisa(zaman) {
  if (!zaman) return "";
  const m = /^(\d{4}-\d{2}-\d{2})/.exec(String(zaman));
  if (m) return m[1];
  const d = new Date(zaman);
  if (Number.isNaN(d.getTime())) return "";
  return d.toISOString().slice(0, 10);
}

function adrMarkdown(d, dilKodu = dil) {
  if (!d) return "";
  const bolumler = [];
  const koltuk = koltuklar(d);
  const tarih = tarihKisa(d.decision_at || d.created_at || d.messages?.at(-1)?.created_at) || new Date().toISOString().slice(0, 10);
  const meta = [
    `- **${t("adrStatus", dilKodu)}:** ${t("st_" + d.status, dilKodu)}`,
    `- **${t("adrDate", dilKodu)}:** ${tarih}`,
    `- **${t("seats", dilKodu)}:** ${koltuk.join(", ")}`,
  ];
  const sablon = sablonEtiketi(d.template, dilKodu);
  if (sablon) meta.push(`- **${t("template", dilKodu)}:** ${sablon}`);
  bolumler.push(`# ADR: ${d.topic}\n\n${meta.join("\n")}`);

  const baglam = String(d.context ?? "").trim();
  const dosyalar = Array.isArray(d.context_files) ? d.context_files.filter(Boolean) : [];
  if (baglam || dosyalar.length) {
    const parca = [`## ${t("adrContext", dilKodu)}`];
    if (baglam) parca.push(baglam);
    if (dosyalar.length) {
      parca.push(`### ${t("contextFiles", dilKodu)}\n${dosyalar.map((f) => `- \`${f}\``).join("\n")}`);
    }
    bolumler.push(parca.join("\n\n"));
  }

  const kisitlar = (d.messages || []).filter((m) => m.kind === "constraint" && m.body?.text);
  if (kisitlar.length) {
    bolumler.push(`## ${t("adrConstraints", dilKodu)}\n\n${kisitlar.map((m) => `- ${m.body.text}`).join("\n")}`);
  }

  const tumOneriler = (d.messages || []).filter((m) => m.kind === "proposal");
  const oneriHarita = Object.fromEntries(tumOneriler.map((m) => [m.from, m]));
  const oneriler = koltuk.map((a) => oneriHarita[a]).filter(Boolean);
  for (const o of tumOneriler) {
    if (!oneriler.includes(o)) oneriler.push(o);
  }
  if (oneriler.length) {
    const oneriParcalari = [`## ${t("adrProposals", dilKodu)}`];
    for (const o of oneriler) {
      const satirlar = [`### ${o.from}`];
      for (const alan of ALANLAR) {
        if (o.body?.[alan]) satirlar.push(`**${t(alan, dilKodu)}:** ${o.body[alan]}`);
      }
      oneriParcalari.push(satirlar.join("\n\n"));
    }
    bolumler.push(oneriParcalari.join("\n\n"));
  }

  const final = aktifFinal(d);
  if (final) {
    const g = final.body || {};
    const yanit = finalYaniti(d.messages, final);
    const red = yanit != null && !yanit.body?.approve;
    const seviye = red ? "###" : "##";
    if (red) {
      const gerekce = String(yanit.body?.note ?? "").trim();
      const satirlar = [
        `- **${t("adrProposedBy", dilKodu)}:** ${final.from} (#${final.id})`,
        `- **${t("adrRejectedBy", dilKodu)}:** ${yanit.from} (#${yanit.id})`,
      ];
      if (gerekce) satirlar.push(`- **${t("adrReason", dilKodu)}:** ${gerekce}`);
      bolumler.push(`## ${t("adrRejected", dilKodu)}\n\n${satirlar.join("\n")}`);
    }
    if (yapiliFinalVarMi(g)) {
      if (finalAnlatisiVarMi(g)) {
        bolumler.push(`${seviye} ${t("result", dilKodu)}\n\n${String(g.content).trim()}`);
      }
      for (const [alan, etiket] of [
        ["agreed", red ? "adrPropAgreed" : "finalAgreed"],
        ["disagreements", red ? "adrPropDisagreements" : "finalDisagreements"],
        ["user_decisions", "finalUserDecisions"],
      ]) {
        const maddeler = Array.isArray(g[alan]) ? g[alan].filter(Boolean) : [];
        if (maddeler.length) {
          bolumler.push(`${seviye} ${t(etiket, dilKodu)}\n\n${maddeler.map((x) => `- ${x}`).join("\n")}`);
        }
      }
    } else if (g.content) {
      bolumler.push(`${seviye} ${t("result", dilKodu)}\n\n${String(g.content).trim()}`);
    }
  }

  const kararNotu = String(d.decision_note ?? "").trim();
  if (kararNotu) {
    bolumler.push(`## ${t("finalDecision", dilKodu)}\n\n${kararNotu}`);
  }

  return bolumler.join("\n\n") + "\n";
}

function tutumGecmisi(mesajlar, koltukListe = VARSAYILAN_KOLTUKLAR) {
  const liste = Array.isArray(koltukListe) && koltukListe.length === 2 ? koltukListe : VARSAYILAN_KOLTUKLAR;
  const sonuc = {};
  for (const a of liste) sonuc[a] = [];
  for (const m of mesajlar || []) {
    if (m.kind === "argument" && m.body?.stance && Object.prototype.hasOwnProperty.call(sonuc, m.from)) {
      sonuc[m.from].push({ id: m.id, stance: m.body.stance });
    }
  }
  return sonuc;
}

// Aynı ajanın bir önceki argümanından farklı tutum: { mesajId: öncekiTutum }.
function tutumDegisimleri(mesajlar, koltukListe = VARSAYILAN_KOLTUKLAR) {
  const sonuc = {};
  for (const adimlar of Object.values(tutumGecmisi(mesajlar, koltukListe))) {
    adimlar.forEach((x, i) => {
      if (i > 0 && adimlar[i - 1].stance !== x.stance) sonuc[x.id] = adimlar[i - 1].stance;
    });
  }
  return sonuc;
}

// Açık: ajanın son argümanındaki itirazlar (eskileri geri çekilmiş olabilir);
// karşı taraf sonradan "katılıyor" dediyse kabul edilmiş sayılır.
// Uzlaşılan: tüm argümanlardaki katılımlar, yeniden eskiye; ajanın hâlâ itiraz ettiği madde sayılmaz.
// shortcut: maddeler yalnızca birebir aynı metinse birleşir, yetersiz kalırsa şemaya claim_id eklenir.
function panoMaddeleri(mesajlar, koltukListe = VARSAYILAN_KOLTUKLAR) {
  const sade = (x) => String(x).trim().toLowerCase();
  const argumanlar = (mesajlar || []).filter((m) => m.kind === "argument" && koltukListe.includes(m.from));
  const sonlar = koltukListe.map((a) => argumanlar.findLast((x) => x.from === a));
  const acik = koltukListe.flatMap((a, i) => {
    const m = sonlar[i], karsi = sonlar[1 - i];
    if (m && karsi?.id > m.id && karsi.body?.stance === "katiliyorum") return [];
    return (m?.body?.disagrees || []).map((metin) => ({ ajan: a, id: m.id, metin }));
  });
  const gorulen = new Set(acik.map((x) => `${x.ajan}:${sade(x.metin)}`));
  const uzlasilan = [];
  for (const m of [...argumanlar].reverse()) {
    for (const metin of m.body?.agrees || []) {
      const anahtar = `${m.from}:${sade(metin)}`;
      if (gorulen.has(anahtar)) continue;
      gorulen.add(anahtar);
      uzlasilan.push({ ajan: m.from, id: m.id, metin });
    }
  }
  return { acik, uzlasilan };
}

// Yanıtlanan mesajdan geriye, zincirin başına kadar.
function yanitZinciri(mesajlar, id) {
  const harita = new Map((mesajlar || []).map((m) => [m.id, m]));
  const zincir = new Set();
  for (let m = harita.get(id); m && !zincir.has(m.id); m = harita.get(m.reply_to)) zincir.add(m.id);
  return zincir;
}

function mesajAramaMetni(m) {
  const g = m?.body || {};
  const parcalar = [m?.from || "", `#${m?.id ?? ""}`, g.content || "", g.text || "", g.note || ""];
  for (const alan of ["agrees", "disagrees", "agreed", "disagreements", "user_decisions"]) {
    if (Array.isArray(g[alan])) parcalar.push(...g[alan]);
  }
  if (Array.isArray(g.sources)) {
    for (const k of g.sources) parcalar.push(k?.ref || "", k?.note || "");
  }
  return parcalar.join(" ").toLowerCase();
}

function mesajEslesir(m, f) {
  if (!f) return true;
  if (f.yazar && m.from !== f.yazar) return false;
  if (f.tur) {
    if (f.tur.startsWith("stance:")) {
      if (m.body?.stance !== f.tur.slice(7)) return false;
    } else if (m.kind !== f.tur) {
      return false;
    }
  }
  const aranan = String(f.q ?? "").trim().toLowerCase();
  if (aranan && !mesajAramaMetni(m).includes(aranan)) return false;
  return true;
}

function akisFiltrele(mesajlar, f) {
  return (mesajlar || []).filter((m) => mesajEslesir(m, f));
}

function dilUygula() {
  document.documentElement.lang = dil;
  document.querySelectorAll("[data-t]").forEach((e) => { e.textContent = t(e.dataset.t); });
  $("secici").setAttribute("aria-label", t("debateSelect"));
  $("dil").textContent = dil === "tr" ? "EN" : "TR";
  if ($("kararNotu")) $("kararNotu").placeholder = t("finalDecisionPlaceholder");
  if ($("filtreAra")) {
    $("filtreAra").placeholder = t("filterSearchPlaceholder");
    $("filtreAra").setAttribute("aria-label", t("filterSearchPlaceholder"));
  }
  if ($("filtreYazar")) {
    $("filtreYazar").setAttribute("aria-label", t("filterAuthorLabel"));
    filtreYazarGuncelle($("filtreYazar"), koltuklar(son));
  }
  if ($("filtreTur")) $("filtreTur").setAttribute("aria-label", t("filterKindLabel"));
  if ($("mesaj")) $("mesaj").setAttribute("aria-label", t("moderatorMessage"));
  if ($("moderatorTur")) $("moderatorTur").setAttribute("aria-label", t("moderatorKind"));
  if ($("koltuk1")) $("koltuk1").title = t("seatHint");
  if ($("koltuk2")) $("koltuk2").title = t("seatHint");
  document.title = sayfaBasligi(son);
  sonVeri = "";
  sonListe = "";
  etaglar.clear();
  hedefCiz();
}

async function listeYenile(buSurum) {
  const liste = await api("/api/debates", undefined, { etag: Boolean(sonListe) });
  if (buSurum !== surum) return false;
  if (liste === DEGISMEDI) return true;
  const s = $("secici");
  const imza = listeImzasi(liste);
  if (imza !== sonListe) {
    sonListe = imza;
    s.replaceChildren(...liste.map((d) => {
      const o = el("option", null, seciciEtiketi(d));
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
    kararNotuKirli = false;
    kararNotuTartismaId = null;
    kararNotuTemizlendi = false;
    geciciDurumuSifirla();
    hedefCiz();
  }
  const hedefDeger = secili == null ? "" : String(secili);
  if (s.value !== hedefDeger) s.value = hedefDeger;
  $("bos").hidden = liste.length > 0;
  $("adimIpucu").hidden = liste.length > 0;
  if (!liste.length) {
    $("tartisma").hidden = true;
    $("moderator").hidden = true;
    document.title = sayfaBasligi(null);
  }
  return true;
}

// Markdown alt kümesi: ## başlık, - madde, 1. numaralı liste, ``` kod bloğu, **kalın**, `kod`.
// DOM düğümü üretir, HTML yorumlamaz.
// shortcut: iç içe liste, tablo ve bağlantı düz metin kalır; ajanlar bunları sık kullanırsa genişlet.
function satirIci(e, metin) {
  for (const p of String(metin ?? "").split(/(\*\*[^*]+\*\*|`[^`]+`)/)) {
    if (/^\*\*[^*]+\*\*$/.test(p)) e.append(el("strong", null, p.slice(2, -2)));
    else if (/^`[^`]+`$/.test(p)) e.append(el("code", null, p.slice(1, -1)));
    else if (p) e.append(p);
  }
  return e;
}

function metinCiz(metin) {
  const kutu = el("div", "govde");
  let ul = null, ol = null, paragraf = null, kodSatirlari = null;
  const kodKapat = () => {
    if (kodSatirlari === null) return;
    const pre = el("pre");
    pre.append(el("code", null, kodSatirlari.join("\n")));
    kutu.append(pre);
    kodSatirlari = null;
  };
  for (const satir of String(metin ?? "").split("\n")) {
    if (kodSatirlari !== null) {
      if (/^\s*```\s*$/.test(satir)) { kodKapat(); continue; }
      kodSatirlari.push(satir);
      continue;
    }
    if (/^\s*```[^`]*$/.test(satir)) {
      ul = null; ol = null; paragraf = null;
      kodSatirlari = [];
      continue;
    }
    const b = /^#{1,6}\s+(.+)$/.exec(satir);
    const m = /^\s*[-*]\s+(.+)$/.exec(satir);
    const om = /^\s*\d+\.\s+(.+)$/.exec(satir);
    if (m) {
      ol = null; paragraf = null;
      if (!ul) kutu.append(ul = el("ul"));
      ul.append(satirIci(el("li"), m[1]));
      continue;
    }
    if (om) {
      ul = null; paragraf = null;
      if (!ol) kutu.append(ol = el("ol"));
      ol.append(satirIci(el("li"), om[1]));
      continue;
    }
    ul = null; ol = null;
    if (b) { kutu.append(satirIci(el("h4"), b[1])); paragraf = null; }
    else if (!satir.trim()) paragraf = null;
    else {
      if (paragraf) paragraf.append("\n"); else kutu.append(paragraf = el("p"));
      satirIci(paragraf, satir);
    }
  }
  kodKapat();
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

function tutumRozet(s) { return el("span", "rozet tutum-" + s, t("s_" + s)); }

function panoCiz(mesajlar, dilKodu = dil, koltukListe = VARSAYILAN_KOLTUKLAR, finalVar = false) {
  const { acik, uzlasilan } = panoMaddeleri(mesajlar, koltukListe);
  const liste = (maddeler) => {
    const ul = el("ul");
    for (const x of maddeler) {
      const li = satirIci(el("li"), x.metin);
      const a = el("a", "soluk", `#${x.id}`);
      a.href = "#m" + x.id;
      li.append(" — ", el("strong", `ajan-${x.ajan} ${kimlikSinifi(x.ajan, koltukListe)}`, x.ajan), " ", a);
      ul.append(li);
    }
    return ul;
  };
  const acikKutu = el("div", "final-bolum final-disagreements");
  acikKutu.append(
    el("h4", null, `${t(finalVar ? "boardLast" : "boardOpen", dilKodu)} (${acik.length})`),
    acik.length ? liste(acik) : el("p", "soluk", t("boardNone", dilKodu)),
  );
  if (!uzlasilan.length) return [acikKutu];
  const uzlasilanKutu = el("details", "final-bolum final-agreed");
  uzlasilanKutu.append(el("summary", null, `${t("boardAgreed", dilKodu)} (${uzlasilan.length})`), liste(uzlasilan));
  return [acikKutu, uzlasilanKutu];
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

// kararOnce: biten tartışmada kullanıcının kararları en üstte, uzlaşılanlar katlı.
function yapiliFinalCiz(g, dilKodu = dil, kararOnce = false) {
  const sarici = el("div", "yapili-final");
  const anlati = finalAnlatisiVarMi(g) ? metinCiz(g.content) : null;
  if (anlati && !kararOnce) sarici.append(anlati);
  const bolumler = [
    ["agreed", "finalAgreed", "final-agreed"],
    ["disagreements", "finalDisagreements", "final-disagreements"],
    ["user_decisions", "finalUserDecisions", "final-user-decisions"],
  ];
  if (kararOnce) bolumler.reverse();
  for (const [alan, etiket, sinif] of bolumler) {
    if (anlati && kararOnce && alan === "agreed") sarici.append(anlati);
    const maddeler = Array.isArray(g[alan]) ? g[alan].filter(Boolean) : [];
    if (!maddeler.length) continue;
    const katli = kararOnce && alan === "agreed";
    const kutu = el(katli ? "details" : "div", "final-bolum " + sinif);
    kutu.append(katli ? el("summary", null, `${t(etiket, dilKodu)} (${maddeler.length})`) : el("h4", null, t(etiket, dilKodu)));
    const ul = el("ul");
    for (const madde of maddeler) ul.append(satirIci(el("li"), madde));
    kutu.append(ul);
    sarici.append(kutu);
  }
  return sarici;
}

function tutumSeritCiz(mesajlar, dilKodu = dil, koltukListe = VARSAYILAN_KOLTUKLAR) {
  const liste = Array.isArray(koltukListe) && koltukListe.length === 2 ? koltukListe : VARSAYILAN_KOLTUKLAR;
  const gecmis = tutumGecmisi(mesajlar, liste);
  const satirlar = [];
  for (const a of liste) {
    const adimlar = gecmis[a];
    if (!adimlar?.length) continue;
    const satir = el("div", "tutum-satir");
    satir.append(el("strong", `ajan-${a} ${kimlikSinifi(a, liste)}`, a));
    adimlar.forEach((x, idx) => {
      if (idx > 0) satir.append(el("span", "soluk ok", "→"));
      const link = el("a", "rozet tutum-" + x.stance, t("s_" + x.stance, dilKodu));
      link.href = "#m" + x.id;
      satir.append(link);
    });
    satirlar.push(satir);
  }
  return satirlar;
}

function ajanlariCiz(d, aktif, dilKodu = dil) {
  const koltuk = koltuklar(d);
  return koltuk.map((a) => {
    const bilgi = d.agents?.[a] || {};
    const kutu = el("div", `ajan ajan-${a} ${kimlikSinifi(a, koltuk)}`);
    kutu.append(el("strong", null, a));
    const parcalar = [];
    if (d.pending?.[a]?.length) parcalar.push(t("mustReply", dilKodu));
    else if (bilgi.action) parcalar.push(t("turn", dilKodu));
    if (aktif) parcalar.push(bagli(bilgi) ? t("waiting", dilKodu) : t("offline", dilKodu));
    kutu.append(el("span", "soluk", parcalar.join(" · ")));
    return kutu;
  });
}

function karsilastirmaCiz(d, aktif, dilKodu = dil) {
  const koltuk = koltuklar(d);
  const oneriler = Object.fromEntries((d.messages || []).filter((m) => m.kind === "proposal").map((m) => [m.from, m]));
  if (!Object.keys(oneriler).length) {
    return el("p", "soluk", t("notYet", dilKodu));
  }
  const tablo = el("div", "tablo");
  tablo.append(
    el("div", "hucre bas"),
    ...koltuk.map((a) => el("div", `hucre bas ajan-${a} ${kimlikSinifi(a, koltuk)}`, a)),
  );
  for (const alan of ALANLAR) {
    tablo.append(el("div", "hucre alan", t(alan, dilKodu)));
    for (const [idx, a] of koltuk.entries()) {
      const h = el("div", `hucre koltuk-${idx}`);
      if (alan === ALANLAR[0] && oneriler[a]) h.id = "m" + oneriler[a].id;
      h.append(metinCiz(oneriler[a]?.body?.[alan] ?? "…"));
      h.dataset.ajan = a;
      tablo.append(h);
    }
  }
  tablo.append(el("div", "hucre alan"));
  for (const [idx, a] of koltuk.entries()) {
    const h = el("div", `hucre koltuk-${idx}`);
    h.dataset.ajan = a;
    if (oneriler[a]) {
      const kaynak = kaynakBileseni(oneriler[a].body);
      h.append(kaynak.rozet);
      if (aktif) h.append(itirazDugmesi(oneriler[a]));
      if (kaynak.liste) h.append(kaynak.liste);
    }
    tablo.append(h);
  }
  return tablo;
}

function filtreYazarGuncelle(seciciEl, koltukListe = VARSAYILAN_KOLTUKLAR, dilKodu = dil) {
  if (!seciciEl) return "";
  const liste = Array.isArray(koltukListe) && koltukListe.length === 2 ? koltukListe : VARSAYILAN_KOLTUKLAR;
  const gecerli = ["", ...liste, "user"];
  if (!gecerli.includes(filtre.yazar)) filtre.yazar = "";
  const secenekler = [];
  const tum = el("option", null, t("filterAllAuthors", dilKodu));
  tum.value = "";
  secenekler.push(tum);
  for (const a of liste) {
    const o = el("option", null, a.charAt(0).toUpperCase() + a.slice(1));
    o.value = a;
    secenekler.push(o);
  }
  const sen = el("option", null, t("user", dilKodu));
  sen.value = "user";
  secenekler.push(sen);
  seciciEl.replaceChildren(...secenekler);
  seciciEl.value = filtre.yazar;
  return filtre.yazar;
}

function filtreSifirla() {
  filtre.q = "";
  filtre.yazar = "";
  filtre.tur = "";
  if ($("filtreAra")) $("filtreAra").value = "";
  if ($("filtreYazar")) $("filtreYazar").value = "";
  if ($("filtreTur")) $("filtreTur").value = "";
}

function akisCiz(d) {
  if (!d) return;
  const aktif = !["closed", "unresolved"].includes(d.status);
  const final = aktifFinal(d);
  const tumAkis = d.messages.filter((m) => m.kind !== "proposal" && m.kind !== "constraint" && m !== final);
  const filtreAktif = Boolean(filtre.q.trim() || filtre.yazar || filtre.tur);
  const gosterilen = filtreAktif ? akisFiltrele(tumAkis, filtre) : tumAkis;
  if ($("filtreSayac")) {
    $("filtreSayac").textContent = filtreAktif ? `${gosterilen.length} / ${tumAkis.length}` : "";
  }
  if ($("filtreTemizle")) {
    $("filtreTemizle").hidden = !filtreAktif;
  }
  if (filtreAktif && !gosterilen.length) {
    $("akis").replaceChildren(el("li", "soluk filtre-bos", t("filterEmpty")));
    return;
  }
  const koltuk = koltuklar(d);
  const degisim = tutumDegisimleri(d.messages, koltuk);
  $("akis").replaceChildren(...gosterilen.map((m) => mesajCiz(m, aktif, { koltuklar: koltuk, oncekiTutum: degisim[m.id] })));
  zincirCiz();
}

// Tek vurgu kaynağı: ya bir yanıt zinciri ya da bağlantıyla gidilen tek mesaj.
function vurgula(zincir, isaretli) {
  zincirId = zincir;
  isaretliId = isaretli;
  zincirCiz();
}

function zincirCiz() {
  const idler = zincirId == null ? new Set([isaretliId]) : yanitZinciri(son?.messages, zincirId);
  document.querySelectorAll(".mesaj, .hucre[id]").forEach((e) => {
    e.classList.toggle("zincir", idler.has(Number(e.id.slice(1))));
  });
}

// Mesaj filtrede gizliyse filtreyi, katlı bölümdeyse bölümü açar.
function mesajaGit(id) {
  if (!document.getElementById("m" + id)) {
    filtreSifirla();
    akisCiz(son);
  }
  const hedefEl = document.getElementById("m" + id);
  if (!hedefEl) return;
  const katli = hedefEl.closest("details");
  if (katli) katli.open = true;
  hedefEl.scrollIntoView({ block: "start" });
}

function ciz(d) {
  $("tartisma").hidden = false;
  document.title = sayfaBasligi(d);
  const koltuk = koltuklar(d);
  const aktif = !["closed", "unresolved"].includes(d.status);
  const bitti = d.status === "closed" || d.status === "unresolved";
  const final = aktifFinal(d);
  $("baslikKonu").textContent = d.topic;
  const rozet = $("durumRozet");
  rozet.textContent = t("st_" + d.status) + (d.paused ? ` · ${t("paused")}` : "");
  rozet.className = "rozet durum-" + d.status;
  const sablonMetni = sablonEtiketi(d.template);
  $("sablonRozet").hidden = !sablonMetni;
  $("sablonRozet").textContent = sablonMetni;
  const tur = Math.max(...koltuk.map((a) => d.agents?.[a]?.round ?? 0));
  $("turBilgi").textContent = d.status === "blind" || !aktif ? "" : `${t("round")} ${Math.min(tur, d.max_rounds)} / ${d.max_rounds}`;
  $("duraklat").hidden = !aktif || !!d.paused;
  $("devam").hidden = !aktif || !d.paused;
  $("kapat").hidden = !aktif;
  $("moderator").hidden = !aktif;
  $("indirKarar").hidden = !final;
  $("sil").hidden = aktif;

  const katil = $("katil");
  katil.hidden = !aktif || koltuk.every((a) => bagli(d.agents?.[a]));
  const komut = katilKomutu(d.id);
  katil.replaceChildren(
    el("span", null, `${t("joinHint")} "${komut}"`),
    kopyalaDugmesi(() => komut),
  );
  $("ajanlar").replaceChildren(...ajanlariCiz(d, aktif));

  // Başlangıç bağlamı ve referans dosyalar
  const baglamMetni = String(d.context ?? "").trim();
  const baglamDosyalar = Array.isArray(d.context_files) ? d.context_files.filter(Boolean) : [];
  const baglamKutu = $("baglamKutu");
  if (baglamMetni || baglamDosyalar.length) {
    baglamKutu.hidden = false;
    const cocuklar = [];
    if (baglamMetni) {
      cocuklar.push(el("h4", null, t("adrContext")), metinCiz(baglamMetni));
    }
    if (baglamDosyalar.length) {
      cocuklar.push(el("h4", null, t("contextFiles")));
      const ul = el("ul", "dosya-liste");
      for (const dosya of baglamDosyalar) {
        const li = el("li");
        li.append(el("code", null, dosya));
        ul.append(li);
      }
      cocuklar.push(ul);
    }
    baglamKutu.replaceChildren(...cocuklar);
  } else {
    baglamKutu.hidden = true;
    baglamKutu.replaceChildren();
  }

  const kisitlar = d.messages.filter((m) => m.kind === "constraint");
  $("kisitlar").replaceChildren(...kisitlar.map((m) => el("li", null, `${t("constraint")}: ${m.body.text}`)));

  $("sonucBolum").hidden = !final;
  $("sonuc").replaceChildren(...(final ? [mesajCiz(final, aktif, { kopyalaMetni: finalKopyaMetni(d), koltuklar: koltuk, kararOnce: bitti })] : []));

  // Moderatör "Nihai Karar" bölümü: yalnızca bitmiş tartışmalarda; yazarken kullanıcının girdisini ezme.
  $("kararNotuBolum").hidden = !bitti;
  if (bitti) {
    const alan = $("kararNotu");
    if (kararNotuTartismaId !== d.id) {
      kararNotuTartismaId = d.id;
      kararNotuKirli = kararTaslaklari.has(d.id);
      kararNotuTemizlendi = false;
      alan.value = kararTaslaklari.get(d.id) ?? (d.decision_note || "");
    } else if (!kararNotuKirli && document.activeElement !== alan) {
      alan.value = d.decision_note || "";
    }
    const bilgi = $("kararNotuBilgi");
    if (d.decision_at) {
      kararNotuTemizlendi = false;
      bilgi.textContent = `${t("decisionSaved")}: ${zamanBicimle(d.decision_at)}`;
    } else if (kararNotuTemizlendi) {
      bilgi.textContent = t("decisionCleared");
    } else if (!kararNotuKirli) {
      bilgi.textContent = "";
    }
  }

  const argumanVar = d.messages.some((m) => m.kind === "argument");
  $("durusBolum").hidden = !argumanVar;
  $("durus").replaceChildren(...panoCiz(d.messages, dil, koltuk, Boolean(final)));

  // Yalnızca aşama değişince katla ya da aç: kullanıcının kendi tercihi yenilemede ezilmesin.
  const finalOzeti = Boolean(final && yapiliFinalVarMi(final.body));
  const asama = `${d.id}:${argumanVar}:${finalOzeti}`;
  if (asama !== katlamaAsamasi) {
    katlamaAsamasi = asama;
    $("onerilerBolum").open = !argumanVar;
    $("durusBolum").open = !finalOzeti;
  }

  // Kör öneriler yan yana, alan alan.
  $("karsilastirma").replaceChildren(karsilastirmaCiz(d, aktif));

  // Tutum çizelgesi şeridi
  const seritSatirlari = tutumSeritCiz(d.messages, dil, koltuk);
  $("tutumSerit").hidden = !seritSatirlari.length;
  $("tutumSerit").replaceChildren(...seritSatirlari);

  filtreYazarGuncelle($("filtreYazar"), koltuk);
  akisCiz(d);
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

function mesajCiz(m, aktif, secenek = {}) {
  const koltukListe = secenek.koltuklar || VARSAYILAN_KOLTUKLAR;
  const li = el("li", `mesaj mesaj-${m.from} ${kimlikSinifi(m.from, koltukListe)}`);
  li.id = "m" + m.id;
  const ust = el("div", "satir");
  ust.append(el("strong", null, m.from === "user" ? t("user") : m.from), el("span", "soluk", `#${m.id} · ${t("k_" + m.kind)}`));
  const g = m.body;
  if (secenek.oncekiTutum) {
    li.className += " tutum-degisti";
    ust.append(tutumRozet(secenek.oncekiTutum), el("span", "soluk", "→"));
  }
  if (g.stance) ust.append(tutumRozet(g.stance));
  if (secenek.oncekiTutum) ust.append(el("span", "degisim", t("stanceChanged")));
  if (m.kind === "final_response") ust.append(el("span", "rozet", g.approve ? t("approve") : t("reject")));
  if (m.reply_to) {
    const a = el("a", "soluk", `↩ #${m.reply_to}`);
    a.href = "#m" + m.reply_to;
    a.dataset.zincir = String(m.id);
    ust.append(a);
  }
  const kaynak = m.kind === "argument" ? kaynakBileseni(g) : null;
  if (kaynak) ust.append(kaynak.rozet);
  ust.append(el("span", "bosluk"));
  const zamanMetni = zamanBicimle(m.created_at);
  if (zamanMetni) {
    const z = el("time", "soluk zaman", zamanMetni);
    z.setAttribute("datetime", String(m.created_at));
    z.setAttribute("title", new Date(m.created_at).toLocaleString(dil === "tr" ? "tr-TR" : "en-US"));
    ust.append(z);
  }
  if (secenek.kopyalaMetni) ust.append(kopyalaDugmesi(() => secenek.kopyalaMetni));
  if (aktif && m.from !== "user") ust.append(itirazDugmesi(m));
  li.append(ust);
  if (kaynak?.liste) li.append(kaynak.liste);
  if (m.kind === "final" && yapiliFinalVarMi(g)) {
    li.append(yapiliFinalCiz(g, dil, secenek.kararOnce));
  } else {
    li.append(metinCiz(g.content ?? g.text ?? g.note ?? ""), ...maddelerCiz(g));
  }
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
      document.title = sayfaBasligi(null);
      if (yenilemeHatasi) { $("hata").textContent = ""; yenilemeHatasi = false; }
      return;
    }
    const istenen = secili;
    const d = await api(`/api/debates/${istenen}`, undefined, { etag: Boolean(sonVeri) });
    if (buSurum !== surum || istenen !== secili) return; // bu sırada başka tartışma seçildi: geç gelen cevabı at
    if (d === DEGISMEDI) {
      if (son) {
        const imza = veriImzasi(son);
        if (imza !== sonVeri) { sonVeri = imza; ciz(son); }
      }
      $("baglanti").hidden = true;
      if (yenilemeHatasi) { $("hata").textContent = ""; yenilemeHatasi = false; }
      return;
    }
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

function panelMi() {
  return typeof window !== "undefined" && typeof window.__MASA_TRANSPORT__ === "function";
}

// data-t de değişir: dil değişince etiket doğru kalır.
function etiketle(dugme, anahtar) {
  dugme.dataset.t = anahtar;
  dugme.textContent = t(anahtar);
}

// MCP App sandbox'ı confirm() penceresini engeller: düğme aynı tartışma için ikinci tıklamada onaylar.
function panelOnayi(dugme, did, soru) {
  if (dugme.onay?.did === did) {
    if (Date.now() - dugme.onay.an < 500) return false; // çift tıklama onay sayılmaz
    dugme.onay.sifirla();
    return true;
  }
  dugme.onay?.sifirla();
  const asil = dugme.dataset.t;
  const zamanlayici = setTimeout(() => dugme.onay?.sifirla(), 4000);
  const sifirla = () => {
    clearTimeout(zamanlayici);
    dugme.onay = null;
    etiketle(dugme, asil);
  };
  dugme.onay = { did, an: Date.now(), sifirla };
  dugme.setAttribute("aria-live", "polite");
  etiketle(dugme, soru);
  return false;
}

function onaylariSifirla() {
  if (typeof document === "undefined") return;
  for (const id of ["kapat", "sil"]) $(id)?.onay?.sifirla();
}

function geciciDurumuSifirla() {
  zincirId = isaretliId = null;
  onaylariSifirla();
  if (typeof document !== "undefined" && typeof document.querySelectorAll === "function") zincirCiz();
}

// Sandbox indirmeyi de engelleyebilir: panelde dosya yerine metin panoya gider.
async function disaAktar(dugme, ad, metin, tur) {
  if (!panelMi()) return indir(ad, metin, tur);
  $("hata").textContent = "";
  if (!await panoyaKopyala(metin)) {
    $("hata").textContent = t("copyFailed");
    return;
  }
  dugme.textContent = t("copied");
  if (dugme._kopyaZamanlayici && typeof clearTimeout === "function") {
    clearTimeout(dugme._kopyaZamanlayici);
  }
  dugme._kopyaZamanlayici = setTimeout(() => {
    dugme._kopyaZamanlayici = null;
    dugme.textContent = t(dugme.dataset.t);
  }, 1500);
}

function indir(ad, metin, tur) {
  const url = URL.createObjectURL(new Blob([metin], { type: tur }));
  const a = el("a");
  a.href = url;
  a.download = ad;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function secDebate(id) {
  const num = Number(id);
  if (!Number.isFinite(num) || num <= 0) return;
  secili = num;
  son = null;
  sonVeri = "";
  etaglar.clear();
  hedef = null;
  kararNotuKirli = false;
  kararNotuTartismaId = null;
  kararNotuTemizlendi = false;
  geciciDurumuSifirla();
  if (typeof document !== "undefined") {
    filtreSifirla();
    if ($("hedef")) hedefCiz();
    if ($("secici")) $("secici").value = String(num);
    yenile();
  }
}

function baslat() {
  if (typeof window !== "undefined") {
    window.__MASA_APP__ = { secDebate };
    if (window.__MASA_INITIAL_DEBATE__ != null) {
      const baslangic = Number(window.__MASA_INITIAL_DEBATE__);
      if (Number.isFinite(baslangic) && baslangic > 0) secili = baslangic;
    }
  }
  $("dil").addEventListener("click", () => {
    dil = dil === "tr" ? "en" : "tr";
    try { localStorage.setItem("masa.dil", dil); } catch { /* yoksay */ }
    dilUygula();
    yenile();
  });
  $("yeniAc").addEventListener("click", () => { $("yeniForm").hidden = !$("yeniForm").hidden; $("konu").focus(); });
  $("secici").addEventListener("change", (e) => {
    secDebate(e.target.value);
  });
  $("yeniForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const dugme = $("yeniForm").querySelector('button[type="submit"]');
    await kilitle(dugme, async () => {
      $("hata").textContent = "";
      try {
        const yuk = yeniTartismaYuk({
          topic: $("konu").value,
          max_rounds: Number($("tur").value),
          step_mode: $("adim").checked,
          seats: [$("koltuk1").value, $("koltuk2").value],
          template: $("sablon").value,
          context: $("baglam").value,
          context_files: $("baglamDosyalar").value,
          constraints: $("baslangicKisitlar").value,
        });
        const r = await api("/api/debates", yuk);
        secili = r.id;
        son = null;
        sonVeri = "";
        sonListe = "";
        etaglar.clear();
        hedef = null;
        kararNotuKirli = false;
        kararNotuTartismaId = null;
        kararNotuTemizlendi = false;
        geciciDurumuSifirla();
        filtreSifirla();
        hedefCiz();
        $("konu").value = "";
        $("koltuk1").value = VARSAYILAN_KOLTUKLAR[0];
        $("koltuk2").value = VARSAYILAN_KOLTUKLAR[1];
        $("sablon").value = "";
        $("baglam").value = "";
        $("baglamDosyalar").value = "";
        $("baslangicKisitlar").value = "";
        $("baglamDetay").open = false;
        $("yeniForm").hidden = true;
        yenile();
      } catch (err) { $("hata").textContent = err.message; }
    });
  });
  $("kararNotu").addEventListener("input", (e) => {
    kararNotuKirli = true;
    kararNotuTemizlendi = false;
    if (kararNotuTartismaId != null) kararTaslaklari.set(kararNotuTartismaId, e.target.value);
  });
  $("kararNotu").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("kararNotuForm").requestSubmit();
  });
  $("kararNotuForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!son) return;
    const dugme = $("kararNotuKaydet");
    await kilitle(dugme, async () => {
      if (!son) return;
      const did = son.id;
      $("hata").textContent = "";
      try {
        const r = await api(`/api/debates/${did}/decision`, { note: $("kararNotu").value });
        kararTaslaklari.delete(did);
        etaglar.delete(`/api/debates/${did}`);
        if (son?.id !== did) return; // kayıt sürerken başka tartışmaya geçildi: onun notunu ezme
        kararNotuKirli = false;
        kararNotuTartismaId = did;
        kararNotuTemizlendi = !r.decision_at;
        $("kararNotu").value = r.decision_note || "";
        $("kararNotuBilgi").textContent = r.decision_at
          ? `${t("decisionSaved")}: ${zamanBicimle(r.decision_at)}`
          : t("decisionCleared");
        yenile();
      } catch (err) { $("hata").textContent = err.message; }
    });
  });
  $("filtreAra").addEventListener("input", (e) => { filtre.q = e.target.value; akisCiz(son); });
  $("filtreYazar").addEventListener("change", (e) => { filtre.yazar = e.target.value; akisCiz(son); });
  $("filtreTur").addEventListener("change", (e) => { filtre.tur = e.target.value; akisCiz(son); });
  $("filtreTemizle").addEventListener("click", () => { filtreSifirla(); akisCiz(son); });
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
  $("menu").addEventListener("toggle", () => {
    if (!$("menu").open) $("sil")?.onay?.sifirla();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if ($("menu").open) {
      $("menu").open = false;
      $("sil")?.onay?.sifirla();
      $("menu").querySelector("summary").focus();
      return;
    }
    onaylariSifirla();
    if (hedef) {
      hedef = null;
      hedefCiz();
    }
    vurgula(null, null);
  });
  document.addEventListener("click", (e) => {
    if (!$("menu").contains(e.target)) $("menu").open = false;
    const a = e.target.closest?.('a[href^="#m"]');
    if (!a) return;
    e.preventDefault();
    const hedefId = Number(a.getAttribute("href").slice(2));
    mesajaGit(hedefId);
    if (a.dataset.zincir) vurgula(Number(a.dataset.zincir), null);
    else vurgula(null, hedefId);
  });
  for (const [id, eylem] of [["duraklat", "pause"], ["devam", "resume"], ["kapat", "close"]]) {
    $(id).addEventListener("click", async () => {
      const dugme = $(id);
      if (!son || dugme.disabled) return;
      const did = son.id;
      if (eylem === "close" && !(panelMi() ? panelOnayi(dugme, did, "closeSure") : confirm(t("closeAsk")))) return;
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
    disaAktar($("indirKarar"), kararDosyaAdi(son.id, dil), md, "text/markdown");
  });
  $("indirAdr").addEventListener("click", () => {
    if (!son) return;
    const md = adrMarkdown(son, dil);
    if (!md) return;
    disaAktar($("indirAdr"), adrDosyaAdi(son.id), md, "text/markdown");
  });
  $("indirTum").addEventListener("click", () => {
    if (!son) return;
    disaAktar($("indirTum"), `debate-${son.id}.json`, JSON.stringify(son, null, 2), "application/json");
  });
  $("sil").addEventListener("click", async () => {
    const dugme = $("sil");
    // Ekranda görünen tartışma silinir (son), seçicideki değil.
    if (!son || dugme.disabled) return;
    const { id, topic } = son;
    const onay = panelMi()
      ? panelOnayi(dugme, id, "deleteSure")
      : confirm(`#${id} · ${topic.slice(0, 80)}\n\n${t("deleteAsk")}`);
    if (!onay) return;
    await kilitle(dugme, async () => {
      $("hata").textContent = "";
      try {
        await api(`/api/debates/${id}/delete`, {});
        $("menu").open = false;
        secili = null;
        son = null;
        sonVeri = "";
        sonListe = "";
        etaglar.clear();
        hedef = null;
        kararNotuKirli = false;
        kararNotuTartismaId = null;
        kararNotuTemizlendi = false;
        geciciDurumuSifirla();
        filtreSifirla();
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
    const bitir = () => {
      e.target.removeEventListener("pointermove", tasi);
      e.target.removeEventListener("pointerup", bitir);
      e.target.removeEventListener("pointercancel", bitir);
      e.target.removeEventListener("lostpointercapture", bitir);
    };
    e.target.addEventListener("pointermove", tasi);
    e.target.addEventListener("pointerup", bitir);
    e.target.addEventListener("pointercancel", bitir);
    e.target.addEventListener("lostpointercapture", bitir);
  });

  function yoklamaPlanla() {
    if (yoklamaZamanlayici) clearTimeout(yoklamaZamanlayici);
    const sure = yoklamaAraligi(document.visibilityState);
    yoklamaZamanlayici = setTimeout(async () => {
      yoklamaZamanlayici = null;
      if (aktifIstek === 0) await yenile();
      yoklamaPlanla();
    }, sure);
  }
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && aktifIstek === 0) yenile();
    yoklamaPlanla();
  });

  if (panelMi()) {
    for (const [id, anahtar] of [["indirKarar", "cpFinal"], ["indirAdr", "cpAdr"], ["indirTum", "cpAll"]]) {
      $(id).dataset.t = anahtar;
    }
  }
  dilUygula();
  yenile().finally(yoklamaPlanla);
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", baslat, { once: true });
  } else {
    baslat();
  }
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    METIN, ALANLAR, VARSAYILAN_KOLTUKLAR, SABLON_ANAHTARLARI,
    YOKLAMA_ACIK_MS, YOKLAMA_GIZLI_MS, DEGISMEDI, AgHatasi,
    varsayilanDil, yoklamaAraligi, api, secDebate, yas, bagli,
    koltuklar, varsayilanKoltukMu, kimlikSinifi, veriImzasi, listeImzasi,
    sablonEtiketi, satirlariAyir, yeniTartismaYuk,
    seciciEtiketi, sayfaBasligi, katilKomutu,
    yapiliFinalVarMi, sentezFinalMetni, finalAnlatisiVarMi, finalMetniBicimle, finalKopyaMetni,
    zamanBicimle, panoyaKopyala, kopyalaDugmesi, panelOnayi, onaylariSifirla, geciciDurumuSifirla, vurgula, disaAktar,
    aktifFinal, finalYaniti, kararDosyaAdi, kararMarkdown,
    adrDosyaAdi, adrMarkdown,
    tutumGecmisi, tutumDegisimleri, panoMaddeleri, yanitZinciri, tutumSeritCiz, ajanlariCiz, panoCiz, karsilastirmaCiz, filtreYazarGuncelle,
    mesajEslesir, akisFiltrele,
    satirIci, metinCiz, yapiliFinalCiz, kaynakBileseni, mesajCiz,
  };
}
