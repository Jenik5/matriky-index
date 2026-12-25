// Zkouška prostředníka (worker.js) bez Cloudflare a bez GitHubu: fetch, KV a klíč aplikace jsou podvržené.
//   node tools/cteni_relay/zkouska.js
import { generateKeyPairSync, createVerify } from "node:crypto";
import { readFileSync } from "node:fs";
import worker, { funkcniOdkaz, jmeno, klicOpravy, pkcs8, overPrepis, overZapis, portalOk, teloZapisu } from "./worker.js";

const { privateKey, publicKey } = generateKeyPairSync("rsa", {
  modulusLength: 2048,
  privateKeyEncoding: { type: "pkcs1", format: "pem" },
  publicKeyEncoding: { type: "spki", format: "pem" },
});

let chyb = 0;
function over(podminka, popis) {
  console.log(`${podminka ? "ok   " : "CHYBA "}${popis}`);
  if (!podminka) chyb++;
}

function kv() {
  const m = new Map();
  return {
    m,
    async get(k) { return m.has(k) ? m.get(k) : null; },
    async put(k, v) { m.set(k, v); },
    async delete(k) { m.delete(k); },
    async list({ prefix }) { return { keys: [...m.keys()].filter(k => k.startsWith(prefix)).map(name => ({ name })), list_complete: true }; },
  };
}

const gh = { issues: [], komentare: [], emaily: [], dalsi: 101, knihy: new Set(["vca/abc", "vca/def", "portafontium/xyz"]) };
const json = (d, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { "Content-Type": "application/json" } });

globalThis.fetch = async (url, volby = {}) => {
  url = String(url);
  const metoda = volby.method || "GET";
  if (url.startsWith("https://challenges.cloudflare.com/")) return json({ success: volby.body.get("response") === "ok" });
  if (url.endsWith("/app/installations/7/access_tokens")) {
    const [h, p, s] = volby.headers.Authorization.slice(7).split(".");
    const v = createVerify("RSA-SHA256");
    v.update(`${h}.${p}`);
    const platny = v.verify(publicKey, Buffer.from(s, "base64url"));
    const iss = JSON.parse(Buffer.from(p, "base64url")).iss;
    return platny && iss === "42" ? json({ token: "tkn", expires_at: new Date(Date.now() + 3600e3).toISOString() }) : json({}, 401);
  }
  if (url === "https://api.resend.com/emails") { gh.emaily.push(JSON.parse(volby.body)); return json({ id: "e" }); }
  const m = url.match(/^https:\/\/api\.github\.com\/repos\/o\/r\/(.*)$/);
  if (!m) throw new Error(`nečekaný dotaz ${url}`);
  if (volby.headers.Authorization !== "Bearer tkn") return json({}, 401);
  const c = m[1];
  if (c.startsWith("contents/knihy/")) return gh.knihy.has(c.slice(15).replace(/\/kniha\.yaml$/, "")) ? json({}) : json({}, 404);
  if (c.startsWith("issues?")) return json(gh.issues.filter(i => i.state === "open"));
  if (c === "issues" && metoda === "POST") {
    const d = JSON.parse(volby.body);
    const i = { number: gh.dalsi++, title: d.title, body: d.body, state: "open", labels: d.labels.map(name => ({ name })) };
    gh.issues.push(i);
    return json(i, 201);
  }
  let mm = c.match(/^issues\/(\d+)\/labels$/);
  if (mm && metoda === "POST") {
    const i = gh.issues.find(x => x.number === +mm[1]);
    i.labels.push(...JSON.parse(volby.body).labels.map(name => ({ name })));
    return json(i.labels);
  }
  mm = c.match(/^issues\/(\d+)\/labels\/(.+)$/);
  if (mm && metoda === "DELETE") {
    const i = gh.issues.find(x => x.number === +mm[1]);
    i.labels = i.labels.filter(l => l.name !== decodeURIComponent(mm[2]));
    return json(i.labels);
  }
  mm = c.match(/^issues\/(\d+)$/);
  if (mm) {
    const i = gh.issues.find(x => x.number === +mm[1]);
    if (i && metoda === "PATCH") Object.assign(i, JSON.parse(volby.body));
    return i ? json(i) : json({}, 404);
  }
  mm = c.match(/^issues\/(\d+)\/comments$/);
  if (mm && metoda === "POST") { gh.komentare.push({ issue: +mm[1], ...JSON.parse(volby.body) }); return json({ id: 555 }, 201); }
  throw new Error(`nečekaný dotaz ${metoda} ${url}`);
};

const env = {
  GITHUB_REPO: "o/r", POVOLENY_PUVOD: "https://pe-pan.github.io", GH_APP_ID: "42", GH_INSTALLATION_ID: "7",
  GH_APP_KEY: privateKey, TURNSTILE_SECRET: "s", OZNAM_TAJEMSTVI: "tajne", PRIPRAV_ARCHIVY: "vca", PRIPRAV_ZA_DEN: "1",
  ZADOSTI_ZA_DEN: "20", ZAPISY_ZA_DEN: "2", PROSBY_ZA_DEN: "2", RESEND_API_KEY: "re", ODESILATEL: "Index matrik <prepis@example.org>",
  WEB: "https://pe-pan.github.io/matriky-index/", EMAILY: kv(),
};

async function posli(cesta, data, { puvod = "https://pe-pan.github.io", hlavicky = {}, metoda = "POST" } = {}) {
  const r = await worker.fetch(new Request(`https://prepis.example.workers.dev${cesta}`, {
    method: metoda, headers: { Origin: puvod, "Content-Type": "application/json", ...hlavicky },
    body: metoda === "POST" ? JSON.stringify(data) : undefined,
  }), env);
  return { kod: r.status, data: metoda === "OPTIONS" ? null : await r.json(), cors: r.headers.get("Access-Control-Allow-Origin") };
}

let r = await posli("/zadost", null, { metoda: "OPTIONS" });
over(r.kod === 204 && r.cors === "https://pe-pan.github.io", "OPTIONS: CORS jen pro web indexu");
r = await posli("/zadost", { kniha: "vca/abc", turnstile: "ok" }, { puvod: "https://jinde.example" });
over(r.kod === 403, "žádost z cizí stránky se odmítne");
r = await posli("/zadost", { kniha: "vca/abc", turnstile: "spatne" });
over(r.kod === 403 && gh.issues.length === 0, "neprošlé ověření Turnstile: nic se nezaloží");
r = await posli("/zadost", { kniha: "vca/abc", turnstile: "ok", jmeno: "Jan <b>Novák</b> @x", email: "jan@example.org", souhlas: true });
let i = gh.issues[0];
over(r.kod === 200 && r.data.stav === "pripravuje" && i.title === "Čtu: vca/abc"
  && i.labels.map(l => l.name).join() === "čtu,připravit" && i.body.includes("Jan b Novák b x") && !i.body.includes("@"),
  "žádost o knihu VČA: issue se štítky čtu a připravit, jméno očištěné");
over(!i.body.includes("jan@example.org") && [...env.EMAILY.m.values()].some(v => v.includes("jan@example.org")),
  "e-mail jen v KV, ne v issue");
r = await posli("/zadost", { kniha: "vca/abc", turnstile: "ok" });
over(r.data.stav === "uz-cte" && r.data.issue === i.number && gh.issues.length === 1, "tutéž knihu podruhé: stejné issue");
r = await posli("/zadost", { kniha: "vca/def", turnstile: "ok" });
over(r.data.stav === "ceka-na-spravce" && gh.issues[1].labels.length === 1, "denní limit příprav: další kniha čeká na správce");
r = await posli("/zadost", { kniha: "portafontium/xyz", turnstile: "ok" });
over(r.data.stav === "ceka-na-spravce" && gh.issues[2].body.includes("Porta fontium"), "Porta fontium vždy se správcem");
r = await posli("/zadost", { kniha: "vca/neni", turnstile: "ok" });
over(r.kod === 400, "kniha, která v indexu není, se odmítne");
r = await posli("/zadost", { kniha: "../../etc", turnstile: "ok" });
over(r.kod === 400, "nesmyslná kniha se odmítne");
r = await posli("/zadost", { kniha: "vca/abc", turnstile: "ok", email: "a@b.cz" });
over(r.kod === 400, "e-mail bez souhlasu se odmítne");

const tsv = "radek\tucel\ttext\tjistota\tvyradit\tpoznamka\n0001L_00\ttrenink\tPokrztien gest\tjistá\t\t\n";
r = await posli("/prepis", { kniha: "vca/abc", ruka: "r4", issue: i.number, jmeno: "Marie Dvořáková", prepis: tsv,
  turnstile: "ok", email: "marie@example.org", souhlas: true });
const k = gh.komentare[0];
over(r.kod === 200 && k.issue === i.number && k.body.startsWith("<!-- cteni-prepis-web -->")
  && k.body.includes("Jméno: Marie Dvořáková") && k.body.includes("```tsv\nradek\tucel") && !k.body.includes("marie@"),
  "přepis: komentář se značkou, jménem a blokem tsv, bez e-mailu");
r = await posli("/prepis", { kniha: "vca/abc", ruka: "r4", issue: i.number, jmeno: "", prepis: tsv, turnstile: "ok" });
over(r.kod === 400, "přepis bez jména se odmítne");
r = await posli("/prepis", { kniha: "vca/abc", ruka: "r4", issue: i.number, jmeno: "Eva", prepis: "nesmysl", turnstile: "ok" });
over(r.kod === 400, "přepis bez hlavičky se odmítne");
r = await posli("/prepis", { kniha: "vca/def", ruka: "r4", issue: i.number, jmeno: "Eva", prepis: tsv, turnstile: "ok" });
over(r.kod === 400, "přepis do issue jiné knihy se odmítne");
r = await posli("/prepis", { kniha: "vca/abc", ruka: "r4", issue: i.number, jmeno: "Eva", prepis: tsv + "```\n", turnstile: "ok" });
over(r.kod === 400 && gh.komentare.length === 1, "přepis s ``` se odmítne");

const zapisN = { kniha: "vca/abc", snimek: "12L", datum: "1790-03-01", typ: "N", obec: "Lhota 7",
  osoby: "dítě: Jan; otec: Václav Novák; matka: Ludmila", ostatni: "kmotr Jan Kříž", jistota: "vysoká",
  text: "Dne 1. Března | pokřtěn Jan, syn | Wáclawa Nowáka" };
const zapisMza = { url: "https://www.mza.cz/actapublica/matrika/detail/5136", nazev: "Vacenovice N 1830–1850", snimek: "333L",
  datum: "1839-07-01", typ: "N", obec: "Vacenovice 74", osoby: "dítě: Peter; otec: Joseph Domanský", ostatni: "",
  jistota: "střední", text: "" };
const zapisDat = (zapisy, dalsi = {}) => ({ zapisy, jmeno: "Eva Malá", model: "claude-opus-5-5/xhigh", souhlas: true,
  turnstile: "ok", ...dalsi });
const pocetIssue = () => gh.issues.length;
let pred = pocetIssue();
r = await posli("/zapis", zapisDat([zapisN, zapisMza]));
let zi = gh.issues[gh.issues.length - 1];
const dnes = new Date().toISOString().slice(0, 10);
over(r.kod === 200 && r.data.issue === zi.number && zi.labels.map(l => l.name).join() === "nové čtení"
  && zi.title === "Čtení z webu: vca/abc a další (1)", "zápis: issue se štítkem „nové čtení“");
over(zi.body.startsWith("<!-- zapis-web -->") && zi.body.includes("### Knihy a zápisy\n\n```\nvca/abc\n12L\t1790-03-01\tN\tLhota 7\t")
  && zi.body.includes("\tvysoká\tDne 1. Března|pokřtěn Jan, syn|Wáclawa Nowáka\n")
  && zi.body.includes("https://www.mza.cz/actapublica/matrika/detail/5136 Vacenovice N 1830–1850\n333L\t")
  && zi.body.includes(`### Kdo a čím četl\n\nEva Malá + claude-opus-5-5/xhigh ${dnes}\n`) && zi.body.includes("- [X] Souhlasím"),
  "zápis: tělo ve tvaru formuláře Nové čtení, doslovný text spojený znakem |");
pred = pocetIssue();
r = await posli("/zapis", zapisDat([{ ...zapisN, datum: `${Number(dnes.slice(0, 4)) - 50}-01-01` }]));
over(r.kod === 400 && r.data.chyba.includes("mladší než 100 let"), "zápis mladší než 100 let se odmítne");
r = await posli("/zapis", zapisDat([{ ...zapisN, typ: "Z", datum: `${Number(dnes.slice(0, 4)) - 80}` }]));
over(r.kod === 200, "úmrtí starší než 75 let projde");
r = await posli("/zapis", zapisDat([{ ...zapisMza, url: "https://jinde.example/kniha/1" }]));
over(r.kod === 400, "odkaz na neznámý portál se odmítne");
const uuid = "14324801-c7de-4efa-93ab-e1a46b95a0dd", opava = "29e3f91ac933f2f4:-2641c770:149084a24a7:-7d62",
  litomerice = "09ddd7cea03b9b8d:4e496e4e:12216bae987:-7ce0";
const adresySId = [`https://aron.vychodoceskearchivy.cz/apu/${uuid}`,
  ...["permalink?xid=", "permalink/", "vysledekDetail/", "entityDetail/"].flatMap(t =>
    [uuid, uuid.toUpperCase(), opava, opava.replace(/:/g, "%3A")].map(i => `https://digi.archives.cz/da/${t}${i}`)),
  ...["permalink/", "vysledekDetail/"].flatMap(t =>
    [uuid, litomerice, litomerice.replace(/:/g, "%3A")].map(i => `https://digi.soalitomerice.cz/digitalnibadatelna/${t}${i}`)),
];
over(adresySId.every(portalOk), "ARON, ZA Opava a SOA Litoměřice: uuid i starší id ve všech tvarech adresy");
// Stránka má pro kontrolu před odesláním vlastní, volnější vzor: co přijme prostředník, nesmí odmítnout.
const cist = readFileSync(new URL("../../web/cist.html", import.meta.url), "utf-8").match(/^const PORTAL = \/(.+)\/;\r?$/m);
const PORTAL = new RegExp(cist ? cist[1] : "(?!)");
const adresy = [...adresySId, "https://ebadatelna.soapraha.cz/d/4478", "https://ebadatelna.soapraha.cz/pages/MatrikaPage/matrikaId/4478",
  "https://www.mza.cz/actapublica/matrika/detail/5136", "https://www.familysearch.org/search/film/005686811",
  "https://www.familysearch.org/en/search/film/005686811", "https://www.portafontium.eu/register/soap-pn/lhota-03",
  "https://digi.ceskearchivy.cz/12345", "https://digi.ahmp.cz/pragapublica/permalink?xid=0123456789ABCDEF0123456789ABCDEF",
  "https://katalog.ahmp.cz/pragapublica/permalink?xid=0123456789abcdef0123456789abcdef"];
over(adresy.every(portalOk) && adresy.filter(u => !PORTAL.test(u)).length === 0,
  "web/cist.html pustí každou adresu, kterou přijme prostředník");
over(!["https://digi.soalitomerice.cz/digitalnibadatelna/", "https://digi.archives.cz/da/permalink?xid=29e3f91ac933f2f4",
  `https://jinde.example/digitalnibadatelna/permalink/${litomerice}`, `http://digi.soalitomerice.cz/digitalnibadatelna/permalink/${litomerice}`,
].some(portalOk), "adresa bez id knihy, z jiného webu nebo bez https se odmítne");
const bezPomlcek = "1df393a386fb467e8617b664c57b13b3", vd = "https://digi.archives.cz/da/vysledekDetail/";
over(portalOk(vd + bezPomlcek) && [uuid, bezPomlcek, `${uuid}?tab=1`].every(i =>
    funkcniOdkaz(vd + i) === `https://digi.archives.cz/da/permalink/${i.split("?")[0]}`)
  && funkcniOdkaz(vd + opava.replace(/:/g, "%3A")) === `https://digi.archives.cz/da/permalink?xid=${opava}`
  && funkcniOdkaz(`https://digi.soalitomerice.cz/digitalnibadatelna/vysledekDetail/${uuid}`)
    === `https://digi.soalitomerice.cz/digitalnibadatelna/vysledekDetail/${uuid}`,
  "ZA Opava: vysledekDetail se přepíše na trvalý odkaz, i s uuid bez pomlček; jiný portál beze změny");
const zapisOpava = overZapis({ ...zapisMza, url: vd + bezPomlcek, nazev: "Lhota N 1800–1850" }, Number(dnes.slice(0, 4)));
over(teloZapisu([zapisOpava], "Eva Malá", 0).includes(
  `https://digi.archives.cz/da/permalink/${bezPomlcek} Lhota N 1800–1850\n`),
  "zápis z nové knihy ZA Opava: v těle issue je trvalý odkaz");
const zapisLit = overZapis({ ...zapisMza, url: `https://digi.soalitomerice.cz/digitalnibadatelna/permalink/${litomerice}`,
  nazev: "Roudnice N 1784–1850" }, Number(dnes.slice(0, 4)));
over(teloZapisu([zapisLit], "Eva Malá", 0).includes(`permalink/${litomerice} Roudnice N 1784–1850\n333L\t`),
  "zápis z nové knihy SOA Litoměřice: odkaz se starším id je v těle issue celý");
r = await posli("/zapis", zapisDat([{ ...zapisMza, nazev: "Vacenovice" }]));
over(r.kod === 400, "nová kniha bez roků v názvu se odmítne");
r = await posli("/zapis", zapisDat([{ ...zapisN, osoby: "dítě: Jan ```" }]));
over(r.kod === 400, "``` v poli se odmítne");
r = await posli("/zapis", zapisDat([{ ...zapisN, kniha: "vca/neni" }]));
over(r.kod === 400, "kniha, která v indexu není, se odmítne");
r = await posli("/zapis", zapisDat([zapisN], { souhlas: false }));
over(r.kod === 400, "zápis bez souhlasu s licencí se odmítne");
r = await posli("/zapis", zapisDat([zapisN], { model: "Claude" }));
over(r.kod === 400, "model bez effortu se odmítne");
r = await posli("/zapis", zapisDat(Array(51).fill(zapisN)));
over(r.kod === 400, "víc než 50 zápisů najednou se odmítne");
over(pocetIssue() === pred + 1, "odmítnuté zápisy nezaloží issue");
r = await posli("/zapis", zapisDat([zapisN]));
over(r.kod === 429 && pocetIssue() === pred + 1, "denní limit zápisů");

const prosbaDat = (dalsi = {}) => ({ kniha: "vca/abc", snimek: "12L", typ: "N", rok: "1790", poradi: "3",
  osoby: "otec: Václav Novák[?] @admin", poznamka: "hledám kmotra <b>", turnstile: "ok", ...dalsi });
pred = pocetIssue();
r = await posli("/prosba", prosbaDat({ email: "zadatel@example.org", souhlas: true }));
const pi = gh.issues[gh.issues.length - 1];
over(r.kod === 200 && r.data.issue === pi.number && pi.title === "Prosba: vca/abc sn. 12L"
  && pi.labels.map(l => l.name).join() === "prosba", "prosba: issue se štítkem „prosba“");
over(pi.body.startsWith("<!-- prosba-web -->\n<!-- prosba-data: {") && pi.body.includes("| typ a rok | N – narození, křest, 1790 |")
  && pi.body.includes("@\u200badmin") && !pi.body.includes("<b>") && !pi.body.includes("zadatel@example.org")
  && [...env.EMAILY.m.values()].some(v => v.includes("zadatel@example.org")),
  "prosba: data pro web, tabulka bez označení lidí a HTML, e-mail jen v KV");
r = await posli("/prosba", prosbaDat({ rok: String(Number(dnes.slice(0, 4)) - 30) }));
over(r.kod === 400 && r.data.chyba.includes("mladší než 100 let"), "prosba o zápis mladší než 100 let se odmítne");
r = await posli("/prosba", prosbaDat({ rok: "" }));
over(r.kod === 400, "prosba bez roku se odmítne");
r = await posli("/prosba", prosbaDat({ kniha: "", url: "https://jinde.example/1" }));
over(r.kod === 400, "prosba s odkazem na neznámý portál se odmítne");
r = await posli("/prosba", prosbaDat({ poznamka: "x".repeat(301) }));
over(r.kod === 400 && pocetIssue() === pred + 1, "dlouhá poznámka se odmítne");
r = await posli("/prosba", prosbaDat({ kniha: "", url: "https://digi.ceskearchivy.cz/12345", nazev: "Lhota N 1780–1800" }));
over(r.kod === 200 && !/očima|umělé inteligence/.test(gh.issues[gh.issues.length - 1].body), "prosba z DigiArchivu: bez pokynů ke čtení");
r = await posli("/prosba", prosbaDat());
over(r.kod === 429, "denní limit proseb");
env.EMAILY.m.delete(`zapisy:${dnes}`);
r = await posli("/zapis", zapisDat([zapisN], { prosba: pi.number }));
over(r.kod === 200 && gh.issues[gh.issues.length - 1].body.includes(`### Prosba\n\n${pi.number}\n`), "čtení k prosbě: pole Prosba");
r = await posli("/zapis", zapisDat([zapisN], { prosba: i.number }));
over(r.kod === 400, "čtení k issue, které není prosba, se odmítne");
r = await posli("/oznam", { issue: pi.number, udalost: "prosba" }, { hlavicky: { Authorization: "Bearer tajne" } });
over(r.data.odeslano === 1 && gh.emaily[gh.emaily.length - 1].to[0] === "zadatel@example.org"
  && gh.emaily[gh.emaily.length - 1].text.includes("matriky-index/#kniha/vca/abc"), "oznámení prosby: e-mail žadateli s odkazem na knihu");

env.KNIHY_ZA_DEN = "3";
const knihaDat = (dalsi = {}) => ({ kniha: "vca/def", roky: "1750-1800", typ: "NZ", obec: "Lhota",
  poznamka: "hledám <b>předky</b> @x", turnstile: "ok", ...dalsi });
pred = pocetIssue();
r = await posli("/zadost-knihy", knihaDat({ email: "zadatel2@example.org", souhlas: true }));
const ki = gh.issues[gh.issues.length - 1];
over(r.kod === 200 && r.data.nova && r.data.pocet === 1 && ki.title === "Žádost o knihu: vca/def"
  && ki.labels.map(l => l.name).join() === "žádost o knihu", "žádost o celou knihu: nové issue se štítkem");
over(ki.body.startsWith("<!-- zadost-knihy-web -->\n<!-- kniha-data: {")
  && ki.body.includes("| 1750–1800 | narození, křest, úmrtí, pohřeb | Lhota |") && !ki.body.includes("<b>")
  && ki.body.includes("@\u200bx") && !ki.body.includes("zadatel2@"), "žádost o knihu: data, úsek, bez HTML a bez e-mailu");
r = await posli("/zadost-knihy", knihaDat({ roky: "", typ: "", obec: "", poznamka: "", email: "Zadatel2@example.org", souhlas: true }));
over(r.data.issue === ki.number && r.data.pocet === 1 && pocetIssue() === pred + 1, "tentýž e-mail u téže knihy se počítá jednou");
r = await posli("/zadost-knihy", knihaDat({ roky: "1801-1820" }));
over(r.data.issue === ki.number && r.data.pocet === 2 && ki.body.includes("Počet žádostí: **2**") && ki.body.includes("| 1801–1820 |"),
  "další žadatel: počet a jeho úsek v témž issue");
r = await posli("/zadost-knihy", knihaDat({ roky: String(Number(dnes.slice(0, 4)) - 20) }));
over(r.kod === 400, "úsek mladší než 75 let se odmítne");
r = await posli("/zadost-knihy", knihaDat({ kniha: "vca/neni" }));
over(r.kod === 400, "kniha, která v indexu není, se odmítne");
r = await posli("/zadost-knihy", knihaDat({ kniha: "", url: "https://jinde.example/1" }));
over(r.kod === 400, "odkaz na neznámý portál se odmítne");
r = await posli("/zadost-knihy", knihaDat({ kniha: "vca/abc" }));
over(r.kod === 429 && pocetIssue() === pred + 1, "denní limit žádostí o knihy");
r = await posli("/oznam", { issue: ki.number, udalost: "kniha" }, { hlavicky: { Authorization: "Bearer tajne" } });
over(r.data.odeslano === 1 && gh.emaily[gh.emaily.length - 1].to[0] === "zadatel2@example.org"
  && gh.emaily[gh.emaily.length - 1].text.includes("matriky-index/#kniha/vca/def"), "oznámení o knize: e-mail žadateli s odkazem");

const emailu = gh.emaily.length;
r = await posli("/oznam", { issue: i.number, udalost: "pripraveno" }, { hlavicky: { Authorization: "Bearer spatne" } });
over(r.kod === 401 && gh.emaily.length === emailu, "oznámení se špatným tajemstvím se odmítne");
r = await posli("/oznam", { issue: i.number, udalost: "pripraveno" }, { hlavicky: { Authorization: "Bearer tajne" } });
const prvni = gh.emaily.find(e => e.to[0] === "jan@example.org");
over(r.data.odeslano === 1 && prvni && prvni.text.includes("cist.html#cist"),
  "oznámení o připravené knize: e-mail s odkazem");
r = await posli("/oznam", { issue: i.number, udalost: "precteno", ruce: ["r6"] }, { hlavicky: { Authorization: "Bearer tajne" } });
over(r.data.odeslano === 0 && r.data.ponechano === 1, "oznámení pro jinou ruku: e-mail počká");
r = await posli("/oznam", { issue: i.number, udalost: "precteno", ruce: ["r4"] }, { hlavicky: { Authorization: "Bearer tajne" } });
over(r.data.odeslano === 1 && gh.emaily[gh.emaily.length - 1].text.includes("cist.html#vysledek/vca/abc/r4")
  && ![...env.EMAILY.m.keys()].some(x => x.startsWith("ceka:")), "oznámení o přečtené knize: e-mail a adresa smazaná");

// Odpovědi přispěvatelům: žádost o opravu a odmítnutí se správcovým komentářem, přijetí zápisů, oprava dávky z webu.
const AUTH = { hlavicky: { Authorization: "Bearer tajne" } };
const cekajici = issue => [...env.EMAILY.m.keys()].filter(x => x.startsWith(`ceka:${issue}:`)).length;
const posledniEmail = () => gh.emaily[gh.emaily.length - 1];
env.ZAPISY_ZA_DEN = "20";
env.EMAILY.m.delete(`zapisy:${dnes}`);
r = await posli("/zapis", zapisDat([zapisN], { email: "eva@example.org" }));
over(r.kod === 400, "e-mail u zápisu bez vlastního souhlasu se odmítne");
r = await posli("/zapis", zapisDat([zapisN], { email: "eva@example.org", souhlasEmail: 2 }));
const oi = gh.issues[gh.issues.length - 1], klic = r.data.klic;
over(r.kod === 200 && /^[0-9a-f]{32}$/.test(klic) && klic === await klicOpravy(env, oi.number) && cekajici(oi.number) === 1
  && !oi.body.includes("eva@"), "zápis s e-mailem: adresa v KV, klíč k opravě v odpovědi");
r = await posli("/zapis", zapisDat([zapisN], { oprava: oi.number, klic }));
over(r.kod === 400, "oprava dávky bez štítku „k opravě“ se odmítne");
let pocet = gh.emaily.length;
r = await posli("/oznam", { issue: oi.number, udalost: "oprava", text: "U č. 1 je snímek 13, ne 12." }, AUTH);
over(r.data.odeslano === 1 && gh.emaily.length === pocet + 1 && posledniEmail().to[0] === "eva@example.org"
  && posledniEmail().text.includes("U č. 1 je snímek 13") && posledniEmail().text.includes(`cist.html#zapis?oprava=${oi.number}&klic=${klic}`)
  && posledniEmail().text.includes(`github.com/o/r/issues/${oi.number}`) && cekajici(oi.number) === 1,
  "žádost o opravu zápisů: komentář správce, odkaz na opravu, adresa zůstává");
oi.labels.push({ name: "k opravě" });
r = await posli("/zapis", zapisDat([{ ...zapisN, snimek: "13" }], { oprava: oi.number, klic: klic.replace(/.$/, "x") }));
over(r.kod === 403, "oprava s cizím klíčem se odmítne");
pred = pocetIssue();
pocet = gh.komentare.length;
r = await posli("/zapis", zapisDat([{ ...zapisN, snimek: "13" }], { oprava: oi.number, klic, email: "eva@example.org", souhlasEmail: 2 }));
over(r.kod === 200 && r.data.issue === oi.number && pocetIssue() === pred && oi.body.includes("\n13\t1790-03-01")
  && !oi.labels.some(l => l.name === "k opravě") && gh.komentare.length === pocet + 1,
  "oprava dávky: přepsané tělo téhož issue, štítek pryč, komentář pro správce");
pocet = gh.emaily.length;
r = await posli("/oznam", { issue: oi.number, udalost: "prijato" }, AUTH);
over(r.data.odeslano === 1 && gh.emaily.length === pocet + 1 && posledniEmail().subject === "Vaše zápisy jsou v indexu"
  && cekajici(oi.number) === 0, "přijaté zápisy: jedna zpráva na adresu a adresa smazaná");

r = await posli("/zapis", zapisDat([zapisN], { email: "eva@example.org", souhlasEmail: 2 }));
const ni = gh.issues[gh.issues.length - 1];
env.EMAILY.m.set(`ceka:${ni.number}:prijato:stare`, JSON.stringify({ email: "stary@example.org" }));
pocet = gh.emaily.length;
r = await posli("/oznam", { issue: ni.number, udalost: "neprijato", text: "x".repeat(6000) }, AUTH);
over(r.data.odeslano === 1 && gh.emaily.length === pocet + 1 && posledniEmail().to[0] === "eva@example.org"
  && posledniEmail().text.includes("x".repeat(5000)) && !posledniEmail().text.includes("x".repeat(5001))
  && cekajici(ni.number) === 1, "odmítnutí: komentář zkrácený, adresa smazaná; starší souhlas tuto zprávu nedostane");

r = await posli("/prepis", { kniha: "vca/abc", ruka: "r4", issue: i.number, jmeno: "Eva", prepis: tsv, turnstile: "ok",
  email: "eva@example.org", souhlas: 2 });
env.EMAILY.m.set(`ceka:${i.number}:pripraveno:cekajici`, JSON.stringify({ email: "cekam@example.org", souhlas: 2 }));
pocet = gh.emaily.length;
r = await posli("/oznam", { issue: i.number, udalost: "oprava" }, AUTH);
over(r.data.odeslano === 1 && gh.emaily.length === pocet + 1 && posledniEmail().text.includes("cist.html#oprava/vca/abc/r4")
  && !posledniEmail().text.includes("Správce píše"), "žádost o opravu přepisu: jen kdo přepsal; bez komentáře jen odkazy");
r = await posli("/prosba", prosbaDat({ email: "zadatel@example.org", souhlas: 2 }));
env.EMAILY.m.delete(`prosby:${dnes}`);
r = await posli("/prosba", prosbaDat({ email: "zadatel@example.org", souhlas: 2 }));
const qi = gh.issues[gh.issues.length - 1];
r = await posli("/oznam", { issue: qi.number, udalost: "oprava", text: "Který snímek?" }, AUTH);
over(posledniEmail().text.includes("Který snímek?") && posledniEmail().text.includes("komentářem na GitHubu")
  && !posledniEmail().text.includes("Opravit a znovu odeslat"), "dotaz k prosbě: bez odkazu na formulář opravy");

env.PREPISY_ZA_DEN = "1";
pocet = gh.komentare.length;
r = await posli("/prepis", { kniha: "vca/abc", ruka: "r4", issue: i.number, jmeno: "Eva", prepis: tsv, turnstile: "ok" });
over(r.kod === 429 && gh.komentare.length === pocet, "denní limit přepisů");
env.ZADOSTI_ZA_DEN = "0";
r = await posli("/zadost", { kniha: "vca/abc", turnstile: "ok", email: "a@b.cz", souhlas: 2 });
const bez = await posli("/zadost", { kniha: "vca/abc", turnstile: "ok" });
over(r.kod === 429 && bez.data.stav === "uz-cte", "e-mail k běžící knize se počítá do denního limitu, žádost bez e-mailu ne");

over(jmeno("<script>alert(1)</script>") === "script alert script", "jméno jen z písmen");
over(jmeno("1 2 3") === "", "jméno bez písmen je prázdné");
over(pkcs8("-----BEGIN PRIVATE KEY-----\nAAEC\n-----END PRIVATE KEY-----").length === 3, "klíč PKCS#8 zůstane, jak je");
let vyhozeno = false;
try { overPrepis("radek\tucel\ttext\n" + "x\n".repeat(600)); } catch { vyhozeno = true; }
over(vyhozeno, "přepis nad 500 řádků se odmítne");

console.log(chyb ? `\n${chyb} chyb` : "\nvšechno prošlo");
process.exit(chyb ? 1 : 0);
