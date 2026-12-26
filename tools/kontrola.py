"""Kontrola dat v knihy/: formát souborů, povinná pole a ochrana žijících lidí.

    python tools/kontrola.py                 # celý index
    python tools/kontrola.py --zmeny main    # jen knihy změněné proti větvi main, zákaz mazání řádků a přísná
                                             # pravidla pro přidané řádky precteno.tsv (datum, jistota, sloupce);
                                             # vidí jen commitnuté změny

Chyby (ukončí s kódem 1) zastaví pull request a opravuje je autor. Body k posouzení (jen s --zmeny) nic nezamítají:
pull request s nimi projde správce, bez nich se u ověřeného přispěvatele sloučí sám. Body pro informaci a varování jen
upozorňují.
Spouští ji GitHub Action u každého pull requestu. Přísná pravidla platí jen pro přidané řádky: starší řádky indexu je
nesplňují a měnit se nesmějí.
"""
import argparse
import collections
import csv
import datetime
import functools
import re
import subprocess
import sys
from pathlib import Path

import yaml

# Kontrola běží s -I (nástroje z main na datech pull requestu); sdílené funkce bere ze své vlastní složky.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cteni import MODEL_EFFORT, PRODUKT, _tvar, ctenar, kdo_cetl, lide_v_cetl, muzske_jmeno  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KNIHY = ROOT / "knihy"
HLAVICKY = {
    "precteno.tsv": ["snimek", "datum", "typ", "obec", "osoby", "ostatni", "jistota", "cetl", "odkaz", "text"],
    "ocr-pero.tsv": ["snimek", "soubor", "strana", "radek", "x", "y", "sirka", "vyska", "jistota", "text"],
    "stranky.tsv": ["snimek", "soubor", "sirka_obrazku", "vyska_obrazku", "radku"],
    "opravy.tsv": ["snimek", "soubor", "strana", "x", "y", "sirka", "vyska", "puvodne", "spravne", "kdo", "jistota"],
    "vyklad.tsv": ["snimek", "datum", "udaj", "napsano", "spravne", "doklady", "kdo", "jistota"],
    "snimky.tsv": ["snimek", "soubor"],
    "doladeni.tsv": ["datum", "ruka", "useky", "trenink", "kontrola", "doladeny", "startovni", "tuzka", "jina_cteni",
                     "naskok", "vysledek", "cteni", "start", "prepsal", "poznamka"],
    "prepisy-radku.tsv": ["snimek", "soubor", "strana", "x", "y", "sirka", "vyska", "sirka_obrazku", "vyska_obrazku",
                          "text", "jistota", "ucel", "ruka", "prepsal", "poznamka"],
}
TYPY = {"N", "O", "Z", "P", "S", "K", "J"}
JISTOTA = ("vysoká", "střední", "nízká")
# Jazykový model se v cetl píše jako id/effort (claude-sonnet-5-5/xhigh), aby šlo zápisy přečtené slabším modelem
# najít a přečíst znovu; samotné „Claude“ nebo „agent“ nestačí. Effort je sjednocení hodnot API Anthropicu, OpenAI,
# Googlu a xAI, číslo je rozpočet na přemýšlení v tokenech (Gemini 2.5); „neuvedeno“ je pro nástroje, které effort
# neukazují. Id modelu a effort rozpozná MODEL_EFFORT (cteni.py).
EFFORT = ("none", "minimal", "low", "medium", "high", "xhigh", "max", "neuvedeno")
JAZYKOVY_MODEL = re.compile(r"\b(claude|agent|opus|sonnet|haiku|gpt|chatgpt|codex|o[1-9]|gemini|grok|copilot|deepseek|"
                            r"mistral|llama|qwen|kimi|perplexity|llm)\b", re.I)
# Matriky narozených jsou veřejně přístupné po 100 letech, oddaných a zemřelých po 75 letech (zákon o matrikách
# 301/2000 Sb., § 5a); soupisy obyvatel držíme stejně jako narozené. Mladší zápisy mohou týkat žijících lidí.
LHUTA = {"N": 100, "S": 100, "O": 75, "Z": 75}
# Soubory, ve kterých se cizí řádky nesmí mazat ani měnit. Strojová čtení (ocr-*.tsv) se nepřepisují jinými nástroji:
# každé čtení má vlastní soubor a import ho přepíše jen celé, novým exportem téhož čtení.
NEPREPISOVAT = ("precteno.tsv", "opravy.tsv", "vyklad.tsv", "doladeni.tsv", "prepisy-radku.tsv")
# Sloupce precteno.tsv za `odkaz` (text a případné další) jsou volitelné a přibývají jen na konec: platí každá hlavička,
# která je začátkem úplné hlavičky a má aspoň sloupce po `odkaz`, a smí se prodloužit, aniž se mění řádky.
POVINNE_SLOUPCE = HLAVICKY["precteno.tsv"].index("odkaz") + 1


def hlavicka_precteno(radek):
    """Je řádek (seznam buněk) platnou hlavičkou precteno.tsv?"""
    plna = HLAVICKY["precteno.tsv"]
    return POVINNE_SLOUPCE <= len(radek) <= len(plna) and radek == plna[:len(radek)]
# Knihy z pull requestu #197, založeného dřív, než byl doslovný text u čtení modelem povinný.
BEZ_POVINNEHO_TEXTU = ("vca/23efb07e", "vca/cb9cbdda")
# Doklad výkladu: zápis v precteno.tsv, „<archiv>/<kniha>/<snimek> <datum> (popis)“; víc dokladů oddělených „; “.
DOKLAD = re.compile(r"^([^/\s]+)/([^/\s]+)/([^/\s]+) (\S+)(?: \((.+)\))?$")
# Výklad s nízkou jistotou je domněnka, ne doložená chyba písaře.
JISTOTA_VYKLADU = ("vysoká", "střední")
# Nejistě přečtená hodnota může být chyba čtení, ne písaře; výklad potřebuje čitelný údaj.
NEJISTE = re.compile(r"\[(\?|…|\.\.\.)\]")
# Datum přidaného řádku musí jít řadit a hledat: 1756-01-14, 1757-04, ~1723 nebo rozsah 1756–1758 (1786/1787).
# Neznámý den se vynechá, nejistota patří do ostatni.
_DEN = r"~?\d{4}(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)?"
DATUM = re.compile(rf"{_DEN}(?:[–/]{_DEN})?")
# Text osob ve sloupci obec znamená posunuté sloupce (chybějící nebo přebývající tabulátor).
OBEC_S_OSOBAMI = re.compile(r"^\s*(ženich|nevěsta|dítě|zemřel[áý]?|otec|matka|kmot[rř]\w*|svěd\w*)\s*:", re.I)
# Hlavička hunku diffu: +<první řádek>[,<počet>]; počet chybí, když je řádek jeden.
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
# Kniha smí obsahovat jen tyto soubory; skeny a celé exporty se do indexu nedávají.
POVOLENE = re.compile(r"^(kniha\.yaml|precteno\.tsv|opravy\.tsv|vyklad\.tsv|snimky\.tsv|doladeni\.tsv|"
                      r"prepisy-radku\.tsv|"
                      r"ocr-[a-z0-9-]+\.tsv|stranky(?:-[a-z0-9-]+)?\.tsv)$")
# Konec názvu obrázku Porta fontium: číslo souboru a přípona (…_0100-o). Číslo souboru není číslo snímku.
SOUBOR_PF = re.compile(r"(\d{4})(-[a-z]+)?$")
# E-mail, telefon nebo cesta na disk přispěvatele do veřejného indexu nepatří. Písmeno s dvojtečkou za písmenem je
# schéma adresy (https://), ne disk.
OSOBNI = re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}|\+42[01] ?\d{3} ?\d{3} ?\d{3}|\b[67]\d{2} \d{3} \d{3}\b|"
                    r"(?<![a-z])[a-z]:[\\/](?![\\/])|/Users/|/home/", re.I)

# Body k posouzení: pull request s nimi projde správce, bez nich se u ověřeného přispěvatele může sloučit sám. Jsou
# záměrně přísná; pravidlo, které správce opakovaně uzná za planý poplach, se povolí.
POSOUDIT = {
    "mimo-knihy": "mění soubory mimo knihy/",
    "zmena-knihy": "mění kniha.yaml existující knihy",
    "ocr": "přidává nebo přepisuje strojové čtení",
    "opravy": "přidává opravy strojového čtení",
    "vyklad": "přidává výklad chyby písaře",
    "prepisy-radku": "přidává přepsané řádky pro doladění čtecího modelu",
    "novy-archiv": "první kniha z archivu, který v indexu ještě není",
    "velky-pr": "hodně nových řádků najednou",
    "novy-ctenar": "jméno v cetl, které v indexu ještě není",
    "rok-mimo-knihu": "rok zápisu leží mimo roky knihy",
    "snimek-mimo-knihu": "snímek za posledním snímkem knihy",
    "duplicita": "stejný zápis od téhož čtenáře už v knize je",
    "vyklad-v-osobach": "osoby nebo ostatni obsahují slovo výkladu (příbuzenství, které není v textu, ztotožnění)",
    "nizka-jistota": "velký podíl zápisů s nízkou jistotou",
    "slaby-model": "starý zápis čtený slabším modelem nebo s nízkým effortem",
    "baba-muz": "porodní bába s mužským křestním jménem",
    "odkaz-na-zapis": "osoby nebo ostatni spojují osoby s jinými zápisy (výklad)",
    "doplneni-poznamky": "připojuje poznámku ke čtení do ostatni existujícího řádku",
}
# Pravidla, která skoro nikdy nenajdou skutečnou vadu: vypíší se jen pro informaci správci a pull request kvůli nim
# k posouzení nejde. Povolené pravidlo se přesune sem, ne do kódu jednotlivých kontrol.
PRO_INFORMACI = {"velky-pr", "zmena-knihy", "duplicita", "odkaz-na-zapis", "rok-mimo-knihu", "ocr"}
VELKY_PR = 150
NIZKA_JISTOTA_PODIL = 0.3
# Zápisy v precteno.tsv jsou doslovné; příbuzenství nebo ztotožnění, které v zápisu není, je výklad a patří do
# rodokmenu přispěvatele. Příbuzenství, které stojí i v doslovném textu („bratr nevěsty“), se nehlásí
# (pribuzenstvi_v_textu); řádek textu mít nemusí, proto jen k posouzení.
# Bratr a sestra jen ve skloňovaných tvarech: předpona by chytala místní jména (Bratronice, Sestrouň).
VYKLAD_SLOVA = re.compile(r"\b(sestr(?:a|y|u|o|ou|ám|ách|ami)|sester|sestř(?:e|in\w*)|"
                          r"bratr(?:a|u|ovi|e|em|ů|ům|y|ech|ův|ov[aoyéuě]\w*)?|bratř[ií]|švagr\w*|tch[áy]n\w*|zeť\w*|snach\w*|vnu[kč]\w*|strýc\w*|teta|tety|"
                          r"neteř\w*|synov[ec]\w*|sestřenic\w*|bratran\w*|totožn\w*|ztotožn\w*|před(?:ek|k\w+)|"
                          r"praděd\w*|prabab\w*|prapra\w*|rodokmen\w*|pravděpodobně|nejspíš|tentýž|tatáž|náš|naše\w*|"
                          r"můj|moje\w*)\b", re.I)
# Příbuzenství: (slovo výkladu, jeho staré české, německé a latinské tvary v textu), obojí po cteni._tvar (malá písmena
# bez diakritiky, w → v, cz → c, sch → s, th → t, ck → k, g → j, y → i, zdvojené hlásky jednou). Rozhoduje první shoda.
PRIBUZENSTVI = [(re.compile(slovo), re.compile(v_textu)) for slovo, v_textu in (
    (r"sestren|bratran", r"bratran|sestren|sestrin|consan|consobr|patruel|cousin|veter|pokrev|blutsv"),
    (r"sestr|sester", r"sestr|sester|svest|soror"),
    (r"bratr", r"brat[er]|brud|frat[er]"),
    (r"svajr", r"sva[jk]e?r|afin|levir|soror"),
    (r"tchan|tchin", r"tchan|tchin|svi?e[jh]er|socer|socr"),
    (r"zet", r"\bzi?et|svi?ejer|e[ij]dam|tochterman|\bjener(?:i|o|um|is|em)?\b"),
    (r"snach", r"snach|svi?ejer|snur|\bnurus|\bnuru"),
    (r"vnu[kc]", r"vnu[kc]|\benk[el]|\bnepo[st]|\bnept"),
    (r"stric", r"stre?i[cj]|onkel|ohe?im|veter|patru|avunc"),
    (r"tet[ay]", r"\btet|tante|muhme|\bbas[ea]\b|amita|matert"),
    (r"neter|sinov", r"neter|sinov|nefe|nicht|veter|\bnepo[st]|\bnept"),
)]


def pribuzenstvi_v_textu(slovo, text):
    """Stojí příbuzenství ze sloupců osoby a ostatni i v doslovném textu, třeba německy, latinsky, rozdělené koncem
    řádku nebo s doplněnými písmeny („ses[tra]“)? U slov, která příbuzenství nejsou („nejspíš“, „tentýž“), vždy ne."""
    tvar = _tvar(slovo)
    text = re.sub(r"\[\?\]|[\[\]]", "", text)
    v_textu = next((v for s, v in PRIBUZENSTVI if s.match(tvar)), None)
    return bool(v_textu and (v_textu.search(_tvar(re.sub(r"[-=]?\s*[|¦]\s*", "", text)))
                             or v_textu.search(_tvar(re.sub(r"[|¦]", " ", text)))))


# Spojení osob s jinými zápisy je genealogický výklad („ženich asi Franz Pazitka ze sňatku 7. 2. 1832“, „častý svědek“,
# „druhé dítě téže matky (1840 Anna)“, „rodina Czmiel“, „= rodina báby“). Poznámka ke čtení, která cituje jiný zápis
# jako pomůcku („příjmení čteno podle sn. 46“, „měsíc podle předchozího zápisu“), do indexu patří (issue #144).
# Vzory jsou úzké, protože doslovné zápisy znají „téže matky“ u dvojčat, „hlavu rodiny“ ve sčítání a příjmení Rodina.
ODKAZ_NA_ZAPIS = re.compile(
    r"\bčast(?:ý|á|é)\s+(?:svěd\w*|kmot\w*)|"
    r"\bté[žz]e\s+(?:matky|rodiny)\b[^;|]{0,20}?\b1\d{3}\b|\b1\d{3}\s+u\s+té[žz]e\s+matky|"
    r"(?-i:\brodin(?:a|y|u|ou)\s+[A-ZČŘŠŽ][a-zá-ž]+)|=\s*rodin\w*|\(rodin(?:a|y)\b|"
    r"\b(?:jiná|naše|celá|stejná|tatáž|téže)\s+rodin\w*|\brodin\w*\s+(?:\w+\s+)?vymřel\w*|"
    r"\b(?:zemřel\w*|pohřben\w*)\s+(?:týž|téhož)\s+dne?\s+jako\b|\bnespojovat\b|"
    r"\b(?:možn\w*|asi|snad|patrně|nejspíš)\s+(?:\w+/)?příbuzn\w*|\bpříbuzn\w*\s*\?|"
    r"\b(?:ženich|nevěsta|otec|matka|kmotr\w*|svěd\w*|zemřel\w*)\s+(?:je\s+)?(?:asi|snad|patrně|nejspíš)\s+"
    r"(?:otec|matka|syn|dcera|bratr|sestra|manžel\w*|vdov\w*|(?-i:[A-ZČŘŠŽ][a-zá-ž]+))\b|"
    r"\b(?:ženich|nevěsta)\s+(?:je\s+)?(?:otec|matka)\s+(?-i:[A-ZČŘŠŽ])|"
    r"\bze?\s+sňatku\s+\d|\b1\.\s+sňatek\s+\d|"
    r"\b(?:bratr|sestr|syn|dcer|otec|matk|manžel|vdov)\w*\s+(?:z\s+)?předchozího\b|"
    r"\bsprávně\s+(?:asi|snad|patrně|nejspíš)\b",
    re.I)
# Porodní bába je vždy žena. Matrika ji ale často píše v mužském tvaru („(zk.) Kohout Frant.“, „Anna Havlíček“) a
# mužské křestní jméno v zápisu pak bývá chybné čtení (František Kohout místo Františka Kohoutová). Bere se jen text
# za slovem bába / obstetrix / Hebamme do konce pole (čárka, středník, |, /, další [rubrika]) nebo do slova, za kterým
# následuje manžel báby či jiná osoba (žena Jana…, Eheweib des…, křtil…, otec…).
BABA = re.compile(r"\b(?:bába|obstetrix|hebamme)\b[\]:\s]*(.*?)(?=[;,|/]|\s\[|\b(?:žena|manželka|vdova|po|des|nach|dem|"
                  r"eheweib|weib|witwe|uxor|vidua|křtil|bapt\w*|otec|vater|vatter)\b|$)", re.I)
# Společná rubrika křtitele a báby („křtitel, bába: Ondřej Budík, farář; Anna Kovalová“, „Kněz, porodní bába“, „Name
# des taufenden Priesters samt Hebamme“): napřed stojí kněz, bába až za středníkem. Kněz se před hledáním báby vypustí.
KNEZ_BABA = re.compile(r"\b(?:křtitel\w*|kněz\w*|priester\w*)\b[^;|\[\]]{0,25}?\b(?:bába|hebamme)\b[^;|]*;?", re.I)
# „Heb. Heinrich“ = bába zapsaná jen příjmením po zkratce Hebamme; samotné příjmení se nehlásí.
BABA_JEN_PRIJMENI = re.compile(r"\s*Heb\.\s*[^\W\d_]+[\s–-]*", re.I)
# Před rokem 1800 čte slabší model nebo nízký effort staré písmo citelně hůř.
SLABY_MODEL = re.compile(r"haiku|/(none|minimal|low)\b", re.I)
STARY_ZAPIS = 1800


class Hlaseni:
    def __init__(self):
        self.chyby, self.posoudit, self.varovani, self.informace = [], [], [], []
        # Přidané řádky pro pravidla k posouzení: [(složka knihy, kde, řádek)] a počty u opravy.tsv a vyklad.tsv.
        self.pridane_zapisy = []
        self.pridane_jine = collections.Counter()

    def chyba(self, kde, co):
        self.chyby.append(f"{kde}: {co}")

    def posud(self, pravidlo, kde, co):
        (self.informace if pravidlo in PRO_INFORMACI else self.posoudit).append((pravidlo, f"{kde}: {co}"))

    def varuj(self, kde, co):
        self.varovani.append(f"{kde}: {co}")


# Volá se pro každý řádek každé tabulky (miliony řádků strojového čtení), Path.relative_to je pomalé.
@functools.cache
def rel(p):
    return p.relative_to(ROOT).as_posix()


UUID = re.compile(r"[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}")
STARSI_ID = re.compile(r"-?[0-9a-f]+:-?[0-9a-f]+:[0-9a-f]+:-?[0-9a-f]+")
# Adresa se porovnává převedená na malá písmena.
ID_V_URL = {"vca": re.compile(r"/apu/([0-9a-f-]{32,36})"),
            "zaopava": re.compile(r"(?:[?&]xid=|/da/(?:permalink|vysledekdetail|entitydetail)/)([^/?&#]+)"),
            "soalitomerice": re.compile(r"/digitalnibadatelna/(?:permalink|vysledekdetail)/([^/?#]+)")}
ARCHIVY_S_ID = tuple(ID_V_URL)


def id_knihy(archiv, url):
    """Id knihy z adresy na portálu archivu: uuid bez pomlček, nebo starší id <počítač>:<běh>:<čas>:<počitadlo>;
    jinak None."""
    vzor = ID_V_URL.get(archiv)
    if not vzor or not (m := vzor.search(str(url or "").lower())):
        return None
    i = m[1].replace("%3a", ":")
    if UUID.fullmatch(i):
        return i.replace("-", "")
    return i if STARSI_ID.fullmatch(i) else None


# Adresu …/da/vysledekDetail/<id> badatelna ZA Opava v nové relaci neotevře („Nebyl nalezen žádný záznam“).
VYSLEDEK_ZAOPAVA = re.compile(r"digi\.archives\.cz/da/vysledekDetail/", re.I)


def url_zaopava(url):
    """Trvalý odkaz na knihu ZA Opava z kterékoli její adresy: uuid v cestě, starší id jako xid. Id zůstává, jak ho
    adresa píše – novější knihy mají uuid bez pomlček. None, když v adrese id není."""
    m = ID_V_URL["zaopava"].search(str(url or "").lower())
    if not m or not id_knihy("zaopava", url):
        return None
    i = m[1].replace("%3a", ":")
    return f"https://digi.archives.cz/da/permalink{'?xid=' if ':' in i else '/'}{i}"


def klic_knihy(id_):
    """Složka knihy z id (formát v docs/FORMAT.md): u uuid prvních 8 znaků, u staršího id čas a počitadlo.

    Počitadlo jde od záporných čísel ke kladným, proto minus zůstává (12216bae987--7ce0 a 12216bae987-7ce0 jsou
    různé knihy)."""
    if ":" not in id_:
        return id_[:8]
    _, _, cas, pocitadlo = id_.split(":")
    return f"{cas}-{pocitadlo}"


def kontrola_knihy(d, h, prisne, pridane=None, nova=False):
    """d = knihy/<archiv>/<kniha>; prisne = kniha je v pull requestu, chybějící popis je chyba;
    pridane = {cesta souboru: čísla přidaných řádků}; nova = pull request knihu zakládá."""
    # Odkaz by kontrolu nechal číst soubory mimo repozitář a vypsat je do veřejného logu.
    if d.parent.is_symlink() or d.is_symlink() or any(p.is_symlink() for p in d.iterdir()):
        h.chyba(rel(d), "symbolický odkaz – kniha smí obsahovat jen obyčejné soubory")
        return
    for p in sorted(d.iterdir()):
        if p.is_dir():
            h.chyba(rel(p), "podsložka – kniha obsahuje jen soubory kniha.yaml, precteno.tsv, opravy.tsv, vyklad.tsv, "
                            "doladeni.tsv, prepisy-radku.tsv, ocr-*.tsv a stranky*.tsv")
        elif not POVOLENE.match(p.name):
            h.chyba(rel(p), "soubor sem nepatří – kniha obsahuje jen kniha.yaml, precteno.tsv, opravy.tsv, vyklad.tsv, "
                            "doladeni.tsv, prepisy-radku.tsv, ocr-*.tsv a stranky*.tsv; skeny, výřezy a celé exporty "
                            "se do indexu nedávají")
    archiv, kniha = d.parent.name, d.name
    ky = d / "kniha.yaml"
    if not ky.exists():
        (h.chyba if prisne else h.varuj)(rel(d), "chybí kniha.yaml (archiv, kniha, nazev, url)")
    else:
        text = ky.read_text(encoding="utf-8")
        if m := OSOBNI.search(text):
            h.chyba(rel(ky), f"„{m[0]}“ vypadá jako e-mail, telefon nebo cesta na disk – do veřejného indexu nepatří")
        try:
            meta = yaml.safe_load(text) or {}
        except yaml.YAMLError as e:
            h.chyba(rel(ky), f"neplatný YAML: {e}")
            meta = {}
        if not isinstance(meta, dict):
            h.chyba(rel(ky), "kniha.yaml musí být slovník polí (archiv, kniha, nazev, url…)")
            meta = {}
        url = meta.get("url")
        if url and (jinde := [k for k in urls_v_indexu().get(klic_url(archiv, url), []) if k != f"{archiv}/{kniha}"]):
            if nova:
                h.chyba(rel(ky), f"kniha s touto url (nebo stejným id v url) už v indexu je ({', '.join(jinde)}) "
                                 "– zápisy patří tam")
            elif not prisne:
                h.varuj(rel(ky), f"stejnou url (nebo stejné id v url) má i {', '.join(jinde)}")
        # U MZA je složka id knihy z adresy matrika/detail/<id>, aby se stejná kniha nezaložila dvakrát.
        # Stejné číslo mají i sčítací sady (scitacioperaty/digisada/detail/<id>); matrika s kolidujícím
        # číslem nese příponu za pomlčkou (10024-matrika).
        if (archiv == "mza" and (m := re.search(r"/detail/(\d+)", str(url or "")))
                and kniha != m[1] and not kniha.startswith(m[1] + "-")):
            h.chyba(rel(ky), f"složka knihy MZA má být id z url ({m[1]}), případně s příponou za pomlčkou, ne „{kniha}“")
        # Složky dřívějších knih VČA a ZA Opava (sign-…, signatury) se nepřejmenovávají; pravidlo platí pro nové knihy.
        if archiv == "soalitomerice" and url and not id_knihy(archiv, url):
            h.chyba(rel(ky), "url knihy SOA Litoměřice má být trvalý odkaz "
                             "https://digi.soalitomerice.cz/digitalnibadatelna/permalink/<id>")
        if ((archiv == "soalitomerice" or (nova and archiv in ARCHIVY_S_ID)) and (i := id_knihy(archiv, url))
                and kniha != (klic := klic_knihy(i))):
            h.chyba(rel(ky), f"složka knihy má být klíč z id v url ({klic}), ne „{kniha}“ (docs/FORMAT.md, Archivy)")
        if nova and VYSLEDEK_ZAOPAVA.search(str(url or "")):
            h.chyba(rel(ky), "url s vysledekDetail badatelna ZA Opava neotevře – použijte "
                             f"{url_zaopava(url) or 'https://digi.archives.cz/da/permalink/<id>'}")
        if meta.get("archiv") not in (None, archiv):
            h.chyba(rel(ky), f"archiv „{meta.get('archiv')}“ nesouhlasí se složkou „{archiv}“")
        if meta.get("kniha") not in (None, kniha):
            h.chyba(rel(ky), f"kniha „{meta.get('kniha')}“ nesouhlasí se složkou „{kniha}“")
        for pole in ("nazev", "url"):
            if not meta.get(pole):
                (h.chyba if prisne else h.varuj)(rel(ky), f"chybí pole {pole}")
        # Web vkládá url a mapa do odkazů; jiné schéma (javascript:) by spustilo kód v prohlížeči čtenáře.
        for pole in ("url", "mapa"):
            hodnota = meta.get(pole)
            if hodnota and not str(hodnota).startswith(("https://", "http://")):
                h.chyba(rel(ky), f"{pole} „{str(hodnota)[:60]}“ musí začínat https:// nebo http://")
        kontrola_indexovano(meta, rel(ky), h)
        kontrola_precteno_cele(meta, d, rel(ky), h)
        pismo = meta.get("pismo")
        if pismo is not None and not all(isinstance(v, str) and 0 < len(v) <= 60
                                         for v in (pismo.values() if isinstance(pismo, dict) else [pismo])):
            h.chyba(rel(ky), "pismo je krátký text (nejvýš 60 znaků), nebo slovník ruka: písmo, "
                             "např. „r5: latina 17. st., tabulka“")
    for p in sorted(d.glob("*.tsv")):
        jmeno = ("ocr-pero.tsv" if p.name.startswith("ocr-") else "stranky.tsv" if p.name.startswith("stranky-")
                 else p.name)
        if jmeno in HLAVICKY:
            kontrola_tsv(p, HLAVICKY[jmeno], h, None if pridane is None else pridane.get(rel(p), set()))
    if (d / "prepisy-radku.tsv").exists() and ky.exists():
        # Řádek nemá datum: lhůtu hlídá poslední rok knihy, aby se nedostala jména z mladších zápisů.
        konec = max(roky((yaml.safe_load(ky.read_text(encoding="utf-8")) or {}).get("roky")), default=None)
        if konec is None or konec > datetime.date.today().year - LHUTA["N"]:
            h.chyba(rel(d / "prepisy-radku.tsv"), f"přepisy řádků jen z knih, které končí nejpozději "
                                                  f"{datetime.date.today().year - LHUTA['N']} (roky v kniha.yaml)")
    if ky.exists():
        ocr = (yaml.safe_load(ky.read_text(encoding="utf-8")) or {}).get("ocr") or []
        for e in ocr if isinstance(ocr, list) else [ocr]:
            if isinstance(e, dict) and e.get("soubor") and not (d / str(e["soubor"])).exists():
                h.chyba(rel(ky), f"ocr: soubor {e['soubor']} v knize není")
    if archiv == "portafontium":
        kontrola_snimku_pf(d, h)


POLE_INDEXOVANO = {"kde", "url", "typ", "roky", "rozsah", "zapsal", "datum", "poznamka"}
ROKY_INDEXU = re.compile(r"^1[0-9]{3}(\s*[–-]\s*1[0-9]{3})?$")


def kontrola_indexovano(meta, kde, h):
    """Pole signatura a indexovano (kde jinde je kniha indexovaná) v kniha.yaml; formát v docs/FORMAT.md."""
    s = meta.get("signatura")
    if s is not None and (not isinstance(s, (str, int)) or not str(s).strip() or len(str(s)) > 40):
        h.chyba(kde, "signatura má být krátký text, např. „170-2“")
    jinde = meta.get("indexovano")
    if jinde is None:
        return
    if not isinstance(jinde, list) or not jinde:
        h.chyba(kde, "indexovano má být seznam položek (kde, url, typ, roky, rozsah, zapsal, datum, poznamka)")
        return
    for n, e in enumerate(jinde, start=1):
        k = f"{kde}: indexovano {n}"
        if not isinstance(e, dict):
            h.chyba(k, "položka má být slovník polí kde, url, typ, roky, rozsah, zapsal, datum, poznamka")
            continue
        if navic := sorted(set(map(str, e)) - POLE_INDEXOVANO):
            h.chyba(k, f"neznámé pole {', '.join(navic)}")
        for pole in ("kde", "url", "typ", "roky", "rozsah", "zapsal", "datum"):
            if e.get(pole) in (None, ""):
                h.chyba(k, f"chybí pole {pole}")
        if (v := e.get("kde")) and (not isinstance(v, str) or len(v) > 80):
            h.chyba(k, "kde je název webu nebo projektu, nejvýš 80 znaků")
        # Web vkládá url do odkazu; jiné schéma (javascript:) by spustilo kód v prohlížeči čtenáře.
        if (v := e.get("url")) and not str(v).startswith(("https://", "http://")):
            h.chyba(k, f"url „{str(v)[:60]}“ musí začínat https:// nebo http://")
        if (v := e.get("typ")) and (not isinstance(v, str) or not set(re.split(r"[\s,/]+", v.strip())) <= TYPY):
            h.chyba(k, f"typ „{v}“ – typy zápisů N, O, Z, P, S, K, J oddělené čárkou, např. „N, O“")
        if (v := e.get("roky")) and not ROKY_INDEXU.match(str(v).strip()):
            h.chyba(k, f"roky „{v}“ – rok nebo rozsah let, např. „1784–1798“")
        if (v := e.get("rozsah")) and v not in ("celá", "část"):
            h.chyba(k, f"rozsah „{v}“ – „celá“ nebo „část“")
        if (v := e.get("datum")) and not (isinstance(v, datetime.date)
                                          or re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v))):
            h.chyba(k, f"datum „{v}“ – kdy byla položka zapsána, ve tvaru 2026-12-16")
        if (v := e.get("zapsal")) is not None and (not isinstance(v, str) or len(v) > 80):
            h.chyba(k, "zapsal je jméno, nejvýš 80 znaků")
        if (v := e.get("poznamka")) is not None and (not isinstance(v, str) or len(v) > 300):
            h.chyba(k, "poznamka je krátký text, nejvýš 300 znaků")


POLE_PRECTENO_CELE = {"snimky", "typ", "cetl", "poznamka"}
CAST_SNIMKU = re.compile(r"^(\d+)(?:([LR])|\s*[–-]\s*(\d+))?$")


def kontrola_precteno_cele(meta, d, kde, h):
    """Pole precteno_cele (snímky, ze kterých jsou v indexu všechny zápisy) v kniha.yaml; formát v docs/FORMAT.md."""
    cele = meta.get("precteno_cele")
    if cele is None:
        return
    if not isinstance(cele, list) or not cele:
        h.chyba(kde, "precteno_cele má být seznam položek (snimky, typ, cetl, poznamka)")
        return
    p = d / "precteno.tsv"
    # (číslo snímku, strana, typ) zápisů v indexu; strana je prázdná, když ji zápis neuvádí
    zapsane = {(int(m[1]), m[2], r[2].strip()) for r in (tsv_radky(p)[1:] if p.exists() else [])
               if len(r) >= 3 and (m := re.match(r"(\d+)([LR]?)", r[0].strip()))}
    snimku = meta.get("snimku")
    posledni = snimku if isinstance(snimku, int) and snimku > 0 else None
    for n, e in enumerate(cele, start=1):
        k = f"{kde}: precteno_cele {n}"
        if not isinstance(e, dict):
            h.chyba(k, "položka má být slovník polí snimky, typ, cetl, poznamka")
            continue
        if navic := sorted(set(map(str, e)) - POLE_PRECTENO_CELE):
            h.chyba(k, f"neznámé pole {', '.join(navic)}")
        kontrola_kdo(k, str(e.get("cetl") or ""), h, "cetl")
        if (v := e.get("poznamka")) is not None and (not isinstance(v, str) or len(v) > 300):
            h.chyba(k, "poznamka je krátký text, nejvýš 300 znaků")
        typ = e.get("typ")
        if not isinstance(typ, str) or typ not in TYPY:
            h.chyba(k, f"typ „{typ}“ – jeden typ zápisů (N, O, Z, P, S, K, J); pro další typ patří další položka")
            typ = None
        if e.get("snimky") in (None, ""):
            h.chyba(k, "chybí pole snimky")
            continue
        chybi = []
        for cast in str(e["snimky"]).split(","):
            m = CAST_SNIMKU.match(cast.strip())
            od, strana, do = (int(m[1]), m[2] or "", int(m[3] or m[1])) if m else (0, "", 0)
            if not m or od < 1 or do < od or (m[3] and do == od):
                h.chyba(k, f"snimky „{cast.strip()[:40]}“ – čísla, rozsahy a strany oddělené čárkou, "
                           "např. „24–32, 66R, 71“")
                continue
            if posledni and do > posledni:
                h.chyba(k, f"snímek {do} je za koncem knihy (snimku: {posledni})")
                continue
            if typ and do - od < 10000:
                chybi += [f"{i}{strana}" for i in range(od, do + 1)
                          if not any((i, s, typ) in zapsane for s in ((strana, "") if strana else ("", "L", "R")))]
            elif typ:
                h.chyba(k, f"rozsah {od}–{do} je příliš velký")
        if chybi:
            h.chyba(k, f"v precteno.tsv není žádný zápis typu {typ} ze snímku {', '.join(chybi[:10])}"
                       + (f" a dalších {len(chybi) - 10}" if len(chybi) > 10 else ""))


def snimky_pf(d):
    """{(číslo souboru, přípona): snímek} ze snimky.tsv knihy Porta fontium, None bez něj."""
    p = d / "snimky.tsv"
    if not p.exists():
        return None
    return {(int(m[1]), m[2] or ""): r[0] for r in tsv_radky(p)[1:] if len(r) >= 2 and (m := SOUBOR_PF.search(r[1]))}


def kontrola_snimku_pf(d, h):
    """Porta fontium: snímek je pořadí na portálu ze snimky.tsv, ne číslo souboru (to má mezery a vložené listy)."""
    snimky = snimky_pf(d)
    if snimky is None:
        h.varuj(rel(d), f"chybí snimky.tsv (python tools/scan/pf_snimky.py {d.name}) – bez něj nejde ověřit čísla snímků")
        return
    posledni = len(snimky)
    for p in sorted(d.glob("*.tsv")):
        if p.name == "snimky.tsv":
            continue
        radky = tsv_radky(p)
        if not radky or "snimek" not in radky[0]:
            continue
        si = radky[0].index("snimek")
        fi = radky[0].index("soubor") if "soubor" in radky[0] else None
        for i, r in enumerate(radky[1:], start=2):
            if len(r) <= si or not r[si].strip():
                continue
            kde, snimek = f"{rel(p)}:{i}", r[si]
            if fi is not None and len(r) > fi and (m := SOUBOR_PF.search(r[fi])):
                spravne = snimky.get((int(m[1]), m[2] or ""))
                if spravne is None:
                    h.chyba(kde, f"soubor {r[fi]} v snimky.tsv knihy není")
                elif re.sub(r"[LR]$", "", snimek) != spravne:
                    h.chyba(kde, f"snímek {snimek} nesouhlasí se souborem {r[fi]} (podle snimky.tsv snímek {spravne})")
                continue
            if re.search(r"\d{4}-[a-z]", snimek):
                h.chyba(kde, f"snímek {snimek} je číslo souboru – u Porta fontium se píše pořadí snímku na portálu "
                             "(jako v prohlížeči, viz snimky.tsv knihy)")
            elif any(int(n) > posledni for n in re.findall(r"\d+", snimek)):
                h.chyba(kde, f"snímek {snimek}, kniha má na portálu {posledni} snímků")


def normalizuj_url(url):
    return re.sub(r"^http://", "https://", str(url).strip()).rstrip("/").lower()


def klic_url(archiv, url):
    """Podle čeho se pozná tatáž kniha: id z adresy u archivů, které ho v adrese mají (tatáž kniha mívá adresu
    v několika podobách), jinak normalizovaná adresa."""
    i = id_knihy(archiv, url)
    return f"{archiv}:{i}" if i else normalizuj_url(url)


_URLS = None


def urls_v_indexu():
    """{klic_url: [archiv/kniha, …]} všech knih v indexu."""
    global _URLS
    if _URLS is None:
        _URLS = collections.defaultdict(list)
        for ky in KNIHY.glob("*/*/kniha.yaml"):
            try:
                meta = yaml.safe_load(ky.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError:
                continue
            if isinstance(meta, dict) and meta.get("url"):
                _URLS[klic_url(ky.parent.parent.name, meta["url"])].append(f"{ky.parent.parent.name}/{ky.parent.name}")
    return _URLS


def rok_udalosti(datum):
    roky = [int(r) for r in re.findall(r"(?<!\d)(1[0-9]{3}|20[0-9]{2})(?!\d)", datum)]
    return max(roky) if roky else None


def model_bez_id(cetl):
    zbytek = MODEL_EFFORT.sub("", cetl)
    if zbytek != cetl:
        zbytek = PRODUKT.sub("", zbytek)
    return JAZYKOVY_MODEL.search(zbytek)


def cetl_model(cetl):
    """Četl zápis jazykový model? Model, který čtení jen ověřil („… ověřil claude-opus-5-5/medium“), se nepočítá."""
    cteni = re.split(r"\bověřil", cetl)[0]
    return bool(MODEL_EFFORT.search(cteni) or JAZYKOVY_MODEL.search(cteni))


def kontrola_kdo(kde, kdo, h, pole):
    if not kdo.strip():
        h.chyba(kde, f"chybí {pole} (kdo a kdy)")
    elif spatne := [e for e in MODEL_EFFORT.findall(kdo) if e.lower() not in EFFORT and not e.isdigit()]:
        h.chyba(kde, f"{pole} „{kdo}“: effort „{spatne[0]}“ není z {', '.join(EFFORT)} ani počet tokenů")
    elif model_bez_id(kdo):
        h.chyba(kde, f"{pole} „{kdo}“: u jazykového modelu uveďte jeho id a effort, např. claude-sonnet-5-5/xhigh")


_ZAPISY = None


def zapisy():
    """Klíče (archiv, kniha, snimek, datum) všech řádků precteno.tsv v indexu."""
    global _ZAPISY
    if _ZAPISY is None:
        _ZAPISY = set()
        for p in KNIHY.glob("*/*/precteno.tsv"):
            with open(p, encoding="utf-8", newline="") as f:
                for r in list(csv.reader(f, delimiter="\t"))[1:]:
                    if len(r) >= 2:
                        _ZAPISY.add((p.parent.parent.name, p.parent.name, r[0], r[1]))
    return _ZAPISY


def rozeber_doklady(text):
    """Seznam (archiv, kniha, snimek, datum, popis); ValueError u položky, která neodpovídá formátu."""
    out = []
    for polozka in (x.strip() for x in text.split(";")):
        m = DOKLAD.match(polozka)
        if not m:
            raise ValueError(f"doklad „{polozka}“ není ve tvaru <archiv>/<kniha>/<snimek> <datum> (popis)")
        out.append(m.groups())
    return out


def kontrola_vykladu(p, r, kde, h):
    archiv, kniha = p.parent.parent.name, p.parent.name
    snimek, datum, udaj, napsano, spravne, doklady, kdo = r[:7]
    jistota = r[7] if len(r) > 7 else ""
    if (archiv, kniha, snimek, datum) not in zapisy():
        h.chyba(kde, f"zápis {snimek} {datum} není v precteno.tsv této knihy – vykládaný zápis se přidá nejdřív tam")
    if not (udaj.strip() and napsano.strip() and spravne.strip()):
        h.chyba(kde, "udaj, napsano i spravne musí být vyplněné")
    elif napsano.strip() == spravne.strip():
        h.chyba(kde, "napsano a spravne jsou stejné")
    elif NEJISTE.search(napsano):
        h.chyba(kde, f"napsano „{napsano}“ je nejisté čtení – výklad jen u čitelně napsaného údaje, jiné čtení patří "
                     f"do precteno.tsv")
    if not doklady.strip():
        h.chyba(kde, "chybí doklady (zápisy v indexu, které chybu dokazují)")
    else:
        try:
            for d in rozeber_doklady(doklady):
                if d[:2] == (archiv, kniha) and d[2:4] == (snimek, datum):
                    h.chyba(kde, "doklad nemůže být vykládaný zápis sám")
                elif d[:4] not in zapisy():
                    h.chyba(kde, f"doklad {'/'.join(d[:3])} {d[3]} není v precteno.tsv – přidejte ho tam")
        except ValueError as e:
            h.chyba(kde, str(e))
    kontrola_kdo(kde, kdo, h, "kdo")
    if jistota not in JISTOTA_VYKLADU:
        h.chyba(kde, f"jistota „{jistota}“: výklad jen s jistotou {' nebo '.join(JISTOTA_VYKLADU)}")


def kontrola_prepisu(r, kde, h):
    """Řádek prepisy-radku.tsv: poloha v pixelech uvnitř obrázku, text, účel a kdo přepsal."""
    sn, _, strana, x, y, sirka, vyska, sirka_o, vyska_o, text = r[:10]
    jistota, ucel, _, prepsal = (r[10:14] + [""] * 4)[:4]
    if not sn.isdigit():
        h.chyba(kde, f"snímek „{sn}“ musí být číslo")
    if strana not in ("L", "R", ""):
        h.chyba(kde, f"strana „{strana}“ musí být L, R nebo prázdná")
    cisla = [x, y, sirka, vyska, sirka_o, vyska_o]
    if not all(c.isdigit() for c in cisla):
        h.chyba(kde, "poloha řádku a rozměry obrázku musí být celá čísla v pixelech")
    elif int(x) + int(sirka) > int(sirka_o) or int(y) + int(vyska) > int(vyska_o):
        h.chyba(kde, "řádek přesahuje obrázek – poloha a rozměry obrázku k sobě nepatří")
    if not text.strip():
        h.chyba(kde, "prázdný text řádku")
    if jistota not in ("jistá", "nejistá", ""):
        h.chyba(kde, f"jistota „{jistota}“ musí být jistá, nejistá nebo prázdná")
    if ucel not in ("trenink", "kontrola"):
        h.chyba(kde, f"ucel „{ucel}“ musí být trenink nebo kontrola")
    kontrola_kdo(kde, prepsal, h, "prepsal")


def kontrola_pridaneho(kde, typ, datum, obec, jistota, h):
    if not (DATUM.fullmatch(datum) or (typ == "J" and not datum)):
        h.chyba(kde, f"datum „{datum}“: použijte 1756-01-14, 1757-04, ~1723 nebo rozsah 1756–1758; neznámý den "
                     f"vynechte (1757-04), nejisté čtení napište do ostatni")
    if OBEC_S_OSOBAMI.match(obec):
        h.chyba(kde, f"obec „{obec[:40]}…“ obsahuje text osob – posunuté sloupce (chybí nebo přebývá tabulátor)?")
    if not jistota.startswith(JISTOTA):
        h.chyba(kde, f"jistota „{jistota}“ musí začínat {'/'.join(JISTOTA)}")


def kontrola_tsv(p, hlavicka, h, pridane=None):
    """pridane = čísla přidaných řádků (kontrola pull requestu), None = celý index."""
    pridane_rezim = pridane is not None
    pridane = pridane or set()
    with open(p, encoding="utf-8", newline="") as f:
        radky = list(csv.reader(f, delimiter="\t"))
    if not radky:
        h.chyba(rel(p), "prázdný soubor")
        return
    plna = hlavicka
    if p.name == "precteno.tsv" and hlavicka_precteno(radky[0]):
        hlavicka = radky[0]
    if radky[0] != hlavicka:
        h.chyba(rel(p), "hlavička musí být: " + "\t".join(hlavicka))
        return
    # Prázdné poslední sloupce smí chybět: odkaz, v precteno.tsv i volitelné sloupce za ním.
    nejmene = POVINNE_SLOUPCE - 1 if p.name == "precteno.tsv" else len(hlavicka) - 1
    letos = datetime.date.today().year
    for i, r in enumerate(radky[1:], start=2):
        kde = f"{rel(p)}:{i}"
        if not any(r):
            continue
        if not nejmene <= len(r) <= len(hlavicka):
            if p.name == "precteno.tsv" and len(hlavicka) < len(r) <= len(plna):
                h.chyba(kde, f"{len(r)} sloupců: do hlavičky patří i sloupce {', '.join(plna[len(hlavicka):len(r)])} "
                             f"(hlavička pak je {' '.join(plna[:len(r)])})")
            else:
                h.chyba(kde, f"{len(r)} sloupců místo {len(hlavicka)} (oddělovač je tabulátor)")
            continue
        if p.name in NEPREPISOVAT and (i in pridane or not pridane_rezim):
            if m := next(filter(None, (OSOBNI.search(c) for c in r)), None):
                h.chyba(kde, f"„{m[0]}“ vypadá jako e-mail, telefon nebo cesta na disk – do veřejného indexu nepatří")
        if p.name == "vyklad.tsv":
            kontrola_vykladu(p, r, kde, h)
            if i in pridane:
                h.pridane_jine[("vyklad", rel(p))] += 1
            continue
        if p.name == "opravy.tsv":
            kontrola_kdo(kde, r[9], h, "kdo")
            if i in pridane:
                h.pridane_jine[("opravy", rel(p))] += 1
            continue
        if p.name == "prepisy-radku.tsv":
            kontrola_prepisu(r, kde, h)
            if i in pridane:
                h.pridane_jine[("prepisy-radku", rel(p))] += 1
            continue
        if p.name != "precteno.tsv":
            continue
        if i in pridane:
            h.pridane_zapisy.append((p.parent, kde, r))
        snimek, datum, typ, obec, osoby, _, jistota, cetl = r[:8]
        if not snimek.strip():
            h.chyba(kde, "chybí snímek")
        if typ not in TYPY:
            h.chyba(kde, f"typ „{typ}“ není z {', '.join(sorted(TYPY))}")
        kontrola_kdo(kde, cetl, h, "cetl")
        if not osoby.strip():
            h.varuj(kde, "prázdné osoby")
        if i in pridane:
            kontrola_pridaneho(kde, typ, datum, obec, jistota, h)
            odkaz = r[8] if len(r) > 8 else ""
            if VYSLEDEK_ZAOPAVA.search(odkaz):
                h.chyba(kde, "odkaz s vysledekDetail badatelna ZA Opava neotevře – použijte "
                             f"{url_zaopava(odkaz) or 'https://digi.archives.cz/da/permalink/<id>'}")
            text = r[9] if len(r) > 9 else ""
            # Jen u přidaných řádků: většina zápisů v indexu doslovný text nemá a celý index by touto kontrolou neprošel.
            vyjimka = p.parent.relative_to(KNIHY).as_posix() in BEZ_POVINNEHO_TEXTU
            if not text.strip() and cetl_model(cetl) and not vyjimka:
                h.chyba(kde, "u čtení jazykovým modelem je sloupec text povinný: celý zápis doslovně, konec každého "
                             "řádku zápisu „|“ (docs/FORMAT.md)")
            elif len(text) > 100 and "|" not in text:
                h.varuj(kde, "doslovný text bez konců řádků – konec každého řádku zápisu se značí „|“")
        elif jistota and not jistota.startswith(JISTOTA):
            h.varuj(kde, f"jistota „{jistota}“ nezačíná vysoká/střední/nízká")
        rok = rok_udalosti(datum)
        if rok is None:
            h.varuj(kde, f"datum „{datum}“ bez roku")
        elif typ in LHUTA and rok > letos - LHUTA[typ]:
            h.chyba(kde, f"zápis typu {typ} z roku {rok} je mladší než {LHUTA[typ]} let – může se týkat žijících "
                         f"lidí, do veřejného indexu nepatří")


def zmenene_knihy(zaklad):
    out = subprocess.run(["git", "diff", "--name-only", f"{zaklad}...HEAD", "--", "knihy"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout.split()
    knihy = set()
    for f in out:
        casti = Path(f).parts
        if len(casti) >= 3:
            knihy.add(ROOT.joinpath(*casti[:3]))
    return knihy


def doplnena_poznamka(stary, novy):
    """Vrátí poznámku, kterou nový řádek precteno.tsv jen připojil na konec `ostatni` (za „; “, nebo do prázdného),
    jinak None. Ostatní sloupce musí zůstat znak po znaku stejné."""
    s, n = stary.split("\t"), novy.split("\t")
    i = HLAVICKY["precteno.tsv"].index("ostatni")
    if len(s) != len(n) or len(s) <= i or any(a != b for k, (a, b) in enumerate(zip(s, n)) if k != i):
        return None
    if s[i] and not n[i].startswith(s[i] + "; "):
        return None
    poznamka = n[i][len(s[i]) + 2:] if s[i] else n[i]
    return poznamka if poznamka.strip() else None


def projdi_diff(zaklad, h):
    """Nahlásí odebrané nebo přepsané řádky v NEPREPISOVAT (změna se v diffu ukáže jako - a +) a vrátí čísla
    přidaných řádků těchto souborů {cesta: set}. Úsek diffu, který v precteno.tsv jen připojuje poznámky ke čtení do
    `ostatni` existujících řádků, není chyba, ale bod k posouzení (správce ověří, že jde o poznámku ke čtení)."""
    diff = subprocess.run(["git", "diff", "--unified=0", f"{zaklad}...HEAD", "--", "knihy"], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8", check=True).stdout
    pridane = collections.defaultdict(set)
    soubor = None
    odebrane, nove = [], []

    def uzavri_usek():
        if (Path(soubor).name == "precteno.tsv" and odebrane and nove
                and hlavicka_precteno(odebrane[0].split("\t")) and hlavicka_precteno(nove[0].split("\t"))
                and len(nove[0]) > len(odebrane[0])):
            del odebrane[0], nove[0]
        doplnene = []
        if odebrane and len(odebrane) == len(nove) and Path(soubor).name == "precteno.tsv":
            doplnene = [doplnena_poznamka(a, b) for a, b in zip(odebrane, nove)]
        if doplnene and all(doplnene):
            for a, poznamka in zip(odebrane, doplnene):
                sn, datum = (a.split("\t") + [""])[:2]
                h.posud("doplneni-poznamky", soubor, f"řádek {sn} {datum}: připojeno „{poznamka}“ – poznámka ke čtení?")
        else:
            for a in odebrane:
                h.chyba(soubor, f"odebraný nebo změněný řádek: {a[:80]}… – cizí řádky se nemění, oprava patří do "
                                f"opravy.tsv nebo jako nový řádek; poznámku ke čtení jde jen připojit na konec "
                                f"`ostatni` za „; “")
        odebrane.clear()
        nove.clear()

    for radek in diff.splitlines():
        if radek.startswith("--- "):
            continue
        if radek.startswith("+++ "):
            if soubor:
                uzavri_usek()
            soubor = radek[6:] if radek.startswith("+++ b/") else None
            continue
        if not soubor or Path(soubor).name not in NEPREPISOVAT:
            continue
        if m := HUNK.match(radek):
            uzavri_usek()
            zacatek, pocet = int(m[1]), int(m[2]) if m[2] is not None else 1
            pridane[soubor].update(range(zacatek, zacatek + pocet))
        elif radek.startswith("-"):
            odebrane.append(radek[1:])
        elif radek.startswith("+"):
            nove.append(radek[1:])
    if soubor:
        uzavri_usek()
    return pridane


def zmeny_souboru(zaklad):
    """[(stav A/M/D/T, cesta)] všech souborů, které pull request mění."""
    out = subprocess.run(["git", "-c", "core.quotepath=false", "diff", "--name-status", "--no-renames", "-z",
                          f"{zaklad}...HEAD"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                         check=True).stdout.split("\0")
    return [(out[i][0], out[i + 1]) for i in range(0, len(out) - 1, 2)]


def necommitnute_zmeny():
    """Soubory v knihy/ změněné nebo nové proti HEAD; --zmeny porovnává jen commity, takže je nevidí."""
    out = subprocess.run(["git", "-c", "core.quotepath=false", "status", "--porcelain", "--no-renames",
                          "--untracked-files=all", "-z", "--", "knihy"], cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8", check=True).stdout.split("\0")
    return [r[3:] for r in out if r]


def v_zakladu(zaklad, cesta):
    return subprocess.run(["git", "cat-file", "-e", f"{zaklad}:{cesta}"], cwd=ROOT, capture_output=True).returncode == 0


def roky(text):
    return [int(r) for r in re.findall(r"(?<!\d)(1[0-9]{3}|20[0-9]{2})(?!\d)", str(text or ""))]


def tsv_radky(p):
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.reader(f, delimiter="\t"))


def posouzeni_pr(zaklad, zmeny, pridane, h):
    """Pravidla POSOUDIT nad celým pull requestem: změněné soubory a přidané řádky (h.pridane_zapisy)."""
    archivy = set()
    for stav, cesta in zmeny:
        casti = cesta.split("/")
        if casti[0] != "knihy":
            if cesta == "PREHLED.md":
                h.chyba(cesta, "PREHLED.md neměňte – po sloučení ho z dat v main přegeneruje GitHub Action; vraťte ho do "
                               "stavu v main")
            else:
                h.posud("mimo-knihy", cesta, POSOUDIT["mimo-knihy"])
            continue
        if len(casti) != 4:
            h.chyba(cesta, "soubor patří do složky knihy, knihy/<archiv>/<kniha>/")
            continue
        if stav == "D":
            h.chyba(cesta, "smazaný soubor – z indexu se nic nemaže")
            continue
        if casti[3] == "kniha.yaml" and stav != "A":
            h.posud("zmena-knihy", cesta, POSOUDIT["zmena-knihy"])
        if casti[3].startswith(("ocr-", "stranky")):
            h.posud("ocr", cesta, "nové strojové čtení" if stav == "A" else "přepsané strojové čtení")
        if casti[1] not in archivy:
            archivy.add(casti[1])
            if not v_zakladu(zaklad, f"knihy/{casti[1]}"):
                h.posud("novy-archiv", f"knihy/{casti[1]}", POSOUDIT["novy-archiv"])
    for (pravidlo, cesta), n in sorted(h.pridane_jine.items()):
        h.posud(pravidlo, cesta, f"{n} nových řádků")
    zapisy_pr = h.pridane_zapisy
    celkem = len(zapisy_pr) + sum(h.pridane_jine.values())
    if celkem > VELKY_PR:
        h.posud("velky-pr", "pull request", f"{celkem} nových řádků (víc než {VELKY_PR})")
    if not zapisy_pr:
        return
    znami = set()
    for p in KNIHY.glob("*/*/precteno.tsv"):
        nove = pridane.get(rel(p), set())
        znami.update(j for i, r in enumerate(tsv_radky(p)[1:], start=2) if i not in nove and len(r) >= 8
                     for j in lide_v_cetl(r[7]))
    nahlaseni, knihy, nizka = set(), {}, 0
    for d, kde, r in zapisy_pr:
        snimek, datum, typ, _, osoby, ostatni, jistota, cetl = r[:8]
        if d not in knihy:
            ky = d / "kniha.yaml"
            try:
                meta = (yaml.safe_load(ky.read_text(encoding="utf-8")) or {}) if ky.exists() else {}
            except yaml.YAMLError:
                meta = {}  # chybu už nahlásila kontrola_knihy
            # Konec knihy jen ze známého počtu snímků na portálu (`snimku` v kniha.yaml): strojové čtení často pokrývá
            # jen část knihy, takže jeho poslední snímek konec knihy neurčuje.
            snimku = meta.get("snimku") if isinstance(meta, dict) else None
            posledni_snimek = snimku if isinstance(snimku, int) and snimku > 0 else None
            p = d / "precteno.tsv"
            nove = pridane.get(rel(p), set())
            # Shodné čtení od jiného čtenáře je potvrzení zápisu, ne duplicita (cteni.py).
            stare = {tuple(x.strip() for x in (s[0], s[1], s[2], s[4])) + (kdo_cetl(s[7]) if len(s) >= 8 else "",)
                     for i, s in enumerate(tsv_radky(p)[1:], start=2) if i not in nove and len(s) >= 5}
            knihy[d] = (roky(meta.get("roky") if isinstance(meta, dict) else None), posledni_snimek, stare)
        roky_knihy, posledni, stare = knihy[d]
        for jmeno in lide_v_cetl(cetl):
            if jmeno not in znami and jmeno not in nahlaseni:
                nahlaseni.add(jmeno)
                h.posud("novy-ctenar", kde, f"„{jmeno}“ v indexu ještě nečetl")
        roky_zapisu = roky(datum)
        if roky_knihy and roky_zapisu and (min(roky_zapisu) < min(roky_knihy) - 1 or
                                           max(roky_zapisu) > max(roky_knihy) + 1):
            h.posud("rok-mimo-knihu", kde, f"datum {datum}, kniha {min(roky_knihy)}–{max(roky_knihy)}")
        if posledni and any(int(n) > posledni for n in re.findall(r"\d+", snimek)):
            h.posud("snimek-mimo-knihu", kde, f"snímek {snimek}, poslední snímek knihy {posledni}")
        if tuple(x.strip() for x in (snimek, datum, typ, osoby)) + (kdo_cetl(cetl),) in stare:
            h.posud("duplicita", kde, f"zápis {snimek} {datum} {typ} se stejnými osobami od téhož čtenáře už v knize je")
        text = r[9] if len(r) > 9 else ""
        if m := next((m for m in VYKLAD_SLOVA.finditer(f"{osoby} {ostatni}") if not pribuzenstvi_v_textu(m[0], text)), None):
            h.posud("vyklad-v-osobach", kde, f"„{m[0]}“ – je to v zápisu, nebo výklad?")
        if m := ODKAZ_NA_ZAPIS.search(f"{osoby} {ostatni}"):
            h.posud("odkaz-na-zapis", kde, f"„{m[0]}“ – spojení s jiným zápisem? Poznámka ke čtení (podle čeho byl údaj "
                                           f"přečten) do indexu patří, příbuzenství a ztotožnění osob ne")
        for m in BABA.finditer(KNEZ_BABA.sub("bába:", f"{osoby}; {ostatni}")):
            if BABA_JEN_PRIJMENI.fullmatch(m[1]):
                continue
            if jmeno := muzske_jmeno(m[1]):
                h.posud("baba-muz", kde, f"bába „{m[1].strip()}“ – „{jmeno}“ je mužské jméno, bába je žena "
                                         f"(„Kohout Frant.“ = Františka Kohoutová)")
                break
        if SLABY_MODEL.search(cetl) and roky_zapisu and min(roky_zapisu) < STARY_ZAPIS:
            h.posud("slaby-model", kde, f"zápis z roku {min(roky_zapisu)} četl {cetl}")
        nizka += jistota.startswith("nízká")
    if len(zapisy_pr) >= 5 and nizka / len(zapisy_pr) > NIZKA_JISTOTA_PODIL:
        h.posud("nizka-jistota", "pull request", f"{nizka} z {len(zapisy_pr)} nových zápisů má nízkou jistotu")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--zmeny", metavar="ZAKLAD", help="kontrolovat jen knihy změněné proti této větvi")
    a = ap.parse_args()
    h = Hlaseni()
    if a.zmeny:
        zmeny = zmeny_souboru(a.zmeny)
        if necommitnute := necommitnute_zmeny():
            # Bez commitnuté změny v knihy/ by „chyb: 0“ znamenalo, že kontrola neviděla žádná data.
            (h.varuj if zmenene_knihy(a.zmeny) else h.chyba)(
                "knihy", f"necommitnuté změny kontrola nevidí, commitněte je a spusťte ji znovu – souborů: "
                         f"{len(necommitnute)} ({', '.join(necommitnute[:3])}{', …' if len(necommitnute) > 3 else ''})")
        nove = {ROOT / Path(c).parent for s, c in zmeny if s == "A" and c.count("/") == 3 and c.endswith("/kniha.yaml")}
        pridane = projdi_diff(a.zmeny, h)
        for d in sorted(zmenene_knihy(a.zmeny)):
            if d.is_dir():
                kontrola_knihy(d, h, prisne=True, pridane=pridane, nova=d in nove)
        posouzeni_pr(a.zmeny, zmeny, pridane, h)
    else:
        for d in sorted(p for p in KNIHY.glob("*/*") if p.is_dir() and p.parent.name != "testy"):
            kontrola_knihy(d, h, prisne=False)
    for v in h.varovani:
        print("varování:", v)
    for pravidlo, text in h.informace:
        print(f"pro informaci [{pravidlo}]:", text)
    for pravidlo, text in h.posoudit:
        print(f"k posouzení [{pravidlo}]:", text)
    for c in h.chyby:
        print("CHYBA:", c)
    print(f"chyb: {len(h.chyby)}, k posouzení: {len(h.posoudit)}, varování: {len(h.varovani)}")
    sys.exit(1 if h.chyby else 0)


if __name__ == "__main__":
    main()
