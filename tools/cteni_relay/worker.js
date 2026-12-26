// Prostředník mezi formuláři na webu indexu (cist.html) a GitHubem. Čtenář z webu nemá účet na GitHubu: formulář
// pošle žádost o knihu, hotový přepis řádků nebo přečtené zápisy sem, prostředník ověří, že odesílá člověk
// (Cloudflare Turnstile), zkontroluje tvar dat a jako GitHub App vloží issue „Čtu: <archiv>/<kniha>“, komentář
// s přepisem, issue se zápisy ve tvaru formuláře „Nové čtení“, nebo prosbu o přečtení zápisu. Kontrolu a zápis do indexu dělají dál workflow
// cteni-prepis.yml a cteni-z-issue.yml. Volitelný e-mail čtenáře zůstane jen tady (KV); zprávy mu posílá na pokyn
// workflow (POST /oznam) a po poslední z nich adresu smaže. Nastavení a nasazení: README.md v této složce.
//
// Proměnné (vars): GITHUB_REPO, POVOLENY_PUVOD, GH_APP_ID, GH_INSTALLATION_ID, PRIPRAV_ARCHIVY, PRIPRAV_ZA_DEN,
// ZADOSTI_ZA_DEN, PREPISY_ZA_DEN, ZAPISY_ZA_DEN, PROSBY_ZA_DEN, KNIHY_ZA_DEN, ODESILATEL, WEB. Tajemství (secrets): GH_APP_KEY, TURNSTILE_SECRET, OZNAM_TAJEMSTVI a volitelně
// RESEND_API_KEY nebo BREVO_API_KEY. KV: EMAILY.

const KNIHA = /^(portafontium|vca)\/[a-z0-9][a-z0-9-]{0,63}$/;
const RUKA = /^[A-Za-z0-9_-]{1,24}$/;
const MAX_PREPIS = 200 * 1024;
const ZNACKA_PREPISU = "<!-- cteni-prepis-web -->";
const DNI = 24 * 3600;

export default {
  async fetch(request, env) {
    const puvod = env.POVOLENY_PUVOD || "https://pe-pan.github.io";
    const cors = {
      "Access-Control-Allow-Origin": puvod,
      "Access-Control-Allow-Methods": "POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Vary": "Origin",
    };
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    const cesta = new URL(request.url).pathname;
    try {
      if (request.method !== "POST") throw new Chyba(405, "jen POST");
      if (cesta === "/oznam") return odpoved(await oznam(request, env), 200, {});
      if (request.headers.get("Origin") !== puvod) throw new Chyba(403, "formulář je jen na webu indexu");
      const data = await jsonTelo(request, 400 * 1024);
      await overTurnstile(env, data.turnstile, request.headers.get("CF-Connecting-IP"));
      if (cesta === "/zadost") return odpoved(await zadost(data, env), 200, cors);
      if (cesta === "/prepis") return odpoved(await prepis(data, env), 200, cors);
      if (cesta === "/zapis") return odpoved(await zapis(data, env), 200, cors);
      if (cesta === "/prosba") return odpoved(await prosba(data, env), 200, cors);
      if (cesta === "/zadost-knihy") return odpoved(await zadostKnihy(data, env), 200, cors);
      throw new Chyba(404, "neznámá adresa");
    } catch (e) {
      const kod = e instanceof Chyba ? e.kod : 500;
      if (!(e instanceof Chyba)) console.error(e);
      return odpoved({ ok: false, chyba: e instanceof Chyba ? e.message : "chyba prostředníka, zkuste to později" },
        kod, cesta === "/oznam" ? {} : cors);
    }
  },
};

export class Chyba extends Error {
  constructor(kod, zprava) { super(zprava); this.kod = kod; }
}

function odpoved(data, kod, hlavicky) {
  return new Response(JSON.stringify(data), {
    status: kod, headers: { "Content-Type": "application/json; charset=utf-8", ...hlavicky },
  });
}

async function jsonTelo(request, max) {
  const text = await request.text();
  if (text.length > max) throw new Chyba(413, "příliš velká data");
  try { return JSON.parse(text); } catch { throw new Chyba(400, "data nejsou JSON"); }
}

async function overTurnstile(env, token, ip) {
  if (!env.TURNSTILE_SECRET) throw new Chyba(503, "odesílání ještě není zapnuté");
  if (typeof token !== "string" || !token) throw new Chyba(400, "chybí ověření, že nejste robot");
  const telo = new URLSearchParams({ secret: env.TURNSTILE_SECRET, response: token });
  if (ip) telo.set("remoteip", ip);
  const r = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", { method: "POST", body: telo });
  const v = await r.json();
  if (!v.success) throw new Chyba(403, "ověření, že nejste robot, neprošlo; načtěte stránku znovu");
}

// Jméno do indexu: písmena, mezery, tečka, apostrof a spojovník; jinak nic.
export function jmeno(text) {
  const t = String(text || "").normalize("NFC").replace(/[^\p{L} .'’-]/gu, " ").replace(/\s+/g, " ").trim().slice(0, 60);
  return (t.match(/\p{L}/gu) || []).length >= 2 ? t : "";
}

// Souhlas 2 dovoluje všechny zprávy k příspěvku; jiný (stránka z mezipaměti prohlížeče) jen jednu zprávu o výsledku.
function email(data, souhlas) {
  const e = String(data.email || "").trim();
  if (!e) return null;
  if (!souhlas) throw new Chyba(400, "k e-mailu chybí souhlas");
  if (e.length > 200 || !/^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>"]+$/.test(e)) throw new Chyba(400, "e-mail nemá správný tvar");
  return { email: e, souhlas: souhlas === 2 ? 2 : 1 };
}

// Adresa čeká u issue na zprávu `udalost` (ZPRAVY).
function cekej(env, issue, udalost, adresa, dalsi, dni) {
  return env.EMAILY.put(`ceka:${issue}:${udalost}:${crypto.randomUUID()}`, JSON.stringify({ ...adresa, ...dalsi }),
    { expirationTtl: dni * DNI });
}

// --- GitHub jako GitHub App -----------------------------------------------------------------------------------------

let tokenCache = null;

function base64url(bytes) {
  let s = "";
  for (const b of new Uint8Array(bytes)) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function derDelka(n) {
  if (n < 0x80) return [n];
  const b = [];
  while (n > 0) { b.unshift(n & 0xff); n >>= 8; }
  return [0x80 | b.length, ...b];
}

// GitHub dává klíč aplikace jako PKCS#1 („BEGIN RSA PRIVATE KEY“), WebCrypto bere jen PKCS#8: obalí se.
export function pkcs8(pem) {
  const der = Uint8Array.from(atob(pem.replace(/-----[^-]+-----/g, "").replace(/\s+/g, "")), c => c.charCodeAt(0));
  if (pem.includes("BEGIN PRIVATE KEY")) return der;
  // PrivateKeyInfo: verze 0, algoritmus rsaEncryption s NULL, klíč PKCS#1 jako OCTET STRING
  const alg = [0x30, 0x0d, 0x06, 0x09, 0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x01, 0x01, 0x05, 0x00];
  const vnitrek = [0x02, 0x01, 0x00, ...alg, 0x04, ...derDelka(der.length)];
  const hlava = [0x30, ...derDelka(vnitrek.length + der.length), ...vnitrek];
  const out = new Uint8Array(hlava.length + der.length);
  out.set(hlava, 0);
  out.set(der, hlava.length);
  return out;
}

export async function jwt(env, ted = Math.floor(Date.now() / 1000)) {
  const klic = await crypto.subtle.importKey("pkcs8", pkcs8(env.GH_APP_KEY), { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" },
    false, ["sign"]);
  const enc = o => base64url(new TextEncoder().encode(JSON.stringify(o)));
  const vstup = `${enc({ alg: "RS256", typ: "JWT" })}.${enc({ iat: ted - 60, exp: ted + 540, iss: String(env.GH_APP_ID) })}`;
  const podpis = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", klic, new TextEncoder().encode(vstup));
  return `${vstup}.${base64url(podpis)}`;
}

async function token(env) {
  if (tokenCache && tokenCache.do > Date.now() + 300e3) return tokenCache.token;
  const r = await fetch(`https://api.github.com/app/installations/${env.GH_INSTALLATION_ID}/access_tokens`, {
    method: "POST",
    headers: { Authorization: `Bearer ${await jwt(env)}`, Accept: "application/vnd.github+json", "User-Agent": "matriky-prepis" },
  });
  if (!r.ok) throw new Error(`token aplikace: ${r.status}`);
  const d = await r.json();
  tokenCache = { token: d.token, do: Date.parse(d.expires_at) };
  return d.token;
}

async function gh(env, cesta, volby = {}) {
  const r = await fetch(`https://api.github.com/${cesta}`, {
    ...volby,
    headers: {
      Authorization: `Bearer ${await token(env)}`, Accept: "application/vnd.github+json", "User-Agent": "matriky-prepis",
      ...(volby.body ? { "Content-Type": "application/json" } : {}),
    },
  });
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`GitHub ${cesta}: ${r.status}`);
  return r.json();
}

async function otevreneIssue(env, kniha) {
  for (let strana = 1; strana <= 5; strana++) {
    const seznam = await gh(env, `repos/${env.GITHUB_REPO}/issues?labels=${encodeURIComponent("čtu")}&state=open&per_page=100&page=${strana}`);
    const nalez = (seznam || []).find(i => !i.pull_request && titulKnihy(i.title) === kniha);
    if (nalez || !seznam || seznam.length < 100) return nalez || null;
  }
  return null;
}

function titulKnihy(titul) {
  const m = String(titul || "").match(/(?:^|\s)((?:portafontium|vca)\/[a-z0-9][a-z0-9-]{0,63})(?=\s|$)/);
  return m ? m[1] : null;
}

// --- žádost o knihu (krok 1) ----------------------------------------------------------------------------------------

async function pocitadlo(env, nazev, limit) {
  const klic = `${nazev}:${new Date().toISOString().slice(0, 10)}`;
  const n = Number(await env.EMAILY.get(klic)) || 0;
  if (n >= limit) return false;
  await env.EMAILY.put(klic, String(n + 1), { expirationTtl: 3 * DNI });
  return true;
}

async function zadost(data, env) {
  const kniha = String(data.kniha || "");
  if (!KNIHA.test(kniha)) throw new Chyba(400, "neznámá kniha");
  const adresa = email(data, data.souhlas);
  const kdo = jmeno(data.jmeno);
  let issue = await otevreneIssue(env, kniha);
  let stav;
  if (!issue && !(await gh(env, `repos/${env.GITHUB_REPO}/contents/knihy/${kniha}/kniha.yaml`))) {
    throw new Chyba(400, "kniha v indexu není");
  }
  if ((!issue || adresa) && !(await pocitadlo(env, "zadosti", Number(env.ZADOSTI_ZA_DEN || 20)))) {
    throw new Chyba(429, "dnes už přišlo hodně žádostí; zkuste to prosím zítra");
  }
  if (issue) {
    stav = "uz-cte";
  } else {
    const archiv = kniha.split("/")[0];
    const sama = (env.PRIPRAV_ARCHIVY || "vca").split(",").map(s => s.trim()).includes(archiv)
      && await pocitadlo(env, "pripravy", Number(env.PRIPRAV_ZA_DEN || 3));
    stav = sama ? "pripravuje" : "ceka-na-spravce";
    const telo = [
      `Žádost z formuláře na webu indexu (cist.html)${kdo ? `, čtenář: ${kdo}` : ""}.`, "",
      sama ? "Příprava knihy začala sama (štítek `připravit`)."
        : "Přípravu spustí správce štítkem `připravit`" + (archiv === "portafontium"
          ? " (u Porta fontium vždy správce)." : " (denní limit automatických příprav je vyčerpaný)."),
    ].join("\n");
    issue = await gh(env, `repos/${env.GITHUB_REPO}/issues`, {
      method: "POST", body: JSON.stringify({ title: `Čtu: ${kniha}`, body: telo, labels: ["čtu"] }),
    });
    // štítek zvlášť: jeho přidání vyvolá právě jednu událost „labeled“, na kterou čeká cteni-priprava.yml
    if (sama) {
      await gh(env, `repos/${env.GITHUB_REPO}/issues/${issue.number}/labels`, {
        method: "POST", body: JSON.stringify({ labels: ["připravit"] }),
      });
    }
  }
  if (adresa) await cekej(env, issue.number, "pripraveno", adresa, { kniha }, 180);
  return { ok: true, issue: issue.number, stav };
}

// --- přepis (krok 2) ------------------------------------------------------------------------------------------------

export function overPrepis(text) {
  if (typeof text !== "string" || !text || text.length > MAX_PREPIS) throw new Chyba(400, "přepis chybí nebo je moc velký");
  const radky = text.replace(/\r\n?/g, "\n").replace(/\n+$/, "").split("\n");
  if (!/^radek\tucel\ttext(\t|$)/.test(radky[0])) throw new Chyba(400, "přepis nemá hlavičku formuláře");
  if (radky.length > 501) throw new Chyba(400, "přepis má víc než 500 řádků");
  if (text.includes("```")) throw new Chyba(400, "přepis obsahuje ```");
  return radky.join("\n");
}

async function prepis(data, env) {
  const kniha = String(data.kniha || ""), ruka = String(data.ruka || ""), cislo = Number(data.issue);
  if (!KNIHA.test(kniha) || !RUKA.test(ruka) || !Number.isInteger(cislo) || cislo <= 0) throw new Chyba(400, "neznámá kniha nebo ruka");
  const kdo = jmeno(data.jmeno);
  if (!kdo) throw new Chyba(400, "napište prosím své jméno, jak chcete být uvedeni v indexu");
  const adresa = email(data, data.souhlas);
  const text = overPrepis(data.prepis);
  const issue = await gh(env, `repos/${env.GITHUB_REPO}/issues/${cislo}`);
  if (!issue || issue.pull_request || issue.state !== "open" || titulKnihy(issue.title) !== kniha
      || !(issue.labels || []).some(l => l.name === "čtu")) {
    throw new Chyba(400, "kniha už přepis nepřijímá");
  }
  if (!(await pocitadlo(env, "prepisy", Number(env.PREPISY_ZA_DEN || 30)))) {
    throw new Chyba(429, "dnes už přišlo hodně přepisů; zkuste to prosím zítra");
  }
  const telo = `${ZNACKA_PREPISU}\nPřepis ruky **${ruka}** z formuláře na webu indexu.\nJméno: ${kdo}\n\n\`\`\`tsv\n${text}\n\`\`\`\n`;
  const k = await gh(env, `repos/${env.GITHUB_REPO}/issues/${cislo}/comments`, { method: "POST", body: JSON.stringify({ body: telo }) });
  if (adresa) await cekej(env, cislo, "precteno", adresa, { kniha, ruka }, 365);
  return { ok: true, komentar: k.id };
}

// --- zápisy přečtené čtenářem (formulář zápisu) --------------------------------------------------------------------

// Kniha indexu (složka v knihy/) nebo odkaz na knihu na portálu archivu, který tools/z_issue.py umí převést.
const KNIHA_INDEXU = /^[a-z]+\/[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/;
const UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}";
// Starší id knihy <počítač>:<běh>:<čas>:<počitadlo> (ZA Opava, SOA Litoměřice), v adrese i s dvojtečkou jako %3A.
const STARSI_ID = "-?[0-9a-f]+(?:(?::|%3A)-?[0-9a-f]+){3}";
// Novější knihy ZA Opava mají v adrese uuid bez pomlček.
const UUID_ZAOPAVA = "[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}";
const PORTALY = [
  /^https:\/\/ebadatelna\.soapraha\.cz\/(?:d\/|pages\/MatrikaPage\/matrikaId\/)\d+/,
  /^https:\/\/www\.mza\.cz\/actapublica\/matrika\/detail\/\d+/,
  /^https:\/\/www\.familysearch\.org\/(?:[a-z]{2}\/)?search\/film\/\d{6,9}/,
  /^https:\/\/www\.portafontium\.eu\/register\/soap-pn\/[a-z0-9]+(?:-[a-z0-9]+)*/,
  /^https:\/\/digi\.ceskearchivy\.cz\/\d+/,
  new RegExp(`^https://aron\\.vychodoceskearchivy\\.cz/apu/${UUID}`, "i"),
  new RegExp(`^https://digi\\.archives\\.cz/da/(?:permalink\\?xid=|permalink/|vysledekDetail/|entityDetail/)(?:${UUID_ZAOPAVA}|${STARSI_ID})`, "i"),
  new RegExp(`^https://digi\\.soalitomerice\\.cz/digitalnibadatelna/(?:permalink|vysledekDetail)/(?:${UUID}|${STARSI_ID})`, "i"),
  /^https:\/\/(?:digi|katalog)\.ahmp\.cz\/pragapublica\/permalink\?xid=[0-9a-f]{32}/i,
];
export const portalOk = url => typeof url === "string" && url.length <= 300 && !/\s/.test(url) && PORTALY.some(v => v.test(url));
// Adresu …/da/vysledekDetail/<id> badatelna ZA Opava v nové relaci neotevře; do issue jde trvalý odkaz.
const VYSLEDEK_ZAOPAVA = new RegExp(`^https://digi\\.archives\\.cz/da/vysledekDetail/(${UUID_ZAOPAVA}|${STARSI_ID}).*$`, "i");
export const funkcniOdkaz = url => url.replace(VYSLEDEK_ZAOPAVA, (_, id) => {
  const i = id.replace(/%3A/gi, ":").toLowerCase();
  return `https://digi.archives.cz/da/permalink${i.includes(":") ? "?xid=" : "/"}${i}`;
});
const TYPY = "NOZPSKJ";
const JISTOTY = ["vysoká", "střední", "nízká"];
const LHUTA = { N: 100, S: 100, O: 75, Z: 75 };
const MAX_ZAPISU = 50;
const MAX_KNIH = 10;
export const MODEL = /^[A-Za-z][A-Za-z0-9.\- ]{0,40}\/(none|minimal|low|medium|high|xhigh|max|neuvedeno|\d{1,6})$/;
const SOUHLAS = "Souhlasím se zveřejněním pod CC BY 4.0 a zápisy nejsou mladší než 100 let (narození) / 75 let (sňatky, úmrtí).";
export const ZNACKA_ZAPISU = "<!-- zapis-web -->";
const STITEK_OPRAVY = "k opravě";

// Buňka tabulky: jeden řádek bez tabulátorů, bez ``` a bez | (ten odděluje řádky doslovného textu).
function bunka(text, max, nazev, svislitko = false) {
  const t = String(text ?? "").normalize("NFC").replace(/[\t\r\n]+/g, " ").replace(/\s+/g, " ").trim();
  if (t.length > max) throw new Chyba(400, `${nazev}: nejvýš ${max} znaků`);
  if (t.includes("```") || (!svislitko && t.includes("|"))) throw new Chyba(400, `${nazev}: znaky \`\`\` a | sem nepatří`);
  return t;
}

// Rok, podle kterého se hlídá lhůta: u rozsahu ten pozdější.
const rokZapisu = datum => Math.max(0, ...(String(datum).match(/1\d{3}/g) || []).map(Number));

export function overZapis(z, letos) {
  if (!z || typeof z !== "object") throw new Chyba(400, "zápis nemá správný tvar");
  const kniha = String(z.kniha || ""), url = String(z.url || "");
  if (!KNIHA_INDEXU.test(kniha) && !portalOk(url)) throw new Chyba(400, "kniha: vyberte knihu z indexu, nebo vložte odkaz na knihu na portálu archivu");
  const snimek = String(z.snimek || "").trim();
  if (!/^\d{1,5}[LR]?$/.test(snimek)) throw new Chyba(400, "snímek: číslo snímku a případně strana, např. 124R");
  const typ = String(z.typ || "");
  if (typ.length !== 1 || !TYPY.includes(typ)) throw new Chyba(400, "typ zápisu chybí");
  const datum = bunka(z.datum, 30, "datum");
  if (datum ? !/^(~?1\d{3}(-\d{2}(-\d{2})?)?|1\d{3}[–/]1\d{3})$/.test(datum) : typ !== "J") {
    throw new Chyba(400, "datum: např. 1756-01-14, 1757-04, ~1723 nebo 1756–1758");
  }
  if (LHUTA[typ] && rokZapisu(datum) > letos - LHUTA[typ]) {
    throw new Chyba(400, `zápis z roku ${rokZapisu(datum)} je mladší než ${LHUTA[typ]} let; do indexu zatím nepatří`);
  }
  const jistota = String(z.jistota || "");
  if (!JISTOTY.includes(jistota)) throw new Chyba(400, "jistota: vysoká, střední nebo nízká");
  const radek = [snimek, datum, typ, bunka(z.obec, 120, "obec"), bunka(z.osoby, 800, "osoby"),
    bunka(z.ostatni, 800, "ostatní"), jistota];
  const text = bunka(z.text, 4000, "doslovný text", true).replace(/\s*\|\s*/g, "|");
  if (!radek[4] && !text) throw new Chyba(400, "zápis potřebuje osoby nebo doslovný text");
  if (text) radek.push(text);
  const nazev = kniha && KNIHA_INDEXU.test(kniha) ? "" : bunka(z.nazev, 150, "název knihy");
  if (!KNIHA_INDEXU.test(kniha) && !/1\d{3}/.test(nazev)) throw new Chyba(400, "u knihy, která v indexu není, napište název a roky");
  return { kniha: KNIHA_INDEXU.test(kniha) ? kniha : "", url: KNIHA_INDEXU.test(kniha) ? "" : funkcniOdkaz(url),
    nazev, radek };
}

// Tělo issue ve tvaru, jaký dává formulář „Nové čtení“ na GitHubu; převede ho tools/z_issue.py (cteni-z-issue.yml).
export function teloZapisu(zapisy, cetl, prosba) {
  const knihy = new Map();
  for (const z of zapisy) {
    const klic = z.kniha || `${z.url} ${z.nazev}`;
    if (!knihy.has(klic)) knihy.set(klic, []);
    knihy.get(klic).push(z.radek.join("\t"));
  }
  const tabulka = [...knihy].map(([kniha, radky]) => [kniha, ...radky].join("\n")).join("\n");
  return [ZNACKA_ZAPISU, `Zápisy z formuláře na webu indexu, vložené prostředníkem.${prosba ? ` Čtení k prosbě #${prosba}.` : ""}`,
    "", "### Knihy a zápisy", "", "```", tabulka, "```", "", "### Kdo a čím četl", "", cetl, "",
    ...(prosba ? ["### Prosba", "", String(prosba), ""] : []),
    "### Souhlas", "", `- [X] ${SOUHLAS}`, ""].join("\n");
}

// Klíč k opravě odeslané dávky: dostane ho jen ten, kdo ji poslal (odpověď formuláři a odkaz v e-mailu).
export async function klicOpravy(env, cislo) {
  if (!env.OZNAM_TAJEMSTVI) return "";
  const klic = await crypto.subtle.importKey("raw", new TextEncoder().encode(env.OZNAM_TAJEMSTVI),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", klic, new TextEncoder().encode(`oprava-zapisu:${cislo}`))).slice(0, 32);
}

// Issue se zápisy z webu, které smí přepsat opravená dávka: otevřené a se štítkem správce „k opravě“.
async function issueKOprave(env, data) {
  const cislo = Number(data.oprava);
  const klic = await klicOpravy(env, cislo);
  if (!Number.isInteger(cislo) || cislo <= 0 || !klic || !stejne(String(data.klic || ""), klic)) {
    throw new Chyba(403, "odkaz na opravu neplatí; pošlete prosím zápisy jako novou dávku");
  }
  const issue = await gh(env, `repos/${env.GITHUB_REPO}/issues/${cislo}`);
  const stitky = (issue?.labels || []).map(l => l.name);
  if (!issue || issue.pull_request || issue.state !== "open" || !String(issue.body || "").startsWith(ZNACKA_ZAPISU)
      || !stitky.includes("nové čtení") || !stitky.includes(STITEK_OPRAVY)) {
    throw new Chyba(400, "tahle dávka už na opravu nečeká");
  }
  return cislo;
}

async function zapis(data, env) {
  if (data.souhlas !== true) throw new Chyba(400, "chybí souhlas se zveřejněním pod CC BY 4.0");
  const adresa = email(data, data.souhlasEmail);
  const kdo = jmeno(data.jmeno);
  if (!kdo) throw new Chyba(400, "napište prosím své jméno, jak chcete být uvedeni v indexu");
  const model = String(data.model || "").trim();
  if (model && !MODEL.test(model)) throw new Chyba(400, "model: id a effort, např. claude-opus-5-5/xhigh");
  const prosba = data.prosba == null || data.prosba === "" ? 0 : Number(data.prosba);
  if (!Number.isInteger(prosba) || prosba < 0) throw new Chyba(400, "neznámá prosba");
  if (!Array.isArray(data.zapisy) || !data.zapisy.length) throw new Chyba(400, "chybí zápisy");
  if (data.zapisy.length > MAX_ZAPISU) throw new Chyba(400, `nejvýš ${MAX_ZAPISU} zápisů najednou`);
  const dnes = new Date().toISOString().slice(0, 10);
  const zapisy = data.zapisy.map(z => overZapis(z, Number(dnes.slice(0, 4))));
  const knihy = [...new Set(zapisy.map(z => z.kniha || z.url))];
  if (knihy.length > MAX_KNIH) throw new Chyba(400, `nejvýš ${MAX_KNIH} knih najednou`);
  for (const k of knihy.filter(k => KNIHA_INDEXU.test(k))) {
    if (!(await gh(env, `repos/${env.GITHUB_REPO}/contents/knihy/${k}/kniha.yaml`))) throw new Chyba(400, `kniha ${k} v indexu není`);
  }
  if (prosba) {
    const p = await gh(env, `repos/${env.GITHUB_REPO}/issues/${prosba}`);
    if (!p || p.pull_request || !(p.labels || []).some(l => l.name === "prosba")) throw new Chyba(400, "neznámá prosba");
  }
  const oprava = data.oprava ? await issueKOprave(env, data) : 0;
  if (!(await pocitadlo(env, "zapisy", Number(env.ZAPISY_ZA_DEN || 20)))) {
    throw new Chyba(429, "dnes už přišlo hodně zápisů; zkuste to prosím zítra");
  }
  const cetl = `${kdo}${model ? ` + ${model}` : ""} ${dnes}`;
  const prvni = zapisy[0].kniha || "nová kniha";
  const obsah = {
    title: `Čtení z webu: ${prvni}${knihy.length > 1 ? ` a další (${knihy.length - 1})` : ""}`,
    body: teloZapisu(zapisy, cetl, prosba),
  };
  let cislo = oprava;
  if (oprava) {
    await gh(env, `repos/${env.GITHUB_REPO}/issues/${oprava}`, { method: "PATCH", body: JSON.stringify(obsah) });
    await gh(env, `repos/${env.GITHUB_REPO}/issues/${oprava}/labels/${encodeURIComponent(STITEK_OPRAVY)}`, { method: "DELETE" });
    // úprava těla issue nikoho neupozorní, komentář ano
    await gh(env, `repos/${env.GITHUB_REPO}/issues/${oprava}/comments`, { method: "POST",
      body: JSON.stringify({ body: "Přispěvatel poslal z webu opravenou dávku; text issue je přepsaný." }) });
  } else {
    cislo = (await gh(env, `repos/${env.GITHUB_REPO}/issues`, {
      method: "POST", body: JSON.stringify({ ...obsah, labels: ["nové čtení"] }),
    })).number;
  }
  if (adresa) await cekej(env, cislo, "prijato", adresa, {}, 365);
  return { ok: true, issue: cislo, zapisu: zapisy.length, klic: await klicOpravy(env, cislo) };
}

// --- prosba o přečtení zápisu -------------------------------------------------------------------------------------

export const ZNACKA_PROSBY = "<!-- prosba-web -->";
const NAZVY_TYPU = { N: "narození, křest", O: "sňatek", Z: "úmrtí, pohřeb", P: "převod gruntu", S: "soupis, sčítání",
  K: "katastrální mapa", J: "jiné" };

// Text od žadatele: jeden řádek bez <, >, | a ```; do tabulky v issue ještě bez označení lidí (@) a odkazů (#).
const textProsby = (text, max, nazev) => bunka(String(text ?? "").replace(/[<>]/g, " "), max, nazev);
const doTabulky = text => text.replace(/@/g, "@​").replace(/#/g, "#​");

export function overProsbu(d, letos) {
  if (!d || typeof d !== "object") throw new Chyba(400, "prosba nemá správný tvar");
  const kniha = String(d.kniha || ""), url = String(d.url || ""), vIndexu = KNIHA_INDEXU.test(kniha);
  if (!vIndexu && !portalOk(url)) throw new Chyba(400, "kniha: vyberte knihu z indexu, nebo vložte odkaz na knihu na portálu archivu");
  const snimek = String(d.snimek || "").trim();
  if (!/^\d{1,5}[LR]?$/.test(snimek)) throw new Chyba(400, "snímek: číslo snímku a případně strana, např. 124R");
  const typ = String(d.typ || "");
  if (typ.length !== 1 || !TYPY.includes(typ)) throw new Chyba(400, "typ zápisu chybí");
  const rok = String(d.rok || "").trim();
  if (!/^1\d{3}$/.test(rok)) throw new Chyba(400, "rok zápisu je povinný (kvůli ochraně žijících lidí)");
  if (LHUTA[typ] && Number(rok) > letos - LHUTA[typ]) {
    throw new Chyba(400, `zápis z roku ${rok} je mladší než ${LHUTA[typ]} let; o jeho přečtení tu nejde žádat`);
  }
  const p = { kniha: vIndexu ? kniha : "", url: vIndexu ? "" : funkcniOdkaz(url), nazev: vIndexu ? "" : textProsby(d.nazev, 150, "název knihy"),
    snimek, typ, rok };
  for (const [pole, vzor, popis] of [["poradi", /^\d{1,3}$/, "pořadí zápisu"], ["radek", /^\d{1,4}$/, "řádek"],
    ["ram", /^\d{1,5},\d{1,5},\d{1,5},\d{1,5}$/, "obdélník řádku"], ["soubor", /^[A-Za-z0-9._-]{1,80}$/, "soubor snímku"],
    ["datum", /^~?1\d{3}(-\d{2}(-\d{2})?)?$/, "datum"]]) {
    const v = String(d[pole] ?? "").trim();
    if (v && !vzor.test(v)) throw new Chyba(400, `${popis} nemá správný tvar`);
    if (v) p[pole] = v;
  }
  for (const [pole, max, popis] of [["obec", 120, "obec"], ["osoby", 400, "co jste přečetli"], ["ocr", 300, "strojový text"],
    ["poznamka", 300, "poznámka"]]) {
    const v = textProsby(d[pole], max, popis);
    if (v) p[pole] = v;
  }
  return p;
}

// Tělo issue prosby: data pro web (tools/cteni_issue.py) ve skrytém řádku a tabulka pro lidi.
export function teloProsby(p, web) {
  const misto = [p.poradi ? `${p.poradi}. zápis shora` : "", p.radek ? `řádek ${p.radek} strojového textu` : "",
    p.ram ? `obdélník ${p.ram} px na snímku ${p.soubor || ""}`.trim() : ""].filter(Boolean).join(" · ");
  const radky = [["kniha", p.kniha ? `\`${p.kniha}\`` : `${p.url} ${p.nazev ? `(${doTabulky(p.nazev)})` : ""}`],
    ["snímek", p.snimek], ["místo na straně", misto], ["typ a rok", `${p.typ} – ${NAZVY_TYPU[p.typ]}, ${p.rok}`],
    ["datum", p.datum || ""], ["obec", doTabulky(p.obec || "")], ["co žadatel přečetl", doTabulky(p.osoby || "")],
    ["strojový text řádku", doTabulky(p.ocr || "")], ["poznámka", doTabulky(p.poznamka || "")]].filter(r => r[1]);
  const data = JSON.stringify(p).replace(/>/g, "\\u003e");
  return [ZNACKA_PROSBY, `<!-- prosba-data: ${data} -->`,
    "Prosba o přečtení zápisu z formuláře na webu indexu. Žadatel je anonymní.", "", "| | |", "|---|---|",
    ...radky.map(([a, b]) => `| ${a} | ${b} |`), "",
    `Přečíst ho může kdokoli na webu: ${web}cist.html#prosby (zápis se pošle formulářem zápisu s číslem této prosby).`,
    ""].join("\n");
}

async function prosba(data, env) {
  const p = overProsbu(data, new Date().getUTCFullYear());
  const adresa = email(data, data.souhlas);
  if (p.kniha && !(await gh(env, `repos/${env.GITHUB_REPO}/contents/knihy/${p.kniha}/kniha.yaml`))) {
    throw new Chyba(400, `kniha ${p.kniha} v indexu není`);
  }
  if (!(await pocitadlo(env, "prosby", Number(env.PROSBY_ZA_DEN || 20)))) {
    throw new Chyba(429, "dnes už přišlo hodně proseb; zkuste to prosím zítra");
  }
  const web = env.WEB || "https://pe-pan.github.io/matriky-index/";
  const issue = await gh(env, `repos/${env.GITHUB_REPO}/issues`, {
    method: "POST", body: JSON.stringify({ title: `Prosba: ${p.kniha || "kniha mimo index"} sn. ${p.snimek}`,
      body: teloProsby(p, web), labels: ["prosba"] }),
  });
  if (adresa) await cekej(env, issue.number, "prosba", adresa, { kniha: p.kniha }, 180);
  return { ok: true, issue: issue.number };
}

// --- žádost o přečtení celé knihy -----------------------------------------------------------------------------------

export const ZNACKA_KNIHY = "<!-- zadost-knihy-web -->";
const DATA_KNIHY = /^<!-- kniha-data: (\{.*\}) -->$/m;
const MAX_USEKU = 30;

export function overZadostKnihy(d, letos) {
  if (!d || typeof d !== "object") throw new Chyba(400, "žádost nemá správný tvar");
  const kniha = String(d.kniha || ""), url = String(d.url || ""), vIndexu = KNIHA_INDEXU.test(kniha);
  if (!vIndexu && !portalOk(url)) throw new Chyba(400, "kniha: vyberte knihu z indexu, nebo vložte odkaz na knihu na portálu archivu");
  const z = { kniha: vIndexu ? kniha : "", url: vIndexu ? "" : funkcniOdkaz(url), nazev: vIndexu ? "" : textProsby(d.nazev, 150, "název knihy") };
  const roky = String(d.roky || "").trim().replace(/\s*[-–]\s*/, "–");
  if (roky && !/^1\d{3}(–1\d{3})?$/.test(roky)) throw new Chyba(400, "roky: rok nebo rozsah, např. 1750–1800");
  if (roky && Number(roky.slice(0, 4)) > letos - 75) {
    throw new Chyba(400, `úsek od roku ${roky.slice(0, 4)} je mladší než 75 let; o jeho přečtení tu nejde žádat`);
  }
  const typ = [...new Set(String(d.typ || "").toUpperCase())].filter(t => TYPY.includes(t)).join("");
  const usek = { ...(roky ? { roky } : {}), ...(typ ? { typ } : {}) };
  for (const [pole, max, popis] of [["obec", 80, "obec"], ["poznamka", 300, "poznámka"]]) {
    const v = textProsby(d[pole], max, popis);
    if (v) usek[pole] = v;
  }
  return { ...z, usek };
}

// Tělo issue žádosti: data pro web (tools/cteni_issue.py) ve skrytém řádku, počet žadatelů a jejich úseky.
export function teloZadostiKnihy(k, web) {
  const data = JSON.stringify({ kniha: k.kniha, url: k.url, nazev: k.nazev, pocet: k.pocet, useky: k.useky })
    .replace(/>/g, "\\u003e");
  const useky = k.useky.map(u => `| ${u.roky || ""} | ${u.typ ? [...u.typ].map(t => NAZVY_TYPU[t]).join(", ") : ""} | `
    + `${doTabulky(u.obec || "")} | ${doTabulky(u.poznamka || "")} |`);
  return [ZNACKA_KNIHY, `<!-- kniha-data: ${data} -->`,
    "Žádost o přečtení celé knihy z formuláře na webu indexu. Žadatelé jsou anonymní.", "",
    `Kniha: ${k.kniha ? `\`${k.kniha}\`` : `${k.url} ${k.nazev ? `(${doTabulky(k.nazev)})` : ""}`}`, "",
    `Počet žádostí: **${k.pocet}**`, "",
    ...(useky.length ? ["Úseky, o které žadatelé stojí:", "", "| roky | typ | obec | poznámka |", "|---|---|---|---|", ...useky, ""] : []),
    `Knihy, o které se žádá, jsou na webu: ${web}cist.html#knihy-zadosti. Číst může kdokoli; postupy jsou v CTENI-KNIHY.md.`,
    ""].join("\n");
}

const hex = data => [...new Uint8Array(data)].map(b => b.toString(16).padStart(2, "0")).join("");

async function otisk(text) {
  return hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)));
}

async function otevrenaZadostKnihy(env, klic) {
  for (let strana = 1; strana <= 5; strana++) {
    const seznam = await gh(env, `repos/${env.GITHUB_REPO}/issues?labels=${encodeURIComponent("žádost o knihu")}&state=open&per_page=100&page=${strana}`);
    for (const i of seznam || []) {
      const m = !i.pull_request && String(i.body || "").startsWith(ZNACKA_KNIHY) && DATA_KNIHY.exec(String(i.body || ""));
      if (!m) continue;
      try {
        const d = JSON.parse(m[1]);
        if ((d.kniha || d.url) === klic) return { issue: i, data: d };
      } catch { /* poškozená data: issue se přeskočí */ }
    }
    if (!seznam || seznam.length < 100) return null;
  }
  return null;
}

async function zadostKnihy(data, env) {
  const z = overZadostKnihy(data, new Date().getUTCFullYear());
  const adresa = email(data, data.souhlas);
  if (z.kniha && !(await gh(env, `repos/${env.GITHUB_REPO}/contents/knihy/${z.kniha}/kniha.yaml`))) {
    throw new Chyba(400, `kniha ${z.kniha} v indexu není`);
  }
  if (!(await pocitadlo(env, "knihy", Number(env.KNIHY_ZA_DEN || 20)))) {
    throw new Chyba(429, "dnes už přišlo hodně žádostí; zkuste to prosím zítra");
  }
  const klic = z.kniha || z.url;
  // Tentýž e-mail se u téže knihy počítá jednou; v úložišti zůstane jen otisk adresy.
  let hlas = true;
  if (adresa) {
    const k = `hlas:${await otisk(`${klic} ${adresa.email.toLowerCase()}`)}`;
    if (await env.EMAILY.get(k)) hlas = false;
    else await env.EMAILY.put(k, "1", { expirationTtl: 180 * DNI });
  }
  const web = env.WEB || "https://pe-pan.github.io/matriky-index/";
  const usek = Object.keys(z.usek).length ? z.usek : null;
  const nalez = await otevrenaZadostKnihy(env, klic);
  let cislo, pocet;
  if (!nalez) {
    const k = { kniha: z.kniha, url: z.url, nazev: z.nazev, pocet: 1, useky: usek ? [usek] : [] };
    const issue = await gh(env, `repos/${env.GITHUB_REPO}/issues`, {
      method: "POST", body: JSON.stringify({ title: `Žádost o knihu: ${z.kniha || z.nazev || "kniha mimo index"}`,
        body: teloZadostiKnihy(k, web), labels: ["žádost o knihu"] }),
    });
    cislo = issue.number;
    pocet = 1;
  } else {
    const d = nalez.data;
    const useky = Array.isArray(d.useky) ? d.useky.slice(0, MAX_USEKU) : [];
    if (usek && useky.length < MAX_USEKU && !useky.some(u => JSON.stringify(u) === JSON.stringify(usek))) useky.push(usek);
    pocet = (Number(d.pocet) || 1) + (hlas ? 1 : 0);
    await gh(env, `repos/${env.GITHUB_REPO}/issues/${nalez.issue.number}`, {
      method: "PATCH", body: JSON.stringify({ body: teloZadostiKnihy({ kniha: d.kniha || "", url: d.url || "",
        nazev: d.nazev || "", pocet, useky }, web) }),
    });
    cislo = nalez.issue.number;
  }
  if (adresa && hlas) await cekej(env, cislo, "kniha", adresa, { kniha: z.kniha }, 180);
  return { ok: true, issue: cislo, pocet, nova: !nalez };
}

// --- oznámení z workflow --------------------------------------------------------------------------------------------

function stejne(a, b) {
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

const ZPRAVY = {
  pripraveno: (z, odkaz) => ({
    predmet: `Kniha ${z.kniha} je připravená ke čtení`,
    text: `Dobrý den,\n\nkniha ${z.kniha}, o kterou jste požádal(a) na webu Indexu matrik, je připravená ke čtení. `
      + `Formulář s řádky k přepisu najdete zde:\n${odkaz}\n\nDěkujeme!\nIndex matrik`,
  }),
  precteno: (z, odkaz) => ({
    predmet: `Výsledek učení na vašem přepisu: ${z.kniha}`,
    text: `Dobrý den,\n\nz řádků, které jste přepsal(a) v knize ${z.kniha}, se učil čtecí model. Jak čte a jestli `
      + `jeho čtení přibylo do indexu, najdete zde:\n${odkaz}\n\n`
      + `Děkujeme za vaši práci!\nIndex matrik`,
  }),
  kniha: (z, odkaz) => ({
    predmet: "Kniha, o kterou jste žádali, má nové čtení",
    text: `Dobrý den,\n\nkniha${z.kniha ? ` ${z.kniha}` : ""}, o jejíž přečtení jste požádal(a) na webu Indexu matrik, má `
      + `v indexu nové čtení. Hledat v ní můžete zde:\n${odkaz}\n\nIndex matrik`,
  }),
  prosba: (z, odkaz) => ({
    predmet: "Zápis, o který jste prosili, je přečtený",
    text: `Dobrý den,\n\nzápis, o jehož přečtení jste požádal(a) na webu Indexu matrik, někdo přečetl a čtení je `
      + `v indexu. Najdete ho zde:\n${odkaz}\n\nIndex matrik`,
  }),
  prijato: (z, odkaz) => ({
    predmet: "Vaše zápisy jsou v indexu",
    text: `Dobrý den,\n\nzápisy, které jste poslal(a) z webu Indexu matrik, správce přijal a jsou v indexu:\n`
      + `${odkaz}\n\nDěkujeme!\nIndex matrik`,
  }),
  oprava: (z, odkaz, { komentar, issue }) => ({
    predmet: "Index matrik: dotaz nebo žádost o opravu",
    text: `Dobrý den,\n\nk vašemu příspěvku z webu Indexu matrik má správce dotaz nebo prosbu o opravu.`
      + `${komentar ? `\n\nSprávce píše:\n\n${komentar}` : ""}\n\n`
      + `${odkaz === issue ? "Odpovědět můžete komentářem na GitHubu (potřebuje účet), nebo pošlete z webu nový příspěvek "
        + "s doplněním.\n\n" : `Opravit a znovu odeslat to můžete zde:\n${odkaz}\n\n`}`
      + `Celá komunikace (čte se i bez účtu):\n${issue}\n\nNa tento e-mail neodpovídejte.\nIndex matrik`,
  }),
  neprijato: (z, odkaz, { komentar, issue }) => ({
    predmet: "Index matrik: příspěvek nebyl přijat",
    text: `Dobrý den,\n\nváš příspěvek z webu Indexu matrik správce tentokrát nepřijal.`
      + `${komentar ? `\n\nSprávce píše:\n\n${komentar}` : ""}\n\n`
      + `Celá komunikace (čte se i bez účtu):\n${issue}\n\nNa tento e-mail neodpovídejte.\nIndex matrik`,
  }),
};

// Komu jde dotaz nebo žádost o opravu: kdo něco poslal. Čekající na přípravu knihy opravovat nic nemá.
const S_OPRAVOU = ["precteno", "prijato", "prosba", "kniha"];
const MAX_KOMENTARE = 5000;

async function cekajici(env, prefix) {
  const out = [];
  let kurzor;
  do {
    const s = await env.EMAILY.list({ prefix, cursor: kurzor });
    for (const { name } of s.keys) {
      const z = JSON.parse((await env.EMAILY.get(name)) || "null");
      if (z) out.push({ name, udalost: name.split(":")[2], z });
    }
    kurzor = s.list_complete ? undefined : s.cursor;
  } while (kurzor);
  return out;
}

async function odkazZpravy(env, udalost, puvod, z, cislo, issue) {
  const web = env.WEB || "https://pe-pan.github.io/matriky-index/";
  if (udalost === "pripraveno") return `${web}cist.html#cist`;
  if (udalost === "precteno") return `${web}cist.html#vysledek/${z.kniha}/${z.ruka || ""}`;
  if (udalost === "prosba") return z.kniha ? `${web}#kniha/${z.kniha}` : `${web}cist.html#prosby`;
  if (udalost === "kniha") return z.kniha ? `${web}#kniha/${z.kniha}` : `${web}cist.html#knihy-zadosti`;
  if (udalost === "oprava" && puvod === "precteno") return `${web}cist.html#oprava/${z.kniha}/${z.ruka}`;
  if (udalost === "oprava" && puvod === "prijato") {
    return `${web}cist.html#zapis?oprava=${cislo}&klic=${await klicOpravy(env, cislo)}`;
  }
  return issue;
}

// `oprava` adresu nechává na další zprávu, ostatní události ji po odeslání smažou.
async function oznam(request, env) {
  const auth = request.headers.get("Authorization") || "";
  if (!env.OZNAM_TAJEMSTVI || !stejne(auth, `Bearer ${env.OZNAM_TAJEMSTVI}`)) throw new Chyba(401, "neoprávněno");
  const d = await jsonTelo(request, 20 * 1024);
  const cislo = Number(d.issue), udalost = String(d.udalost);
  if (!Number.isInteger(cislo) || !Object.hasOwn(ZPRAVY, udalost)) throw new Chyba(400, "neznámé oznámení");
  const zmena = udalost === "oprava" || udalost === "neprijato";
  const komentar = zmena ? String(d.text || "").slice(0, MAX_KOMENTARE) : "";
  const issue = `https://github.com/${env.GITHUB_REPO}/issues/${cislo}`;

  let vybrane = await cekajici(env, zmena ? `ceka:${cislo}:` : `ceka:${cislo}:${udalost}:`);
  if (zmena) {
    vybrane = vybrane.filter(c => c.z.souhlas === 2 && (udalost === "neprijato" || S_OPRAVOU.includes(c.udalost)));
  }
  let ponechano = 0, odeslano = 0;
  // jedna zpráva na adresu a ruku, i když čtenář poslal příspěvek víckrát
  const skupiny = new Map();
  for (const c of vybrane) {
    if (udalost === "precteno" && Array.isArray(d.ruce) && c.z.ruka && !d.ruce.includes(c.z.ruka)) { ponechano++; continue; }
    const klic = `${c.udalost} ${c.z.email.toLowerCase()} ${c.z.ruka || ""}`;
    skupiny.set(klic, [...(skupiny.get(klic) || []), c]);
  }
  for (const skupina of skupiny.values()) {
    const { z, udalost: puvod } = skupina[0];
    const odkaz = await odkazZpravy(env, udalost, puvod, z, cislo, issue);
    if (!(await posliEmail(env, z.email, ZPRAVY[udalost](z, odkaz, { komentar, issue })))) {
      ponechano += skupina.length;
      continue;
    }
    odeslano++;
    if (udalost !== "oprava") for (const c of skupina) await env.EMAILY.delete(c.name);
  }
  return { ok: true, odeslano, ponechano };
}

async function posliEmail(env, komu, { predmet, text }) {
  const od = env.ODESILATEL || "";
  if (env.RESEND_API_KEY) {
    const r = await fetch("https://api.resend.com/emails", {
      method: "POST", headers: { Authorization: `Bearer ${env.RESEND_API_KEY}`, "Content-Type": "application/json" },
      body: JSON.stringify({ from: od, to: [komu], subject: predmet, text }),
    });
    return r.ok;
  }
  if (env.BREVO_API_KEY) {
    const m = od.match(/^\s*(.*?)\s*<([^>]+)>\s*$/);
    const r = await fetch("https://api.brevo.com/v3/smtp/email", {
      method: "POST", headers: { "api-key": env.BREVO_API_KEY, "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ sender: m ? { name: m[1], email: m[2] } : { email: od }, to: [{ email: komu }],
        subject: predmet, textContent: text }),
    });
    return r.ok;
  }
  return false;
}
