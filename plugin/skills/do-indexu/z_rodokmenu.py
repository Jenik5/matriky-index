"""Zápisy přečtené při práci na rodokmenu (skill rodokmen, sarsonj/rodokmen-skill) do indexu matrik.

    python -I z_rodokmenu.py modely <projekt>                     kterými modely a efforty se v projektu četlo
    python -I z_rodokmenu.py navrh <projekt> --jmeno "Jan Novák" --model claude-opus-5-5/high
                                                                  pracovni/do-indexu/zapisy.jsonl k doplnění
    python -I z_rodokmenu.py vzorek <projekt>                     zápisy k ověření čtení na výřezech před odesláním
    python -I z_rodokmenu.py zapis <projekt> --index <klon indexu>   doplněné zápisy do precteno.tsv v klonu
    python -I z_rodokmenu.py formular <projekt>                   totéž jako text do formuláře „Nové čtení“

Z projektu čte jen data/zaznamy.json (svazek, snímek, druh, datum, cetl), data/svazky.json (odkaz na knihu) a z
data/prepisy.json doslovný přepis `orig`. Nikdy nečte osoby.py, překlad `cs` ani `shrnuti`: to jsou závěry a
výklady rodokmenu a do veřejného indexu nepatří. Výřezy vyrezy/<klíč>.jpg jen vypíše příkaz vzorek k ověření čtení na
tomto počítači, do indexu nejdou. Zápisy mladší než 100 let (narození) nebo 75 let (sňatky, úmrtí) vynechá. Pole obec,
osoby, ostatni a jistota doplní Claude jen z doslovného textu (SKILL.md, krok 4).
Stav (co už odešlo) je v <projekt>/pracovni/do-indexu/odeslano.json. Stačí standardní knihovna Pythonu.
"""
import argparse
import collections
import datetime
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")   # konzole Windows neumí češtinu v cp1252

WEB = os.environ.get("MATRIKY_WEB", "https://pe-pan.github.io/matriky-index").rstrip("/")
HLAVICKA = ["snimek", "datum", "typ", "obec", "osoby", "ostatni", "jistota", "cetl", "odkaz", "text"]
LHUTA = {"N": 100, "O": 75, "Z": 75}   # jako tools/kontrola.py indexu (rok zápisu proti letošku)
JISTOTA = ("vysoká", "střední", "nízká")
ZNACKA_DATA = "COMMITDATE "   # řádek s datem v git log -p; žádný řádek diffu takhle nezačíná
MODEL = re.compile(r"^[a-z][a-z0-9.-]+/(none|minimal|low|medium|high|xhigh|max|neuvedeno|\d+)$")
# Nástroje, ve kterých model běží; index chce id modelu.
NASTROJE = {"antigravity", "chatgpt", "claude-code", "codex", "copilot", "cursor", "gemini-cli", "perplexity", "windsurf"}
# Konec řádku nebo buňky v `orig`: nový řádek, svislítko a lomítko s mezerami z obou stran („31/10 1913“ konec není).
KONEC_RADKU = re.compile(r"[\n|]|(?:^|(?<=\s))/(?=\s|$)")

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
# starší id knihy <počítač>:<běh>:<čas>:<počitadlo> v badatelnách ZA Opava a SOA Litoměřice
STARSI_ID = r"-?[0-9a-f]+:-?[0-9a-f]+:[0-9a-f]+:-?[0-9a-f]+"
# novější knihy ZA Opava mají v adrese uuid bez pomlček
UUID_ZAOPAVA = r"[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}"


def slozka_z_id(i):
    """Složka nové knihy podle docs/FORMAT.md indexu („Kniha podle id v adrese“), stejně jako klic_knihy
    v tools/kontrola.py: u uuid prvních 8 znaků, u staršího id čas a počitadlo i s minus."""
    return "-".join(i.lower().split(":")[2:]) if ":" in i else i[:8].lower()


# (archiv, vzor odkazu, složka z id, kanonická url). Plugin běží i bez klonu indexu, proto má vzory vlastní; odpovídají
# tools/z_issue.py a tools/kontrola.py indexu.
PORTALY = [
    ("soapraha", re.compile(r"ebadatelna\.soapraha\.cz/(?:d/|pages/MatrikaPage/matrikaId/)(\d+)"),
     lambda i: i, "https://ebadatelna.soapraha.cz/pages/MatrikaPage/matrikaId/{}"),
    ("mza", re.compile(r"mza\.cz/actapublica/matrika/detail/(\d+)"),
     lambda i: i, "https://www.mza.cz/actapublica/matrika/detail/{}"),
    ("familysearch", re.compile(r"familysearch\.org/(?:[a-z]{2}/)?search/film/(\d{6,9})"),
     lambda i: i.zfill(9), "https://www.familysearch.org/search/film/{}"),
    ("portafontium", re.compile(r"portafontium\.eu/register/(soap-pn/[a-z0-9]+(?:-[a-z0-9]+)*)(?=[/?#]|$)"),
     lambda i: i.split("/")[1], "https://www.portafontium.eu/register/{}"),
    ("soatrebon", re.compile(r"digi\.ceskearchivy\.cz/(\d+)(?=[/?#]|$)"),
     lambda i: i, "https://digi.ceskearchivy.cz/{}"),
    ("vca", re.compile(rf"aron\.vychodoceskearchivy\.cz/apu/({UUID})", re.I),
     slozka_z_id, "https://aron.vychodoceskearchivy.cz/apu/{}"),
    ("zaopava", re.compile(rf"digi\.archives\.cz/da/(?:permalink\?xid=|permalink/|vysledekDetail/|entityDetail/)"
                           rf"({UUID_ZAOPAVA}|{STARSI_ID})", re.I),
     slozka_z_id, "https://digi.archives.cz/da/permalink/{}"),
    ("soalitomerice", re.compile(rf"digi\.soalitomerice\.cz/digitalnibadatelna/(?:permalink|vysledekDetail)/"
                                 rf"({UUID}|{STARSI_ID})", re.I),
     slozka_z_id, "https://digi.soalitomerice.cz/digitalnibadatelna/permalink/{}"),
    ("ahmp", re.compile(r"(?:digi|katalog)\.ahmp\.cz/pragapublica/permalink\?xid=([0-9a-f]{32})", re.I),
     lambda i: i[:8].lower(), "https://katalog.ahmp.cz/pragapublica/permalink?xid={}"),
]
MESICE = {m: i for i, ms in enumerate(
    [("ledna", "leden", "januar", "jan"), ("února", "unora", "únor", "februar", "feb"), ("března", "brezna", "březen", "marz", "mar"),
     ("dubna", "duben", "april", "apr"), ("května", "kvetna", "květen", "mai", "may"), ("června", "cervna", "červen", "juni", "jun"),
     ("července", "cervence", "červenec", "juli", "jul"), ("srpna", "srpen", "august", "aug"),
     ("září", "zari", "september", "sep"), ("října", "rijna", "říjen", "oktober", "okt", "oct"),
     ("listopadu", "listopad", "november", "nov"), ("prosince", "prosinec", "dezember", "dec")], 1) for m in ms}


def id_z_odkazu(text):
    text = re.sub("%3a", ":", text or "", flags=re.I)   # starší id s dvojtečkami zakódovanými v adrese
    for archiv, vzor, slozka, url in PORTALY:
        if m := vzor.search(text):
            ident = m[1].zfill(9) if archiv == "familysearch" else m[1].lower()
            adresa = url.format(ident)
            if archiv == "zaopava":
                if ":" in ident:   # starší id badatelna najde jen jako xid
                    adresa = adresa.replace("permalink/", "permalink?xid=")
                else:
                    ident = ident.replace("-", "")   # tatáž kniha s pomlčkami i bez nich
            return archiv, ident, slozka(m[1]), adresa
    return None


def funkcni_odkaz(odkaz):
    """Odkaz ZA Opava s vysledekDetail, který badatelna neotevře, na trvalý odkaz; jiný text beze změny."""
    if re.search(r"digi\.archives\.cz/da/vysledekDetail/", odkaz, re.I) and (z := id_z_odkazu(odkaz)):
        return z[3]
    return odkaz


def roky_knihy(nazev, roky=None):
    """Rozsah let knihy „od–do“ z jejího názvu. Nepočítají se čísla, která roky nejsou (signatura, inventární číslo,
    číslo knihy), ani roky rejstříku za názvem knihy. Má-li název roky jen v poli `roky` svazku, vezmou se z něj."""
    t = re.sub(r"(?i)sign\.:?\s+[^\s,(]+|(?:poř\.\s?)?č\.(?: knihy)?\s*\d+|\bkn(?:\.|iha)\s*(?:č\.?\s*)?\d+"
               r"|\binv\.(?: č\.)?\s*\d+|\bid\s+\d+|\bkód\s+\w+", " ", str(nazev or ""))
    vzor = r"(?<!\d)(1[5-9]\d{2})(?!\d)"
    nalezene = re.findall(vzor, re.split(r"(?i)\b(?:rejstřík|index)", t)[0]) or re.findall(vzor, t)
    if not nalezene and roky:
        nalezene = re.findall(vzor, " ".join(map(str, roky.values() if isinstance(roky, dict) else [roky])))
    if not nalezene:
        return ""
    od, do = min(nalezene), max(nalezene)
    return od if od == do else f"{od}–{do}"


def stahni_json(cesta):
    req = urllib.request.Request(f"{WEB}/{cesta}", headers={"User-Agent": "matriky-index z_rodokmenu.py"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def knihy_indexu(klon=None):
    """{(archiv, id na portálu): složka} knih indexu: z klonu (kniha.yaml), jinak z data/knihy.json webu."""
    znamo = {}
    if klon:
        for ky in Path(klon, "knihy").glob("*/*/kniha.yaml"):
            m = re.search(r"(?m)^url:\s*['\"]?(\S+?)['\"]?\s*$", ky.read_text(encoding="utf-8"))
            if m and (z := id_z_odkazu(m[1])) and z[0] == ky.parent.parent.name:
                znamo.setdefault((z[0], z[1]), ky.parent.name)
        return znamo
    for k in stahni_json("data/knihy.json"):
        if (z := id_z_odkazu(k.get("url"))) and z[0] == k.get("archiv"):
            znamo.setdefault((z[0], z[1]), k.get("kniha"))
    return znamo


def nacti(projekt, jmeno, vychozi):
    p = Path(projekt, "data", jmeno)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else vychozi


def text_z_orig(orig):
    """Doslovný přepis rodokmenu (`orig`) na sloupec text indexu: bez názvů sloupců [Datum], nejisté (?) → [?],
    nečitelné […] → …, každý řádek přepisu (u tabulky buňka) končí |."""
    radky = []
    for r in KONEC_RADKU.split((orig or "").replace("\r", "")):
        r = re.sub(r"\[(?:…|\.\.\.)\]", "…", r)
        r = re.sub(r"^\s*\[[^\]?…]{1,60}\]\s*:?\s*", "", r)   # [Otec] na začátku řádku je název sloupce
        r = re.sub(r"\s*\(\?\)", "[?]", r)
        r = " ".join(r.split())
        if r:
            radky.append(r)
    return "|".join(radky)


def bez_koncu(text):
    """Delší text bez jediného konce řádku, na který kontrola indexu upozorní."""
    return len(text) > 100 and "|" not in text


def chyba_modelu(model):
    """Proč `model` do cetl nepatří; prázdné, když je to id modelu/effort. Id má v sobě číslici nebo pomlčku, jinak by
    ho index (tools/cteni.py) vzal za jméno čtenáře."""
    if not MODEL.match(model):
        return f"„{model}“ není id modelu/effort, např. claude-opus-5-5/high (index chce vědět, čím se četlo)"
    ident = model.split("/")[0]
    if ident in NASTROJE or not re.search(r"[\d-]", ident):
        return (f"„{ident}“ je nástroj, ne model; uveď id modelu, který v něm četl (ukáže ho výběr modelu v nástroji), "
                "a neznámý effort jako /neuvedeno")
    return ""


def datum_iso(text):
    t = (text or "").lower()
    if m := re.search(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(1\d{3})", t):
        d, mes, rok = int(m[1]), int(m[2]), m[3]
        return f"{rok}-{mes:02d}-{d:02d}" if 1 <= mes <= 12 and 1 <= d <= 31 else rok
    if m := re.search(r"(?:(\d{1,2})\.\s*)?([a-záčďéěíňóřšťúůýž]+)\s+(1\d{3})", t):
        if m[2] in MESICE:
            return f"{m[3]}-{MESICE[m[2]]:02d}" + (f"-{int(m[1]):02d}" if m[1] and 1 <= int(m[1]) <= 31 else "")
    roky = re.findall(r"(?<!\d)(1\d{3})(?!\d)", t)
    return ("~" if "~" in t or "kolem" in t else "") + roky[-1] if roky else ""


def snimek_a_poznamka(snimek):
    s = str(snimek or "").strip()
    m = re.match(r"^0*(\d+)\s*([LR])?(?![A-Za-z0-9])\s*[,;]?\s*(.*)$", s)
    if not m:
        return "", s
    return m[1] + (m[2] or ""), m[3].strip(" ()")


def ctenar(cetl):
    """Čtenář jako ho bere index: jméno před „ + “ (bez jména model), bez data a poznámek v závorce. Řádek téhož
    zápisu od téhož čtenáře je pro index duplicita (i z tools/sdileni.py skillu rodokmen)."""
    s = re.sub(r"\([^)]*\)|\d{4}-\d{2}-\d{2}|,?\s*ověřil.*$", " ", cetl or "")
    return " ".join((s.split(" + ")[0] if " + " in s else s).lower().split())


def data_cteni(projekt):
    """{klíč zápisu: datum, kdy přibyl do zaznamy.json} podle historie gitu projektu (je-li v gitu)."""
    try:
        log = subprocess.run(["git", "-C", str(projekt), "log", "--reverse", "-p", f"--format={ZNACKA_DATA}%ad", "--date=short",
                              "--", "data/zaznamy.json"], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=120).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    data, den = {}, None
    for r in log.splitlines():
        if r.startswith(ZNACKA_DATA):
            den = r[len(ZNACKA_DATA):].strip()
        elif r.startswith("+") and den:
            for k in re.findall(r'"klic"\s*:\s*"([^"]+)"', r):
                data.setdefault(k, den)
    return data


def stav_cesta(projekt):
    return Path(projekt, "pracovni", "do-indexu")


def odeslano(projekt):
    p = stav_cesta(projekt) / "odeslano.json"
    return set(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else set()


def cmd_modely(a):
    """Model a effort z historie sezení Claude Code ve složce projektu (~/.claude/projects/<cesta>/*.jsonl)."""
    slozka = re.sub(r"[^A-Za-z0-9]", "-", str(Path(a.projekt).resolve()))
    koren = Path.home() / ".claude" / "projects"
    kandidati = [d for d in koren.glob("*") if d.name.lower() == slozka.lower() or d.name.lower().startswith(slozka.lower() + "-")]
    pocty, dny = collections.Counter(), collections.defaultdict(set)
    for d in kandidati:
        for f in d.rglob("*.jsonl"):
            effort = ""
            for r in f.open(encoding="utf-8", errors="replace"):
                if m := re.search(r'"effort"\s*:\s*"(\w+)"', r):
                    effort = m[1]
                if '"type":"assistant"' in r.replace(" ", "") and (m := re.search(r'"model"\s*:\s*"(claude-[a-z0-9.-]+)"', r)):
                    k = re.sub(r"-20\d{6}$", "", m[1]) + "/" + (effort or "?")
                    pocty[k] += 1
                    if t := re.search(r'"timestamp"\s*:\s*"(\d{4}-\d{2}-\d{2})', r):
                        dny[k].add(t[1])
    if not pocty:
        print(f"V {koren} jsem k projektu nenašel záznamy sezení; zeptej se uživatele, kterým modelem a effortem četl.")
        return 0
    print("Odpovědi modelů v sezeních projektu (model/effort: počet, dny):")
    for k, n in pocty.most_common():
        print(f"  {k}: {n}, {min(dny[k], default='?')} – {max(dny[k], default='?')}")
    print("Effort „?“ = v záznamu sezení chybí. Čtecí pomocníci (subagenti) mají vlastní soubory ve složce subagents/.")
    return 0


def cmd_navrh(a):
    if proc := chyba_modelu(a.model):
        sys.exit(f"--model: {proc}")
    zaznamy, svazky, prepisy = nacti(a.projekt, "zaznamy.json", []), nacti(a.projekt, "svazky.json", {}), \
        nacti(a.projekt, "prepisy.json", {})
    znamo, hotove, kdy = knihy_indexu(a.index), odeslano(a.projekt), data_cteni(a.projekt)
    letos = datetime.date.today().year
    cesta = stav_cesta(a.projekt) / "zapisy.jsonl"
    rozpracovane = {}
    if cesta.exists():
        rozpracovane = {d["klic"]: d for d in (json.loads(r) for r in cesta.read_text(encoding="utf-8").splitlines() if r.strip())}
    vynechane, vystup, nove_knihy = collections.Counter(), [], {}
    for z in zaznamy:
        klic = z.get("klic")
        if not klic or klic in hotove:
            vynechane["už odeslané" if klic in hotove else "bez klíče"] += 1
            continue
        d = rozpracovane.get(klic)
        if d and d.get("_orig") == (prepisy.get(klic) or {}).get("orig"):   # opravený přepis se doplňuje znovu
            vystup.append({**d, "text": text_z_orig(d["_orig"])})
            continue
        typ = z.get("druh")
        if typ not in LHUTA:
            vynechane[f"druh {typ or '?'} (index z rodokmenu bere N, O, Z)"] += 1
            continue
        orig = (prepisy.get(klic) or {}).get("orig")
        if not orig:
            vynechane["bez doslovného přepisu (orig)"] += 1
            continue
        sv = svazky.get(z.get("svazek")) or {}
        odkaz = id_z_odkazu(sv.get("url"))
        if not odkaz:
            vynechane["kniha z archivu, který index nerozpozná"] += 1
            continue
        archiv, ident, slozka, url = odkaz
        kniha = znamo.get((archiv, ident)) or slozka
        if (archiv, ident) not in znamo and kniha in {k for (a, _), k in znamo.items() if a == archiv}:
            vynechane["složka knihy je v indexu obsazená jinou knihou"] += 1
            continue
        datum = datum_iso(z.get("datum"))
        rok = int(re.findall(r"1\d{3}", datum)[-1]) if datum else None
        if rok is None or rok > letos - LHUTA[typ]:
            vynechane["mladší než lhůta nebo bez roku" if rok else "datum bez roku"] += 1
            continue
        snimek, pozn = snimek_a_poznamka(z.get("snimek"))
        if not snimek:
            vynechane["bez čísla snímku"] += 1
            continue
        if (archiv, ident) not in znamo:
            nove_knihy[f"{archiv}/{kniha}"] = {"archiv": archiv, "kniha": kniha, "url": url,
                                               "nazev": " ".join(str(sv.get("svazek") or "").split())[:200],
                                               "roky": sv.get("roky") or {}}
        den = kdy.get(klic)
        vlastni = str(z.get("cetl") or "").strip()   # model/effort a datum, zapsané při čtení (rodokmen ≥ s polem cetl)
        if re.match(r"^\S+ \d{4}-\d{2}-\d{2}$", vlastni) and not chyba_modelu(vlastni.split()[0]):
            cetl = f"{a.jmeno + ' + ' if a.jmeno else ''}{vlastni}"
        else:
            cetl = f"{a.jmeno + ' + ' if a.jmeno else ''}{a.model} " + (
                den if den else f"{datetime.date.today().isoformat()} (z rodokmenu, datum čtení neznámé)")
        vystup.append({"klic": klic, "archiv": archiv, "kniha": kniha, "snimek": snimek, "datum": datum, "typ": typ,
                       "obec": "", "osoby": "", "ostatni": pozn, "jistota": "", "cetl": cetl, "text": text_z_orig(orig),
                       "_orig": orig})
    cesta.parent.mkdir(parents=True, exist_ok=True)
    cesta.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in vystup), encoding="utf-8")
    (cesta.parent / "nove_knihy.json").write_text(json.dumps(nove_knihy, ensure_ascii=False, indent=1), encoding="utf-8")
    chybi = sum(1 for d in vystup if not (d.get("osoby") and d.get("jistota")))
    print(f"{cesta}: {len(vystup)} zápisů, z toho {chybi} k doplnění (obec, osoby, ostatni, jistota jen z textu)")
    for duvod, n in vynechane.most_common():
        print(f"  vynecháno {n}: {duvod}")
    if n := sum(bez_koncu(d["text"]) for d in vystup):
        print(f"  bez konců řádků {n}: přepis je v jednom kuse; kontrola indexu na ně jen upozorní, konce nedoplňuj odhadem")
    if nove_knihy:
        print(f"  nové knihy v indexu ({len(nove_knihy)}): {', '.join(sorted(nove_knihy))} (nove_knihy.json)")
    return 0


def pripravene(projekt):
    cesta = stav_cesta(projekt) / "zapisy.jsonl"
    if not cesta.exists():
        sys.exit("nejdřív z_rodokmenu.py navrh")
    zapisy = [json.loads(r) for r in cesta.read_text(encoding="utf-8").splitlines() if r.strip()]
    hotove, chyby = [], []
    for d in zapisy:
        if not (d.get("osoby") and d.get("jistota")):
            continue   # nedoplněné zůstanou v souboru na příště
        if d["jistota"].split(" ")[0] not in JISTOTA:
            chyby.append(f"{d['klic']}: jistota {d['jistota']!r}")
        elif "|" in "".join(d.get(k, "") for k in ("obec", "osoby", "ostatni")):
            chyby.append(f"{d['klic']}: znak | patří jen do textu")
        else:
            hotove.append(d)
    for c in chyby:
        print("chyba:", c)
    return zapisy, hotove


def cmd_vzorek(a):
    """Zápisy k ověření čtení: z každé skupiny (model a effort) 5, z větší než 50 zápisů 10, rovnoměrně od nejstaršího
    po nejmladší. Vypíše jen klíč a výřez, aby ověřující četl bez znalosti přepisu; další volání vybere jiné zápisy."""
    _, hotove = pripravene(a.projekt)
    stav = stav_cesta(a.projekt) / "vzorek.json"
    overene = set(json.loads(stav.read_text(encoding="utf-8"))) if stav.exists() else set()
    skupiny, bez_vyrezu = collections.defaultdict(list), collections.Counter()
    for d in hotove:
        m = re.search(r"\S+/\w+", d["cetl"])
        skupina = m[0] if m else d["cetl"]
        if not (vyrez := Path(a.projekt, "vyrezy", d["klic"] + ".jpg")).exists():
            bez_vyrezu[skupina] += 1
        elif d["klic"] not in overene:
            skupiny[skupina].append((d["datum"].lstrip("~"), d["klic"], vyrez))
    for skupina, zapisy in sorted(skupiny.items()):
        zapisy.sort()
        n = min(len(zapisy), 5 if len(zapisy) <= 50 else 10)
        vybrane = [zapisy[round(i * (len(zapisy) - 1) / max(n - 1, 1))] for i in range(n)]
        print(f"{skupina}: {n} z {len(zapisy)} zápisů")
        for _, klic, vyrez in vybrane:
            print(f"  {klic}\t{vyrez.resolve()}")
            overene.add(klic)
    for skupina, n in sorted(bez_vyrezu.items()):
        print(f"{skupina}: {n} zápisů bez výřezu ve vyrezy/, ty ověřit nejde")
    if not skupiny:
        print("Není co ověřit (žádný doplněný a ještě neověřený zápis s výřezem).")
    stav.write_text(json.dumps(sorted(overene), ensure_ascii=False), encoding="utf-8")
    return 0


def radek(d):
    d = {**d, "odkaz": funkcni_odkaz(str(d.get("odkaz") or ""))}
    return "\t".join(" ".join(str(d.get(s) or "").split()) for s in HLAVICKA)


def cmd_zapis(a):
    _, hotove = pripravene(a.projekt)
    klon = Path(a.index)
    if not (klon / "tools" / "kontrola.py").exists():
        sys.exit(f"{klon} není klon indexu matrik")
    nove_knihy = json.loads((stav_cesta(a.projekt) / "nove_knihy.json").read_text(encoding="utf-8"))
    pridano, stejne, knihy = [], 0, set()
    for d in hotove:
        slozka = klon / "knihy" / d["archiv"] / d["kniha"]
        ky = slozka / "kniha.yaml"
        if not ky.exists():
            k = nove_knihy.get(f"{d['archiv']}/{d['kniha']}")
            if not k:
                print(f"{d['klic']}: kniha {d['archiv']}/{d['kniha']} v klonu není a navrh ji nezná; spusť navrh znovu s --index")
                continue
            slozka.mkdir(parents=True, exist_ok=True)
            pole = {"archiv": k["archiv"], "kniha": k["kniha"], "nazev": k["nazev"] or k["kniha"],
                    "roky": roky_knihy(k["nazev"], k.get("roky")), "url": k["url"],
                    "obsah": "snímek = číslo snímku na portálu",
                    "poznamka": "zápisy přečtené při práci na rodokmenu; jen vybrané zápisy, ne celá kniha"}
            ky.write_text("".join(f"{p}: {json.dumps(h, ensure_ascii=False)}\n" for p, h in pole.items() if h),
                          encoding="utf-8")
        tsv = slozka / "precteno.tsv"
        with open(tsv, encoding="utf-8", newline="") if tsv.exists() else open(os.devnull, encoding="utf-8") as f:
            obsah = f.read()
        radky = obsah.splitlines()
        if any(r.split("\t")[:3] == [d["snimek"], d["datum"], d["typ"]] and len(r.split("\t")) > 7
               and ctenar(r.split("\t")[7]) == ctenar(d["cetl"]) for r in radky[1:]):
            stejne += 1
            pridano.append(d["klic"])   # už v indexu od téhož čtenáře: odeslané
            continue
        # existující řádky zůstanou znak po znaku stejné; jen hlavičce bez sloupce text se text připíše
        if not obsah:
            obsah = "\t".join(HLAVICKA) + "\n"
        elif radky[0].rstrip("\r").split("\t")[-1] == "odkaz":
            konec = len(radky[0].rstrip("\r"))
            obsah = obsah[:konec] + "\ttext" + obsah[konec:]
        konec_radku = "\r\n" if "\r\n" in obsah else "\n"
        if not obsah.endswith("\n"):
            obsah += konec_radku
        with open(tsv, "w", encoding="utf-8", newline="") as f:
            f.write(obsah + radek(d) + konec_radku)
        pridano.append(d["klic"])
        knihy.add(f"{d['archiv']}/{d['kniha']}")
    (stav_cesta(a.projekt) / "k_odeslani.json").write_text(json.dumps(pridano, ensure_ascii=False), encoding="utf-8")
    print(f"Do klonu {klon}: {len(pridano) - stejne} nových řádků v {len(knihy)} knihách ({', '.join(sorted(knihy))}); "
          f"{stejne} už v indexu od téhož čtenáře. Dál: commit, python tools/kontrola.py --zmeny upstream/main, pull "
          f"request; po odeslání z_rodokmenu.py hotovo {a.projekt}")
    pf = sorted(k.split("/")[1] for k in knihy if k.startswith("portafontium/")
                and not (klon / "knihy" / k / "snimky.tsv").exists())
    if pf:
        print(f"Před commitem v klonu (seznam snímků knih, podle něj kontrola ověří čísla snímků): "
              f"python tools/scan/pf_snimky.py {' '.join(pf)}")
    return 0


def cmd_hotovo(a):
    k = stav_cesta(a.projekt) / "k_odeslani.json"
    if not k.exists():
        sys.exit("není co označit (nejdřív zapis nebo formular)")
    hotove = odeslano(a.projekt) | set(json.loads(k.read_text(encoding="utf-8")))
    (stav_cesta(a.projekt) / "odeslano.json").write_text(json.dumps(sorted(hotove), ensure_ascii=False), encoding="utf-8")
    zapisy = stav_cesta(a.projekt) / "zapisy.jsonl"
    zbyle = [r for r in zapisy.read_text(encoding="utf-8").splitlines() if r.strip() and json.loads(r)["klic"] not in hotove]
    zapisy.write_text("".join(r + "\n" for r in zbyle), encoding="utf-8")
    k.unlink()
    print(f"Odesláno celkem {len(hotove)} zápisů; v zapisy.jsonl zůstává {len(zbyle)} nedoplněných.")
    return 0


def cmd_formular(a):
    _, hotove = pripravene(a.projekt)
    nove_knihy = json.loads((stav_cesta(a.projekt) / "nove_knihy.json").read_text(encoding="utf-8"))
    po_knihach = collections.defaultdict(list)
    for d in hotove:
        po_knihach[f"{d['archiv']}/{d['kniha']}"].append(d)
    cetl = {d["cetl"] for d in hotove}
    if len(cetl) > 1:
        print(f"pozor: formulář má jedno pole „Kdo a čím četl“, zápisy mají {len(cetl)} různých; pošli je po skupinách")
    casti = []
    for k, zapisy in sorted(po_knihach.items()):
        n = nove_knihy.get(k)
        casti.append(f"{n['url']} {n['nazev']}" if n else k)
        casti += ["\t".join(" ".join(str(d.get(s) or "").split())
                            for s in ("snimek", "datum", "typ", "obec", "osoby", "ostatni", "jistota", "text"))
                  for d in zapisy]
    cil = stav_cesta(a.projekt) / "nove_cteni.txt"
    cil.write_text("\n".join(casti) + "\n", encoding="utf-8")
    (stav_cesta(a.projekt) / "k_odeslani.json").write_text(json.dumps([d["klic"] for d in hotove]), encoding="utf-8")
    print(f"{cil}: {len(hotove)} zápisů z {len(po_knihach)} knih pro pole „Knihy a zápisy“; „Kdo a čím četl“: "
          f"{'; '.join(sorted(cetl))}\nFormulář: https://github.com/pe-pan/matriky-index/issues/new?template=nove-cteni.yml "
          f"(po odeslání z_rodokmenu.py hotovo)")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="prikaz", required=True)
    for jmeno, f in (("modely", cmd_modely), ("navrh", cmd_navrh), ("vzorek", cmd_vzorek), ("zapis", cmd_zapis),
                     ("formular", cmd_formular),
                     ("hotovo", cmd_hotovo)):
        p = sub.add_parser(jmeno)
        p.add_argument("projekt", help="složka projektu rodokmenu (ta s data/zaznamy.json)")
        p.set_defaults(f=f)
        if jmeno == "navrh":
            p.add_argument("--jmeno", default="", help="jak uvést čtenáře v cetl; prázdné = jen model a datum")
            p.add_argument("--model", required=True, help="čím se četlo: id modelu/effort, např. claude-opus-5-5/high")
            p.add_argument("--index", help="klon indexu (jinak se knihy hledají v data/knihy.json na webu)")
        if jmeno == "zapis":
            p.add_argument("--index", required=True, help="klon (fork) indexu matrik")
    a = ap.parse_args()
    if not Path(a.projekt, "data").is_dir():
        sys.exit(f"{a.projekt}: chybí složka data/ projektu rodokmenu")
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
