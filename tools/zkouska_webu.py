"""Zkouška výpočtů pro web (tools/web.py) bez sestavení celého webu: pořadí strojových čtení knihy, hlavní čtení
strany a pokrytí, krátký název knihy, údaje pokusů o doladění a modely se effortem do statistik; přibližné hledání
stránky (web/index.html) v Node.

    python tools/zkouska_webu.py
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import web  # noqa: E402

chyb = 0


def over(podminka, popis):
    global chyb
    print(("ok   " if podminka else "CHYBA") + " " + popis)
    chyb += 0 if podminka else 1


def pis(cesta, radky):
    cesta.write_text("\n".join("\t".join(map(str, r)) for r in radky) + "\n", encoding="utf-8")


STRANKY = ["snimek", "soubor", "sirka_obrazku", "vyska_obrazku", "radku"]
DOLADENI = ["datum", "ruka", "useky", "trenink", "kontrola", "doladeny", "startovni", "tuzka", "jina_cteni", "naskok",
            "vysledek", "cteni", "start", "prepsal", "poznamka"]

with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    for soubor in ("ocr-pero.tsv", "ocr-pp6-x-r1.tsv", "ocr-pp6-x-r2.tsv", "ocr-transkribus-czech-m1.tsv",
                   "ocr-trocr-kurrent.tsv"):
        (d / soubor).write_text("snimek\n", encoding="utf-8")
    # PERO čte strany 1–4, r1 strany 2–3, r2 stranu 4, Transkribus stranu 1, zkušební TrOCR stranu 1.
    pis(d / "stranky.tsv", [STRANKY] + [[s, f"s{s}", 100, 100, 30] for s in (1, 2, 3, 4)])
    pis(d / "stranky-pp6-x-r1.tsv", [STRANKY] + [[s, f"s{s}", 100, 100, 40] for s in (2, 3)])
    pis(d / "stranky-pp6-x-r2.tsv", [STRANKY, [4, "s4", 100, 100, 35]])
    pis(d / "stranky-transkribus-czech-m1.tsv", [STRANKY, [1, "s1", 100, 100, 28]])
    pis(d / "stranky-trocr-kurrent.tsv", [STRANKY, [1, "s1", 100, 100, 31]])
    pis(d / "doladeni.tsv", [DOLADENI,
                             ["2026-12-10", "r1", "2–3", 49, 20, 80.5, 70, "", "", 10, "zapsáno", "ocr-pp6-x-r1.tsv", "", "", ""],
                             ["2026-12-11", "r2", "4", 49, 20, 88.4, 75, "", "", 13, "zapsáno", "ocr-pp6-x-r2.tsv", "", "", ""],
                             ["2026-12-09", "r2", "4", 49, 20, 91.0, 75, "", "", 16, "nevede", "ocr-pp6-x-r2.tsv", "", "", ""]])
    ocr = [{"soubor": "ocr-pero.tsv", "nastroj": "PERO OCR (pero-ocr.fit.vutbr.cz)", "model": "Czech Handwritten",
            "datum": "2026-11-01", "snimky": "1–4"},
           {"soubor": "ocr-transkribus-czech-m1.tsv", "nastroj": "Transkribus",
            "model": "Transkribus Czech Handwriting M1", "datum": "2026-11-05"}]
    cteni = web.cteni(d, ocr)
    poradi = [c["soubor"] for c in cteni]
    over(poradi == ["ocr-pp6-x-r2.tsv", "ocr-pp6-x-r1.tsv", "ocr-transkribus-czech-m1.tsv", "ocr-pero.tsv",
                    "ocr-trocr-kurrent.tsv"],
         "pořadí čtení: změřená podle přesnosti (jen zapsané pokusy), pak Transkribus, PERO, ostatní")
    over(cteni[0].get("presnost") == 88.4, "přesnost čtení je nejlepší zapsaný pokus, ne lepší nezapsaný")
    over(cteni[0]["popis"].startswith("PP-OCRv6 doladěný na ruku písaře · 88,4 % znaků"), "popis doladěného čtení")
    over(cteni[2]["popis"] == "Transkribus – Czech Handwriting M1", "popis bez zdvojeného názvu nástroje")
    over(cteni[3]["popis"] == "PERO OCR – Czech Handwritten (sn. 1–4)", "popis PERO s modelem a snímky")
    strany = web.hlavni_cteni_stran(d, cteni)
    dol = "PP-OCRv6 doladěný na ruku písaře"
    over(strany == {"1": ("Transkribus", 28), "2": (dol, 40), "3": (dol, 40), "4": (dol, 35)},
         "hlavní čtení strany: nejlepší čtení, které stranu má")
    over([c["druh"] for c in cteni][2:] == ["Transkribus", "PERO OCR", "TrOCR bez doladění"],
         "druh čtení: nástroj, u PP-OCRv6 a TrOCR i s doladěním nebo bez")
    over(web.nazvy_jinych_cteni("pero 58.8; PERO asi 55.0; 72.0", ocr) == [["PERO Czech Handwritten", "58,8"],
                                                                          ["PERO", "asi 55,0"], ["jiný model", "72,0"]],
         "jiná čtení pokusu: model čtení z kniha.yaml, neznámý text beze změny")
    over(sum(n for _, n in strany.values()) == 143, "pokrytí počítá každou stranu jednou (součet čtení by byl 264)")

    k = {"nazev": "Sbírka matrik Východočeského kraje, sign.: 117-1 (poř.č. 8086), 1721-1771 – Nový Hrádek NZO (farnost)",
         "farnost": "", "signatura": "117-1"}
    over(web.kratky_nazev(k) == "Nový Hrádek NZO, sign. 117-1", "krátký název: místo a signatura")
    over(web.kratky_nazev({"nazev": "Kotouň 02", "farnost": "Kotouň"}) == "Kotouň 02", "krátký název bez signatury")
    over([web.pismo_ruky({"pismo": "latina"}, "r1"), web.pismo_ruky({"pismo": {"r1": "kurent"}}, "r1"),
          web.pismo_ruky({"pismo": {"r1": "kurent"}}, "r2"), web.pismo_ruky({}, "r1")] == ["latina", "kurent", "", ""],
         "písmo ruky: text pro celou knihu nebo slovník rukou")
    over([web.model_a_effort("Jan Novák + claude-opus-5-5/xhigh 2026-11-05"), web.model_a_effort("claude-fable-5-2/high"),
          web.model_a_effort("gemini-3.8-flash/medium"), web.model_a_effort("Jan Novák 2026-11-05")]
         == [("Claude Opus", "xhigh"), ("Claude Fable", "high"), ("jiný model", "medium"), ("očima (bez modelu)", "")],
         "model a effort čtení do statistik")
    over([web.model_doladeni({"cteni": "ocr-trocr-x-r4.tsv"}),
          web.model_doladeni({"poznamka": "kurent; start german_handwriting (UB Mannheim)"}),
          web.model_doladeni({"poznamka": "startovní model doladěný na jiné knize"}), web.model_doladeni({})]
         == ["TrOCR", "german_handwriting", "", ""], "doladěný model, když to není PP-OCRv6")

# Hledání na webu (web/index.html): přibližné tvary jména a sjednocení starých pravopisů, spuštěné v Node.
html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text(encoding="utf-8")
kod = "\n".join(re.search(vzor, html, re.M | re.S)[0] for vzor in (
    r"^const norm = .*?$", r"^function lev\(.*?^}$", r"^const STARE_PRAVOPISY = .*?^const prvniOk = .*?$",
    r"^function podobne\(.*?^}$", r"^function matcher\(.*?^}$"))
zkouska_js = kod + """
const m = matcher("Kratochvíl", true), tvary = t => m.tvary(t).map(x => x[1]), kral = matcher("Král", true);
const ano = ["Kratochvíl", "Kratochwil", "Kratochwill", "Kratochvýl", "Kratochvílová", "Kratochwilowa", "Kratochwyle"];
const ne = ["Hrabánek", "Krátký", "Chvála", "Gratochvil"];
console.log(JSON.stringify({
  ano: ano.filter(x => !m(x)), ne: ne.filter(x => m(x)),
  presne: [matcher("Kratochvíl", false)("Kratochvil"), matcher("Kratochvíl", false)("Kratochwil")],
  stare: [matcher("Dvořák", true)("Dworzak"), matcher("Svoboda", true)("Swoboda"), matcher("Jan", true)("Bogan")],
  tvary: tvary("otec Kratochwil z Lhoty, kmotr Novák"),
  dve: [matcher("Novák Lhota", true)("Nowak z Lhoty"), matcher("Novák Lhota", true)("Nowak z Brodu")],
  skupiny: [...ano.map(x => m.skupina(0, x)), ...["Král", "Králová", "Kralowa", "Králík", "králová"].map(x => kral.skupina(0, x))],
}));
"""
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "zkouska.mjs").write_text(zkouska_js, encoding="utf-8")
    vystup = subprocess.run(["node", str(Path(tmp) / "zkouska.mjs")], capture_output=True, text=True, encoding="utf-8")
    v = json.loads(vystup.stdout or "{}")
# Kdo zápis četl (cteni.kdo_cetl): jméno před prvním modelem nebo datem, poznámka za ním jménem není.
for cetl, kdo in (("Jan Novák + claude-opus-5-5/xhigh 2026-11-05", "Jan Novák"), ("Jan Novák 2026-11-05", "Jan Novák"),
                  ("claude-opus-5-5/high 2026-12-23, druhé čtení claude-opus-5-5/xhigh 2026-12-23", ""),
                  ("J. N. + claude-opus-5-5/medium 2026-12-13, kmotry doplnil claude-opus-5-5/medium 2026-12-16", "J. N."),
                  ("claude-opus-5-5/medium (z rodokmenu, přeneseno 2026-12-18)", ""), ("Copilot gpt-4.1/neuvedeno", ""),
                  ("agent1492-cell + claude-opus-5-5/medium 2026-11-06 až 2026-12-04", "agent1492-cell"),
                  ("anonym + claude-opus-5-5/high 2026-12-23", "Anonym"), ("Jan Novák ověřil pe-pan", "Jan Novák"),
                  ("Jan Novák + antigravity/neuvedeno 2026-12-26", "Jan Novák"), ("antigravity/neuvedeno 2026-12-26", ""),
                  ("pe-pan 2026-11-05", "")):
    over(web.kdo_cetl(cetl) == kdo, f"čtenář z cetl „{cetl}“ je „{kdo}“ (vyšlo „{web.kdo_cetl(cetl)}“)")

over(v.get("ano") == [], f"přibližně najde staré tvary a koncovky jména (nenašlo: {v.get('ano')})")
over(v.get("ne") == [], f"přibližně nenajde jiná jména (našlo: {v.get('ne')})")
over(v.get("presne") == [True, False], "bez „přibližně“ jen přesně, bez ohledu na diakritiku")
over(v.get("stare") == [True, True, False], "starý pravopis Dworzak a Swoboda; krátké Jan jen od začátku slova")
over(v.get("tvary") == ["Kratochwil"], "tvary: slovo textu, které se našlo")
over(v.get("dve") == [True, False], "víc slov dotazu: musí se najít všechna")
over(v.get("skupiny") == ["kratochvil"] * 7 + ["kral", "kral", "kral", "kralik", "_kral"],
     f"skupiny tvarů: koncovky a pravopisy jednoho jména spolu, jiné jméno a malé písmeno zvlášť ({v.get('skupiny')})")

print("všechno prošlo" if not chyb else f"chyb: {chyb}")
sys.exit(1 if chyb else 0)
