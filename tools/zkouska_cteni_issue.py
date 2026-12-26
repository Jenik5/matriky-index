"""Zkouška tools/cteni_issue.py bez GitHubu a bez OCR: umělá příprava knihy, převzetí dobrého i vadného přepisu,
šablony z dřívější přípravy, plán tréninku, výsledky a popis pull requestu. Kniha testy/cteni-zkouska vznikne
v indexu jen dočasně a na konci se smaže.

    python tools/zkouska_cteni_issue.py [--nechat]
"""
import argparse
import base64
import csv
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
INDEX = Path(__file__).resolve().parent.parent
SKRIPT = INDEX / "tools" / "cteni_issue.py"
KNIHA = "testy/cteni-zkouska"
REPO = "nekdo/matriky-index"

ap = argparse.ArgumentParser()
ap.add_argument("--nechat", action="store_true", help="nemazat zkušební knihu a pracovní složku")
a = ap.parse_args()

tmp = Path(tempfile.mkdtemp(prefix="cteni-zkouska-"))
kniha_dir = INDEX / "knihy" / KNIHA
prace = tmp / "prace" / KNIHA
chyby = []


def over(podminka, popis):
    print(("ok   " if podminka else "CHYBA ") + popis)
    if not podminka:
        chyby.append(popis)


def spust(*args, ocekavany=0):
    hodnoty = tmp / "hodnoty.env"
    hodnoty.write_text("", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_OUTPUT"}
    env.update(PYTHONUTF8="1", CTENI_HODNOTY=str(hodnoty))
    r = subprocess.run([sys.executable, "-I", str(SKRIPT), *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", env=env)
    if r.returncode != ocekavany:
        print(r.stdout, r.stderr)
    over(r.returncode == ocekavany, f"{args[0]}: návratový kód {r.returncode} (čekán {ocekavany})")
    vysl = {}
    for radek in hodnoty.read_text(encoding="utf-8").splitlines():
        k, _, v = radek.partition("=")
        vysl[k] = v
    return vysl


def pis_tsv(p, hlavicka, radky):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\t".join(hlavicka) + "\n" + "".join("\t".join(map(str, r)) + "\n" for r in radky),
                 encoding="utf-8")


def priprav_umelou_knihu(d):
    """Pracovní složka jako po ocr.py priprav: 8 snímků po 2 stranách a 15 řádcích, ruce r1 (k doladění),
    r2 (bez tréninku) a r3 (málo řádků)."""
    for sn in range(1, 9):
        radky = []
        for strana, x0 in (("L", 100), ("R", 1300)):
            for i in range(15):
                radky.append({"id": f"{sn:04d}{strana}_{i:02d}", "snimek": sn, "strana": strana, "y": 100 + i * 60,
                              "x0": x0, "x1": x0 + 900, "top": 70 + i * 60, "bottom": 130 + i * 60, "sirka": 900,
                              "styl": [0.1] * 8})
        p = d / "radky" / f"{sn:04d}" / "radky.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"soubor": f"{sn:04d}", "w": 2400, "h": 1800, "radky": radky}), encoding="utf-8")
    pis_tsv(d / "useky.tsv", ["usek", "ruka", "od", "do", "radku", "roky", "ladit"],
            [[1, "r1", "0001L_00", "0005R_14", 150, "", "ano"], [2, "r2", "0006L_00", "0008L_14", 75, "", "ano"],
             [3, "r3", "0008R_00", "0008R_14", 15, "", "ne"]])
    pis_tsv(d / "shoda.tsv", ["ruka", "snimky", "radku", "shoda", "doporuceni"],
            [["r1", "1,3,5", 90, "72.5", "doladit"], ["r2", "6,7,8", 60, "88.0", "bez tréninku"]])
    (d / "stav.json").write_text('{"stazeno": true, "radky": true, "useky": true}', encoding="utf-8")
    sablona = [[f"{sn:04d}{st}_{i:02d}", "trenink"] for sn in (1, 3, 5) for st in "LR" for i in range(15)][:50] + \
        [[f"{sn:04d}L_{i:02d}", "kontrola"] for sn in (2, 4) for i in range(10)]
    pis_tsv(d / "ruce" / "r1" / "prepis.tsv", ["radek", "ucel", "text", "jistota", "vyradit", "poznamka"],
            [r + ["", "", "", ""] for r in sablona])
    pis_tsv(d / "ruce" / "r2" / "prepis.tsv", ["radek", "ucel", "text", "jistota", "vyradit", "poznamka"],
            [[f"0006L_{i:02d}", "trenink", "", "", "", ""] for i in range(15)])
    (d / "ruce" / "r1" / "prepis.html").write_text("<!doctype html>", encoding="utf-8")
    (d / "useky.html").write_text("<!doctype html>", encoding="utf-8")
    from PIL import Image
    (d / "skeny").mkdir(exist_ok=True)
    for sn in range(1, 9):
        Image.new("L", (2400, 1800), 230).save(d / "skeny" / f"{sn:04d}.jpg")
        for strana in "LR":
            for i in range(15):
                Image.new("L", (900, 80), 200).save(d / "radky" / f"{sn:04d}" / f"{sn:04d}{strana}_{i:02d}.png")
    pis_tsv(d / "ruce" / "r1" / "napovedy.tsv", ["snimek", "datum", "osoby"], [["1L", "1701-02-03", "Jan Novák"]])
    return sablona


def prepis_soubor(p, sablona, uprav=None):
    radky = [[rid, ucel, f"Pokrztien gest Jan Syn {i}", "jistá", "", ""] for i, (rid, ucel) in enumerate(sablona)]
    if uprav:
        uprav(radky)
    pis_tsv(p, ["radek", "ucel", "text", "jistota", "vyradit", "poznamka"], radky)
    return p


def komentar(telo, kid=1, login="ctenar-1"):
    p = tmp / f"komentar-{kid}.json"
    p.write_text(json.dumps({"id": kid, "body": telo, "user": {"login": login},
                             "updated_at": "2026-12-11T10:00:00Z"}), encoding="utf-8")
    return p


try:
    if kniha_dir.exists():
        shutil.rmtree(kniha_dir)
    kniha_dir.mkdir(parents=True)
    (kniha_dir / "kniha.yaml").write_text('archiv: "testy"\nkniha: "cteni-zkouska"\nnazev: "Zkouška cteni_issue"\n'
                                          'roky: "1700–1710"\nimport:\n  prefix: "cz"\n', encoding="utf-8")
    sablona = priprav_umelou_knihu(prace)

    # kniha z issue
    def issue(titul, telo=""):
        p = tmp / "issue.json"
        p.write_text(json.dumps({"title": titul, "body": telo}), encoding="utf-8")
        return p
    v = spust("kniha", issue("Čtu: vca/62112025"), tmp)
    over(v.get("kniha") == "vca/62112025" and v.get("archiv") == "vca", "kniha z názvu issue")
    v = spust("kniha", issue("Čtu: Deštné", "https://aron.vychodoceskearchivy.cz/apu/62112025-c223-45e1-930d-5bba354316cc"), tmp)
    over(v.get("kniha") == "vca/62112025", "kniha z odkazu na ARON v textu issue")
    v = spust("kniha", issue("Čtu: testy/cteni-zkouska"), tmp, ocekavany=1)
    over(v.get("ok") == "0" and "nestáhnou" in (tmp / "chyba.md").read_text(encoding="utf-8"),
         "archiv, který skripty nestáhnou, se odmítne")
    v = spust("kniha", issue("Čtu: nějaká kniha"), tmp, ocekavany=1)
    over("Čtu: <archiv>/<kniha>" in (tmp / "chyba.md").read_text(encoding="utf-8"), "issue bez knihy: návod k názvu")
    v = spust("kniha", issue("Čtu: vca/62112025 a vca/0484f35a"), tmp, ocekavany=1)
    over("víc knih" in (tmp / "chyba.md").read_text(encoding="utf-8"), "dvě knihy v názvu se odmítnou")
    v = spust("kniha", issue("Čtu: vca/62112025; rm -rf / `id` $(id)"), tmp)
    over(v.get("kniha") == "vca/62112025", "zbytek názvu se ignoruje")

    # kostra a rozbalení
    zipp = tmp / "kostra.zip"
    spust("kostra", prace, zipp)
    with zipfile.ZipFile(zipp) as z:
        jmena = z.namelist()
        r0 = json.loads(z.read("radky/0001/radky.json"))["radky"][0]
    over("ruce/r1/prepis.tsv" in jmena and "useky.tsv" in jmena and "styl" not in r0, "kostra bez stylu, se šablonami")
    stara = tmp / "stara"
    spust("rozbal", zipp, stara)
    over((stara / "ruce" / "r1" / "prepis.tsv").exists(), "rozbalení kostry")
    zle = tmp / "zle.zip"
    with zipfile.ZipFile(zle, "w") as z:
        z.writestr("../venku.txt", "x")
    spust("rozbal", zle, tmp / "zle", ocekavany=2)
    over(not (tmp / "venku.txt").exists(), "kostra s cizí cestou se nerozbalí")

    # šablony z dřívější přípravy
    nova = tmp / "nova" / KNIHA
    priprav_umelou_knihu(nova)
    shutil.rmtree(nova / "ruce")
    spust("sablony-pred", stara, nova)
    v = spust("sablony-po", stara, nova)
    over(v.get("znovu") == "" and (nova / "ruce" / "r1" / "prepis.tsv").exists(), "stejné řádky: šablona zůstane")
    j = nova / "radky" / "0003" / "radky.json"
    d = json.loads(j.read_text(encoding="utf-8"))
    d["radky"][0]["top"] += 2
    j.write_text(json.dumps(d), encoding="utf-8")
    v = spust("sablony-po", stara, nova)
    over(v.get("znovu") == "" and (nova / "ruce" / "r1" / "prepis.tsv").exists(),
         "řádek posunutý o 2 px (jiný procesor): šablona zůstane")
    d["radky"][0]["top"] += 3
    j.write_text(json.dumps(d), encoding="utf-8")
    v = spust("sablony-po", stara, nova)
    over(v.get("znovu") == "r1" and not (nova / "ruce" / "r1" / "prepis.tsv").exists(),
         "posunutý řádek: šablona se zahodí, ruka dostane nové podklady")

    # příprava a stav
    stav = tmp / "stav.json"
    stav.write_text("{}", encoding="utf-8")
    v = spust("priprava", prace, stav, tmp / "priprava", "--kniha", KNIHA, "--issue", 7, "--run", 111, "--repo", REPO)
    s = json.loads(stav.read_text(encoding="utf-8"))
    over(v.get("hleda") == "1" and s["ruce"]["r1"].get("otisk") and s["ruce"]["r2"]["doporuceni"] == "bez tréninku"
         and not s["ruce"]["r3"]["ladit"], "příprava: ruce, doporučení a otisk šablony")
    assets = (tmp / "priprava" / "assets.tsv").read_text(encoding="utf-8")
    over("testy-cteni-zkouska-r1-prepis.html" in assets and "testy-cteni-zkouska-useky.html" in assets
         and "r2-prepis" not in assets, "příprava: podklady do vydání")
    kom = (tmp / "priprava" / "komentar.md").read_text(encoding="utf-8")
    over("releases/download/podklady-k-prepisu/testy-cteni-zkouska-r1-prepis.html" in kom and "Jméno:" in kom,
         "příprava: komentář s odkazem na prepis.html a návodem")

    spust("stav-komentar", stav, tmp / "stav.md", "--repo", REPO)
    telo = (tmp / "stav.md").read_text(encoding="utf-8")
    podvrh = "<!-- cteni-stav -->\n<!-- cteni-stav:" + base64.b64encode(b'{"kniha":"vca/x"}').decode() + " -->"
    (tmp / "komentare.json").write_text(json.dumps([[
        {"id": 5, "user": {"login": "github-actions[bot]"}, "body": telo},
        {"id": 6, "user": {"login": "utocnik"}, "body": podvrh}]]), encoding="utf-8")
    v = spust("stav", tmp / "komentare.json", tmp / "stav2.json")
    over(v.get("stav_id") == "5" and v.get("kniha") == KNIHA and v.get("pripraveno") == "1",
         "stav jen z komentáře workflow, podvržený se ignoruje")
    over(json.loads((tmp / "stav2.json").read_text(encoding="utf-8")) == s, "stav projde komentářem beze změny")

    # převzetí přepisu
    url = "[prepis.tsv](https://github.com/user-attachments/files/1/prepis.tsv)"
    dobry = prepis_soubor(tmp / "dobry" / "prepis.tsv", sablona,
                          lambda r: (r[3].__setitem__(3, "nejistá"), r[4].__setitem__(4, "ano")))
    v = spust("prepis", komentar(f"Jméno: Jan Novák\n{url}"), prace, stav, tmp / "p1", "--kniha", KNIHA,
              "--issue", 7, "--repo", REPO, "--soubor", dobry)
    s = json.loads(stav.read_text(encoding="utf-8"))
    p = s["ruce"]["r1"].get("prepis", {})
    over(v.get("prijato") == "r1" and p.get("prepsal") == "Jan Novák" and p.get("datum") == "2026-12-11"
         and p.get("trenink") == 49 and p.get("kontrola") == 20 and p.get("nejistych") == 1,
         "dobrý přepis: převzatý, počty řádků")
    over(v.get("opraveno") == "0", "první přepis ruky není oprava")
    pr = list(csv.DictReader(open(kniha_dir / "prepisy-radku.tsv", encoding="utf-8"), delimiter="\t"))
    over(len(pr) == 69 and pr[0]["prepsal"] == "Jan Novák 2026-12-11" and pr[0]["soubor"] == "cz_0001",
         "dobrý přepis: řádky v prepisy-radku.tsv s polohou a jménem")
    v = spust("prepis", komentar(f"Jméno: Jan Novák\n{url}", kid=2), prace, stav, tmp / "p2", "--kniha", KNIHA,
              "--issue", 7, "--repo", REPO, "--soubor", dobry)
    over(v.get("odpovedet") == "0", "tentýž soubor podruhé: bez odpovědi")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("__MACOSX/._prepis.tsv", "x")
        z.writestr("slozka/prepis.tsv", dobry.read_bytes())
    zp = tmp / "zip" / "prepis.zip"
    zp.parent.mkdir()
    zp.write_bytes(buf.getvalue())
    v = spust("prepis", komentar("Přepsala: Marie Dvořáková\n[prepis.zip](https://github.com/user-attachments/files/2/prepis.zip)", kid=3),
              prace, stav, tmp / "p3", "--kniha", KNIHA, "--issue", 7, "--repo", REPO, "--soubor", zp)
    pr = list(csv.DictReader(open(kniha_dir / "prepisy-radku.tsv", encoding="utf-8"), delimiter="\t"))
    over(v.get("prijato") == "r1" and len(pr) == 138, "přepis v zipu od jiného čtenáře: další řádky")

    def vadny(nazev, uprav, ocekavam):
        f = prepis_soubor(tmp / nazev / "prepis.tsv", sablona, uprav)
        v = spust("prepis", komentar(f"[prepis.tsv](https://github.com/user-attachments/files/9/prepis.tsv)",
                                     kid=nazev), prace, stav, tmp / nazev, "--kniha", KNIHA, "--issue", 7,
                  "--repo", REPO, "--soubor", f)
        text = (tmp / nazev / "komentar.md").read_text(encoding="utf-8") if (tmp / nazev / "komentar.md").exists() else ""
        over(v.get("prijato") == "" and ocekavam in text, f"vadný přepis ({nazev}): „{ocekavam}“")

    vadny("cizi-id", lambda r: r[0].__setitem__(0, "0009L_00"), "není v podkladech ruky r1")
    vadny("ucel", lambda r: r[0].__setitem__(1, "kontrola"), "účel kontrola, v podkladech trenink")
    vadny("dvakrat", lambda r: r[1].__setitem__(0, r[0][0]), "je v souboru dvakrát")
    vadny("ridici", lambda r: r[0].__setitem__(2, "Jan\x07"), "řídicí znaky")
    vadny("uvozovka", lambda r: r[0].__setitem__(2, '"dtto" Jan'), "uvozovka")
    vadny("malo", lambda r: [x.__setitem__(2, "") for x in r[:40]], "aspoň 20")
    vadny("tvar-id", lambda r: r[0].__setitem__(0, "../../etc"), "nemá tvar")
    vadny("svislitko", lambda r: r[0].__setitem__(2, "Jan|Syn"), "do přepisu řádku nepatří")
    f = tmp / "kodovani" / "prepis.tsv"
    f.parent.mkdir()
    f.write_bytes("radek\tucel\ttext\n0001L_00\ttrenink\tPokřtěn\n".encode("cp1250"))
    v = spust("prepis", komentar(url, kid=20), prace, stav, tmp / "kodovani", "--kniha", KNIHA, "--issue", 7,
              "--repo", REPO, "--soubor", f)
    over("UTF-8" in (tmp / "kodovani" / "komentar.md").read_text(encoding="utf-8"), "soubor v cp1250 se odmítne")
    f = tmp / "jiny" / "poznamky.txt"
    f.parent.mkdir()
    f.write_text("jen poznámky ke knize", encoding="utf-8")
    v = spust("prepis", komentar("[poznamky.txt](https://github.com/user-attachments/files/3/poznamky.txt)", kid=21),
              prace, stav, tmp / "jiny", "--kniha", KNIHA, "--issue", 7, "--repo", REPO, "--soubor", f)
    over(v.get("odpovedet") == "0", "příloha, která není přepis, se přejde bez odpovědi")
    over(sum(1 for _ in open(kniha_dir / "prepisy-radku.tsv", encoding="utf-8")) == 139,
         "vadné přepisy nic nezapsaly")

    # přepis z formuláře na webu: komentář bota s blokem ```tsv
    sys.path.insert(0, str(INDEX / "tools"))
    import cteni_issue as ci  # noqa: E402
    vlozeny = prepis_soubor(tmp / "vlozeny" / "prepis.tsv", sablona, lambda r: r[0].__setitem__(2, "Pokrztien w Lhotie"))
    telo_bota = (f"{ci.VLOZENY_ZNACKA}\nPřepis ruky **r1** z formuláře na webu indexu.\nJméno: Eva Malá\n\n```tsv\n"
                 + vlozeny.read_text(encoding="utf-8").rstrip("\n") + "\n```\n")
    over((ci.prepis_v_textu(telo_bota.replace("\n", "\r\n")) or b"").replace(b"\r\n", b"\n") == ci.prepis_v_textu(telo_bota),
         "blok ```tsv v komentáři s konci řádků CRLF (komentář z prohlížeče nebo gh)")
    over(ci.jmeno_z_komentare("x\r\nJméno: Jan Novák + claude-opus-5-5/high\r\n", "") == "Jan Novák + claude-opus-5-5/high"
         , "jméno přepisujícího i s modelem a effortem")
    kb = tmp / "komentar-bota.json"
    kb.write_text(json.dumps({"id": 77, "body": telo_bota, "user": {"login": "matriky-prepis[bot]", "type": "Bot"},
                              "updated_at": "2026-12-12T09:00:00Z"}), encoding="utf-8")
    v = spust("prepis", kb, prace, stav, tmp / "pweb", "--kniha", KNIHA, "--issue", 7, "--repo", REPO)
    s = json.loads(stav.read_text(encoding="utf-8"))
    p = s["ruce"]["r1"]["prepis"]
    over(v.get("prijato") == "r1" and p["zdroj"] == "komentar" and p["prepsal"] == "Eva Malá" and p["komentar"] == 77
         and p["datum"] == "2026-12-12", "přepis z webu (komentář bota): převzatý, jméno z řádku Jméno")
    over(v.get("opraveno") == "1", "další přepis téže ruky je oprava")
    over(any(r["text"] == "Pokrztien w Lhotie" and r["prepsal"] == "Eva Malá 2026-12-12"
             for r in csv.DictReader(open(kniha_dir / "prepisy-radku.tsv", encoding="utf-8"), delimiter="\t")),
         "přepis z webu: řádky v prepisy-radku.tsv")
    over(ci.obnov_prepis(s, "r1", prace, komentar=kb) == "Eva Malá 2026-12-12", "trénink obnoví přepis z komentáře")
    spatny = tmp / "komentar-zmeneny.json"
    spatny.write_text(json.dumps({"id": 77, "body": telo_bota.replace("w Lhotie", "v Lhotě")}), encoding="utf-8")
    try:
        ci.obnov_prepis(s, "r1", prace, komentar=spatny)
        over(False, "změněný komentář se odmítne")
    except ci.Chyba:
        over(True, "změněný komentář se odmítne")
    zly = tmp / "komentar-zly.json"
    zly.write_text(json.dumps({"id": 78, "body": f"{ci.VLOZENY_ZNACKA}\nJméno: X\n\n```tsv\nradek\tucel\ttext\n0009L_00\ttrenink\tx\n```",
                               "user": {"login": "matriky-prepis[bot]"}}), encoding="utf-8")
    v = spust("prepis", zly, prace, stav, tmp / "pzly", "--kniha", KNIHA, "--issue", 7, "--repo", REPO)
    over(v.get("prijato") == "" and "Přepis z formuláře na webu jsem nepřevzal" in
         (tmp / "pzly" / "komentar.md").read_text(encoding="utf-8"), "vadný přepis z webu: odpověď bez názvu přílohy")

    # podklady formuláře a kontrolní řádky pro web
    spust("formular", prace, "r1", tmp / "formular.json", "--kniha", KNIHA)
    f = json.loads((tmp / "formular.json").read_text(encoding="utf-8"))
    over(len(f["radky"]) == 70 and f["radky"][0]["img"].startswith("data:image/jpeg;base64,")
         and f["radky"][0]["ram"] == [100, 70, 1000, 130] and set(f["snimky"]) == {"1", "2", "3", "4"}
         and f["snimky"]["1"]["meritko"] == round(1400 / 2400, 5) and f["napovedy"] == {"1L": ["1701-02-03 Jan Novák"]},
         "formulář: výřezy, poloha řádku, zmenšené snímky a nápovědy")
    kd = prace / "ruce" / "r1" / "kontrola"
    kd.mkdir(exist_ok=True)
    from PIL import Image
    Image.new("L", (900, 80), 200).save(kd / "0002L_00.png")
    (kd / "0002L_00.gt.txt").write_text("Pokrztien gest", encoding="utf-8")
    (kd / "0002L_00.model.txt").write_text("Pokrztien yest", encoding="utf-8")
    (prace / "ruce" / "r1" / "presnost.json").write_text('{"presnost": {"model": 88.4, "start": 82.6}}', encoding="utf-8")
    spust("kontrola", prace, "r1", tmp / "kontrola.json", "--kniha", KNIHA)
    k = json.loads((tmp / "kontrola.json").read_text(encoding="utf-8"))
    over(k["radky"][0]["prepis"] == "Pokrztien gest" and k["radky"][0]["model"] == "Pokrztien yest"
         and k["presnost"]["presnost"]["model"] == 88.4, "kontrolní řádky pro stránku výsledku")
    v = spust("priprava", prace, tmp / "stav-f.json", tmp / "priprava-f", "--kniha", KNIHA, "--issue", 7, "--run", 3,
              "--repo", REPO, "--formulare")
    over("testy-cteni-zkouska-r1-formular.json" in (tmp / "priprava-f" / "assets.tsv").read_text(encoding="utf-8")
         and "cist.html#prepis/testy/cteni-zkouska/r1" in (tmp / "priprava-f" / "komentar.md").read_text(encoding="utf-8"),
         "příprava s formuláři: podklady pro web do vydání a odkaz na formulář v komentáři")

    # data webu: strom knih, ruce hledající čtenáře, výsledky
    site, vyd = tmp / "_site", tmp / "vydani"
    vyd.mkdir()
    (vyd / "vca-9765b1ce-r2-formular.json").write_text("{}", encoding="utf-8")
    (vyd / "vca-9765b1ce-r3-kontrola.json").write_text("{}", encoding="utf-8")
    (tmp / "issues.json").write_text(json.dumps([{
        "issue": 12, "title": "Čtu: vca/9765b1ce", "state": "open", "labels": ["čtu"], "stav": {
            "kniha": "vca/9765b1ce", "priprava": {"run": 5}, "ruce": {
                "r2": {"ladit": True, "doporuceni": "doladit", "radku": 900, "useky": "3L–40R"},
                "r3": {"ladit": True, "doporuceni": "doladit", "prepis": {"prepsal": "Eva Malá", "datum": "2026-12-12",
                                                                          "trenink": 50, "kontrola": 20},
                       "vysledek": {"stav": "zapsáno", "cteni": "ocr-pp6-9765b1ce-r3.tsv", "presnost": {"model": 87.0}}}}}},
        {"issue": 13, "title": "Čtu: vca/0484f35a", "state": "open", "labels": ["čtu", "připravit"], "stav": {}}]),
        encoding="utf-8")
    spust("web", site, "--repo", REPO, "--vydani", vyd, "--issues", tmp / "issues.json")
    kn = {x["id"]: x for x in json.loads((site / "data" / "cteni-knihy.json").read_text(encoding="utf-8"))}
    ruce = json.loads((site / "data" / "cteni-ruce.json").read_text(encoding="utf-8"))
    vys = json.loads((site / "data" / "cteni-vysledky.json").read_text(encoding="utf-8"))
    over(kn["vca/9765b1ce"]["stav"] == "pripraveno" and kn["vca/9765b1ce"]["kraj"] == "Královéhradecký"
         and kn.get("vca/0484f35a", {}).get("stav") in ("pripravuje", None) and "testy/cteni-zkouska" not in kn,
         "web: strom knih s krajem a stavem čtení")
    over(ruce == [{"kniha": "vca/9765b1ce", "ruka": "r2", "issue": 12, "radku": 900, "useky": "3L–40R",
                   "formular": "prepis/vca-9765b1ce-r2-formular.json"}], "web: ruka hledající čtenáře s formulářem")
    over(len(vys) == 1 and vys[0]["ruka"] == "r3" and vys[0]["kontrolni"] == "vysledky/vca-9765b1ce-r3-kontrola.json"
         and vys[0]["prepsal"] == "Eva Malá", "web: výsledek ruky s kontrolními řádky")
    over((site / "cist.html").exists() and (site / "prepis" / "vca-9765b1ce-r2-formular.json").exists()
         and (site / "vzor" / "chyba.png").exists()
         and json.loads((site / "data" / "cteni-config.json").read_text(encoding="utf-8"))["relay"] == "",
         "web: stránka, podklady, vzory a prázdná adresa prostředníka")
    over(json.loads((site / "data" / "cteni-opravy.json").read_text(encoding="utf-8")) == [],
         "web: bez štítku „k opravě“ není co opravovat")
    (vyd / "vca-9765b1ce-r3-formular.json").write_text("{}", encoding="utf-8")
    s_opravou = json.loads((tmp / "issues.json").read_text(encoding="utf-8"))
    s_opravou[0]["labels"].append("k opravě")
    (tmp / "issues-oprava.json").write_text(json.dumps(s_opravou), encoding="utf-8")
    spust("web", tmp / "_site_oprava", "--repo", REPO, "--vydani", vyd, "--issues", tmp / "issues-oprava.json")
    over(json.loads((tmp / "_site_oprava" / "data" / "cteni-opravy.json").read_text(encoding="utf-8"))
         == [{"kniha": "vca/9765b1ce", "ruka": "r3", "issue": 12, "formular": "prepis/vca-9765b1ce-r3-formular.json"}],
         "web: převzatý přepis se štítkem „k opravě“ jde opravit")

    # jméno z komentáře
    over(ci.jmeno_z_komentare("Jméno: <b>Eva</b> @admin #3", "x") == "b Eva /b admin 3", "jméno bez značek @, #, <, >")
    over(ci.jmeno_z_komentare("bez jména", "ctenar-1") == "ctenar-1", "bez jména: účet na GitHubu")
    over(ci.md("@kdo #12 `x` <img>") == "@​kdo #​12 x img", "text do komentáře bez označení a HTML")

    # plán, výsledky a pull request
    v = spust("plan", stav, tmp)
    plan = json.loads(v.get("plan", "[]"))
    over(plan == [{"ruka": "r1", "bez": False}, {"ruka": "r2", "bez": True}], "plán: trénink r1, čtení r2")
    sha = json.loads(stav.read_text(encoding="utf-8"))["ruce"]["r1"]["prepis"]["sha256"]
    vys = tmp / "vysledky"
    vys.mkdir()
    (vys / "vysledek-r1.json").write_text(json.dumps({
        "ruka": "r1", "bez": False, "stav": "zapsáno", "cteni": "ocr-pp6-cteni-zkousk-r1.tsv", "prepis_sha256": sha,
        "presnost": {"model": 88.4, "start": 82.6, "tz": 74.7}, "radku": 20}), encoding="utf-8")
    (vys / "vysledek-r2.json").write_text(json.dumps({"ruka": "r2", "bez": True, "stav": "bez tréninku",
                                                       "cteni": "ocr-pp6start-cteni-zkousk-r2.tsv"}), encoding="utf-8")
    v = spust("vysledky", stav, vys, tmp / "zaver", "--issue", 7, "--run", 222, "--repo", REPO)
    kom = (tmp / "zaver" / "komentar.md").read_text(encoding="utf-8")
    over(v.get("zmena") == "1" and "88,4 / 82,6 / 74,7 %" in kom, "výsledky do stavu a komentáře")
    v = spust("plan", stav, tmp)
    over(v.get("pocet") == "0", "po tréninku není co trénovat")
    v = spust("pr", stav, tmp, "--issue", 7, "--repo", REPO)
    body = (tmp / "pr.md").read_text(encoding="utf-8")
    titul = (tmp / "titul.txt").read_text(encoding="utf-8")
    over(v.get("hotovo") == "1" and "Closes #7" in body and titul.startswith(f"{KNIHA}: čtení doladěným modelem"),
         "pull request: název a Closes, když má výsledek každá ruka")

    # zápis z webu: tělo issue od prostředníka (worker.js) převede z_issue.py stejně jako formulář Nové čtení
    if shutil.which("node"):
        zapis = {"kniha": KNIHA, "snimek": "3R", "datum": "1790-03-01", "typ": "N", "obec": "Lhota 7",
                 "osoby": "dítě: Jan; otec: Václav Novák", "ostatni": "kmotr Jan Kříž", "jistota": "vysoká",
                 "text": "Dne 1. Března|pokřtěn Jan"}
        skript = ("import { overZapis, teloZapisu } from './tools/cteni_relay/worker.js';"
                  "const z = JSON.parse(process.argv[1]);"
                  "process.stdout.write(teloZapisu([overZapis(z, 2026)], 'Eva Malá + claude-opus-5-5/xhigh 2026-12-16', 0));")
        r = subprocess.run(["node", "--input-type=module", "-e", skript, json.dumps(zapis, ensure_ascii=False)],
                           cwd=INDEX, capture_output=True, text=True, encoding="utf-8")
        udalost = tmp / "udalost-zapis.json"
        udalost.write_text(json.dumps({"issue": {"number": 99, "user": {"login": "matriky-index-prepis[bot]"},
                                                 "body": r.stdout}}, ensure_ascii=False), encoding="utf-8")
        z = subprocess.run([sys.executable, "-I", str(INDEX / "tools" / "z_issue.py"), str(udalost), str(tmp / "zapis")],
                           capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})
        radky = (kniha_dir / "precteno.tsv").read_text(encoding="utf-8").splitlines() if (kniha_dir / "precteno.tsv").exists() else []
        over(r.returncode == 0 and z.returncode == 0 and "Closes #99" in (tmp / "zapis" / "pr.md").read_text(encoding="utf-8")
             and radky[-1] == "3R\t1790-03-01\tN\tLhota 7\tdítě: Jan; otec: Václav Novák\tkmotr Jan Kříž\tvysoká\t"
                              "Eva Malá + claude-opus-5-5/xhigh 2026-12-16\t\tDne 1. Března|pokřtěn Jan",
             "zápis z webu: tělo issue od prostředníka převede z_issue.py na řádek precteno.tsv")

        # prosba o přečtení celou cestou: tělo issue od prostředníka → seznam proseb na webu → čtení s číslem prosby
        # → popis pull requestu → číslo prosby pro prosba-precteno.yml
        skript = ("import { overProsbu, teloProsby } from './tools/cteni_relay/worker.js';"
                  "process.stdout.write(teloProsby(overProsbu(JSON.parse(process.argv[1]), 2026), 'https://web/'));")
        def telo_prosby(d):
            return subprocess.run(["node", "--input-type=module", "-e", skript, json.dumps(d, ensure_ascii=False)], cwd=INDEX,
                                  capture_output=True, text=True, encoding="utf-8").stdout
        prosba = {"kniha": KNIHA, "snimek": "3R", "typ": "N", "rok": "1790", "radek": "14", "ram": "100,200,900,60",
                  "soubor": "0003", "osoby": "otec: Václav Novák[?]", "ocr": "Dne 1. Marcze pokrz"}
        (tmp / "issues-prosby.json").write_text(json.dumps([
            {"issue": 120, "title": "Prosba", "state": "open", "labels": ["prosba"], "body": telo_prosby(prosba)},
            {"issue": 121, "title": "Prosba", "state": "open", "labels": ["prosba", "přečteno"], "body": telo_prosby({**prosba, "snimek": "4L"})},
            {"issue": 122, "title": "Prosba", "state": "open", "labels": ["prosba"],
             "body": telo_prosby(prosba).replace('"rok":"1790"', '"rok":"2000"')},
            {"issue": 123, "title": "Prosba", "state": "open", "labels": ["prosba"], "body": "<!-- prosba-web -->\nruční text"},
            {"issue": 124, "title": "Čtení z webu", "state": "closed", "state_reason": "completed", "labels": ["nové čtení"],
             "body": r.stdout}], ensure_ascii=False), encoding="utf-8")
        site2 = tmp / "_site2"
        spust("web", site2, "--repo", REPO, "--issues", tmp / "issues-prosby.json")
        prosby = {p["issue"]: p for p in json.loads((site2 / "data" / "prosby.json").read_text(encoding="utf-8"))}
        over(set(prosby) == {120, 121} and prosby[120]["stav"] == "ceka" and prosby[121]["stav"] == "precteno"
             and prosby[120]["radek"] == "14" and prosby[120]["nazev"] == "Zkouška cteni_issue",
             "web: prosby z issues, mladší než lhůta a ručně upravené vynechané")
        over(json.loads((site2 / "data" / "zapisy-web.json").read_text(encoding="utf-8")) == {"124": "v-indexu"},
             "web: stav dávky zápisů z webu")
        r = subprocess.run(["node", "--input-type=module", "-e",
                            "import { overZapis, teloZapisu } from './tools/cteni_relay/worker.js';"
                            "const z = JSON.parse(process.argv[1]);"
                            "process.stdout.write(teloZapisu([overZapis(z, 2026)], 'Eva Malá 2026-12-16', 120));",
                            json.dumps({**zapis, "snimek": "4L"}, ensure_ascii=False)],
                           cwd=INDEX, capture_output=True, text=True, encoding="utf-8")
        udalost.write_text(json.dumps({"issue": {"number": 125, "user": {"login": "matriky-index-prepis[bot]"},
                                                 "body": r.stdout}}, ensure_ascii=False), encoding="utf-8")
        z = subprocess.run([sys.executable, "-I", str(INDEX / "tools" / "z_issue.py"), str(udalost), str(tmp / "zapis2")],
                           capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})
        pr_md = (tmp / "zapis2" / "pr.md").read_text(encoding="utf-8") if z.returncode == 0 else ""
        (tmp / "udalost-pr.json").write_text(json.dumps({"pull_request": {"body": pr_md}}), encoding="utf-8")
        cislo = subprocess.run([sys.executable, "-I", str(SKRIPT), "prosba-z-pr", str(tmp / "udalost-pr.json")],
                               capture_output=True, text=True, encoding="utf-8").stdout.strip()
        over("<!-- prosba: 120 -->" in pr_md and "Closes #125" in pr_md and cislo == "120",
             "čtení k prosbě: popis pull requestu nese číslo prosby a prosba-z-pr ho najde")
        (tmp / "udalost-pr.json").write_text(json.dumps({"pull_request": {"body": "Closes #5\n<!-- prosba: x1 -->"}}),
                                             encoding="utf-8")
        cislo = subprocess.run([sys.executable, "-I", str(SKRIPT), "prosba-z-pr", str(tmp / "udalost-pr.json")],
                               capture_output=True, text=True, encoding="utf-8").stdout.strip()
        over(cislo == "", "pull request bez prosby: prosba-z-pr nic nevypíše")

        # žádost o přečtení celé knihy: tělo issue od prostředníka → seznam na webu
        skript = ("import { overZadostKnihy, teloZadostiKnihy } from './tools/cteni_relay/worker.js';"
                  "const z = overZadostKnihy(JSON.parse(process.argv[1]), 2026);"
                  "process.stdout.write(teloZadostiKnihy({ kniha: z.kniha, url: z.url, nazev: z.nazev, pocet: 3,"
                  " useky: [z.usek] }, 'https://web/'));")
        def telo_knihy(d):
            return subprocess.run(["node", "--input-type=module", "-e", skript, json.dumps(d, ensure_ascii=False)], cwd=INDEX,
                                  capture_output=True, text=True, encoding="utf-8").stdout
        zadost = {"kniha": KNIHA, "roky": "1750-1800", "typ": "NZ", "obec": "Lhota", "poznamka": "hledám kmotry"}
        (tmp / "issues-knihy.json").write_text(json.dumps([
            {"issue": 130, "title": "Žádost", "state": "open", "labels": ["žádost o knihu"], "body": telo_knihy(zadost)},
            {"issue": 131, "title": "Žádost", "state": "open", "labels": ["žádost o knihu", "přečteno"],
             "body": telo_knihy({"kniha": "", "url": "https://aron.vychodoceskearchivy.cz/apu/0c5e6f1a-1234-4abc-8def-0123456789ab", "nazev": "Lhota N"})},
            {"issue": 132, "title": "Žádost", "state": "closed", "labels": ["žádost o knihu"], "body": telo_knihy(zadost)},
            {"issue": 133, "title": "Žádost", "state": "open", "labels": ["žádost o knihu"],
             "body": telo_knihy(zadost).replace(KNIHA, "../etc")}], ensure_ascii=False), encoding="utf-8")
        site3 = tmp / "_site3"
        spust("web", site3, "--repo", REPO, "--issues", tmp / "issues-knihy.json")
        zadosti = json.loads((site3 / "data" / "zadosti-knih.json").read_text(encoding="utf-8"))
        over([z["issue"] for z in zadosti] == [130, 131, 132] and zadosti[0]["pocet"] == 3
             and zadosti[0]["useky"] == [{"roky": "1750–1800", "typ": "NZ", "obec": "Lhota", "poznamka": "hledám kmotry"}]
             and zadosti[0]["nazev"] == "Zkouška cteni_issue" and zadosti[1]["stav"] == "precteno"
             and zadosti[1]["odkaz"].startswith("https://aron.") and zadosti[2]["stav"] == "uzavreno",
             "web: žádosti o knihy z issues, otevřené první, poškozená data vynechaná")
        sys.path.insert(0, str(INDEX / "tools"))
        import cteni_issue
        nove = cteni_issue.knihy_s_novym_ctenim([
            {"filename": f"knihy/{KNIHA}/ocr-pp6-x-r1.tsv", "status": "added", "additions": 4000},
            {"filename": "knihy/vca/abc/ocr-trocr-x.tsv", "status": "added", "additions": 120},
            {"filename": "knihy/vca/abc/precteno.tsv", "status": "modified", "additions": 5},
            {"filename": "knihy/vca/def/precteno.tsv", "status": "modified", "additions": 40},
            {"filename": "knihy/vca/ghi/ocr-pero.tsv", "status": "modified", "additions": 9000}])
        over(nove == {KNIHA: "nové strojové čtení `ocr-pp6-x-r1.tsv` (4000 řádků)", "vca/def": "40 nových přečtených zápisů"},
             "nové čtení knihy: nový strojový text nebo aspoň 20 zápisů; zkouška nástroje a úprava čtení ne")

        # žádost z webu o knihu, která v indexu byla až po podání (prázdné `kniha`, vyplněné `url`): kniha se určí z odkazu
        uuid_v_indexu = "0c5e6f1a-1234-4abc-8def-0123456789ab"
        (tmp / "knihy" / "vca" / "0c5e6f1a").mkdir(parents=True)
        (tmp / "knihy" / "vca" / "0c5e6f1a" / "kniha.yaml").write_text(
            f'archiv: "vca"\nkniha: "0c5e6f1a"\nnazev: "Lhota N"\nurl: "https://aron.vychodoceskearchivy.cz/apu/{uuid_v_indexu}"\n',
            encoding="utf-8")
        puvodni_knihy, cteni_issue.KNIHY = cteni_issue.KNIHY, tmp / "knihy"
        try:
            def z_url(url, nazev="Lhota N"):
                return cteni_issue.zadost_knihy_z_issue({"issue": 140, "state": "open", "labels": ["žádost o knihu"],
                    "body": telo_knihy({"kniha": "", "url": url, "nazev": nazev})})
            z = z_url(f"https://aron.vychodoceskearchivy.cz/apu/{uuid_v_indexu}")
            over(z and z.get("kniha") == "vca/0c5e6f1a" and "url" not in z and z["nazev"] == "Lhota N",
                 "žádost z webu s odkazem na knihu z indexu: kniha se určí z odkazu")
            z = z_url("https://aron.vychodoceskearchivy.cz/apu/" + uuid_v_indexu.upper())
            over(z and z.get("kniha") == "vca/0c5e6f1a", "odkaz s velkými písmeny se určí stejně")
            z = z_url("https://aron.vychodoceskearchivy.cz/apu/11111111-1234-4abc-8def-0123456789ab")
            over(z and "kniha" not in z and z["url"].endswith("11111111-1234-4abc-8def-0123456789ab"),
                 "odkaz na knihu, která v indexu není, zůstane odkazem")
            over(cteni_issue.kniha_z_odkazu("https://example.org/neco") is None, "odkaz mimo známé portály nedá knihu")
        finally:
            cteni_issue.KNIHY = puvodni_knihy
    else:
        print("node chybí: zkouška zápisu z webu a prosby přeskočena")
finally:
    if not a.nechat:
        shutil.rmtree(kniha_dir, ignore_errors=True)
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        print(f"nechávám {kniha_dir} a {tmp}")

# oprava jména přepisujícího u téhož přepisu nahradí jeho řádky v prepisy-radku.tsv, čtení jiného zůstane vedle
sys.path.insert(0, str(INDEX / "tools" / "ocr"))
import prepisy  # noqa: E402
with tempfile.TemporaryDirectory() as _t:
    _puvodni, prepisy.INDEX = prepisy.INDEX, Path(_t)
    (prepisy.INDEX / "knihy" / "x" / "y").mkdir(parents=True)
    _r = lambda kdo, t: [1, "f", "L", 10, 20, 300, 40, 1000, 800, t, "jistá", "trenink", "r1", kdo, ""]
    prepisy.zapis("x/y", [_r("Jan claude-opus- - high 2026-12-18", "a")])
    prepisy.zapis("x/y", [_r("Jan + claude-opus-5-5/high 2026-12-18", "a")], misto="Jan claude-opus- - high")
    prepisy.zapis("x/y", [_r("Eva 2026-12-19", "b")])
    _prepsal = [r.split("\t")[13] for r in (prepisy.INDEX / "knihy" / "x" / "y" / prepisy.SOUBOR).read_text(encoding="utf-8").splitlines()[1:]]
    prepisy.INDEX = _puvodni
over(_prepsal == ["Jan + claude-opus-5-5/high 2026-12-18", "Eva 2026-12-19"], "oprava jména přepisujícího nahradí jeho řádky")

# kniha podle id v adrese (docs/FORMAT.md): vca, zaopava a soalitomerice ve všech tvarech adresy, jako kontrola.py
sys.path.insert(0, str(INDEX / "tools"))
import cteni_issue  # noqa: E402
import z_issue  # noqa: E402
ARON = "https://aron.vychodoceskearchivy.cz/apu/1215ac03-cbfc-4b1c-9f7f-0a0ebf8f4f45"
XID = "be930f8c-f13c-102f-8255-0050568c0263"
STARSI = "29e3f91ac933f2f4:-2641c770:149084a24a7:-7d62"
LIT = "09ddd7cea03b9b8d:4e496e4e:12216bae987:-7ce0"
LIT_URL = f"https://digi.soalitomerice.cz/digitalnibadatelna/permalink/{LIT}"


def _odkaz(text):
    return (z_issue.id_z_odkazu(text) or (None,) * 4)


over({_odkaz(u)[:3] for u in (ARON, ARON.upper(), f"{ARON}/dao/1215ac03-cbfc-4b1c-9f7f-0a0ebf8f4f45/file/abc",
                              f"<{ARON}>")}
     == {("vca", "1215ac03cbfc4b1c9f7f0a0ebf8f4f45", "1215ac03")} and _odkaz(ARON)[3] == ARON,
     "odkaz ARON: id, složka a trvalý odkaz z kontrola.py, i velkými písmeny a s cestou k souboru")
over({_odkaz(f"https://digi.archives.cz/da/{t}") for t in (f"permalink?xid={XID}", f"permalink/{XID}/12345",
                                                            f"vysledekDetail/{XID}", f"entityDetail/{XID}?actualDetailTab=x")}
     == {("zaopava", XID.replace("-", ""), "be930f8c", f"https://digi.archives.cz/da/permalink/{XID}")},
     "odkaz ZA Opava s uuid: permalink?xid=, permalink/, vysledekDetail/ i entityDetail/ dají tutéž knihu a "
     "trvalý odkaz /permalink/<uuid>")
BEZ_POMLCEK = "1df393a386fb467e8617b664c57b13b3"
over(_odkaz(f"https://digi.archives.cz/da/vysledekDetail/{BEZ_POMLCEK}?tab=1.")
     == ("zaopava", BEZ_POMLCEK, "1df393a3", f"https://digi.archives.cz/da/permalink/{BEZ_POMLCEK}"),
     "odkaz ZA Opava s uuid bez pomlček: trvalý odkaz má id tak, jak ho píše adresa")
over({_odkaz(f"https://digi.archives.cz/da/{t}") for t in (f"permalink?xid={STARSI}", f"entityDetail/{STARSI}",
                                                            "permalink/" + STARSI.replace(":", "%3A"))}
     == {("zaopava", STARSI, "149084a24a7--7d62", f"https://digi.archives.cz/da/permalink?xid={STARSI}")},
     "odkaz ZA Opava se starším id (minus i ve druhé části): složka z času a počitadla")
over({_odkaz(t) for t in (LIT_URL, LIT_URL.replace("permalink", "vysledekDetail") + "?tab=1", f"[L134/6]({LIT_URL}), Roudnice",
                          f"{LIT_URL}.")}
     == {("soalitomerice", LIT, "12216bae987--7ce0", LIT_URL)}
     and _odkaz("https://digi.soalitomerice.cz/digitalnibadatelna/permalink/14324801-c7de-4efa-93ab-e1a46b95a0dd")[2:]
     == ("14324801", "https://digi.soalitomerice.cz/digitalnibadatelna/permalink/14324801-c7de-4efa-93ab-e1a46b95a0dd"),
     "odkaz SOA Litoměřice: permalink i vysledekDetail, trvalý odkaz /permalink/<id>, interpunkce za adresou")
over(_odkaz("https://digi.soalitomerice.cz/digitalnibadatelna/") == (None,) * 4
     and _odkaz("https://aron.vychodoceskearchivy.cz/apu/hledani") == (None,) * 4, "adresa portálu bez id knihy nedá knihu")

with tempfile.TemporaryDirectory() as _t:
    _knihy = Path(_t)
    for _k, _url in (("vca/sign-120-1", ARON), ("zaopava/su-xiv-19", f"https://digi.archives.cz/da/permalink?xid={XID}"),
                     ("zaopava/vk-vii-19", f"https://digi.archives.cz/da/entityDetail/{STARSI}"),
                     ("soalitomerice/12216bae987--7ce0", LIT_URL),
                     ("vca/0c5e6f1a", "https://aron.vychodoceskearchivy.cz/apu/0c5e6f1a-1234-4abc-8def-0123456789ab")):
        (_knihy / _k).mkdir(parents=True)
        (_knihy / _k / "kniha.yaml").write_text(f'archiv: "{_k.split("/")[0]}"\nurl: "{_url}"\n', encoding="utf-8")
    _puvodni_z, _puvodni_c, z_issue.KNIHY, cteni_issue.KNIHY = z_issue.KNIHY, cteni_issue.KNIHY, _knihy, _knihy
    try:
        _znamo = z_issue.knihy_v_indexu(_knihy)
        _knihy_z, _chyby_z = z_issue.nacti("\n".join((
            f"https://digi.archives.cz/da/vysledekDetail/{XID}", "57L\t1808-09-11\tZ\tBušín 58\tzemřelý: Franz\t\tvysoká",
            f"{ARON}/dao/x", "463L\t1773-02-14\tO\tPohoří\tženich: Georgius\t\tstřední",
            f"https://digi.archives.cz/da/permalink/{STARSI}", "1R\t1800-01-01\tN\t\tdítě: Jan\t\tvysoká",
            LIT_URL.replace("permalink", "vysledekDetail"), "2L\t1801-01-01\tN\t\tdítě: Anna\t\tvysoká",
            "https://digi.soalitomerice.cz/digitalnibadatelna/permalink/09ddd7cea03b9b8d:4e496e4e:12216bae987:-7cdc "
            "Roudnice N 1784–1847", "3R\t1802-01-01\tN\t\tdítě: Josef\t\tvysoká",
            "https://aron.vychodoceskearchivy.cz/apu/0c5e6f1a-9999-4abc-8def-0123456789ab Lhota Z 1800–1820",
            "4L\t1803-01-01\tZ\t\tzemřelý: Jan\t\tvysoká")), _znamo)
        over([(k["archiv"], k["kniha"], k["nova"]) for k in _knihy_z]
             == [("zaopava", "su-xiv-19", False), ("vca", "sign-120-1", False), ("zaopava", "vk-vii-19", False),
                 ("soalitomerice", "12216bae987--7ce0", False), ("soalitomerice", "12216bae987--7cdc", True)]
             and _knihy_z[-1]["url"] == LIT_URL.replace("-7ce0", "-7cdc") and _knihy_z[-1]["roky"] == "1784–1847",
             "formulář Nové čtení: kniha z indexu podle id v jakémkoli tvaru adresy (i složka podle signatury), "
             "nová kniha pod složkou z id s trvalým odkazem")
        over(len(_chyby_z) == 2 and "vca/0c5e6f1a" in _chyby_z[0] and "jiné knize" in _chyby_z[0]
             and "zápis bez knihy" in _chyby_z[1],
             "nová kniha, jejíž složka z id už patří jiné knize, se odmítne")
        over(cteni_issue.kniha_z_odkazu(f"https://digi.archives.cz/da/entityDetail/{XID}") == "zaopava/su-xiv-19"
             and cteni_issue.kniha_z_odkazu(LIT_URL.replace("permalink", "vysledekDetail")) == "soalitomerice/12216bae987--7ce0"
             and cteni_issue.kniha_z_odkazu("https://aron.vychodoceskearchivy.cz/apu/0c5e6f1a-9999-4abc-8def-0123456789ab")
             is None, "žádost o knihu: kniha z indexu podle id, i ve složce podle signatury")
    finally:
        z_issue.KNIHY, cteni_issue.KNIHY = _puvodni_z, _puvodni_c

# kontrola.py: adresu vysledekDetail ZA Opava hlásí u nově zakládané knihy a v přidaných řádcích
import kontrola  # noqa: E402

VD = f"https://digi.archives.cz/da/vysledekDetail/{XID}"
with tempfile.TemporaryDirectory() as _t:
    _d = Path(_t) / "knihy" / "zaopava" / "be930f8c"
    _d.mkdir(parents=True)
    (_d / "kniha.yaml").write_text(f'archiv: "zaopava"\nkniha: "be930f8c"\nnazev: "Lhota N 1800"\nurl: "{VD}"\n',
                                   encoding="utf-8")
    (_d / "precteno.tsv").write_text(
        "\t".join(kontrola.HLAVICKY["precteno.tsv"][:9]) + "\n"
        + f"1\t1800-01-01\tN\t\tdítě: Jan\t\tvysoká\tEva 2026-12-22\t{VD}\n", encoding="utf-8")
    _puvodni = kontrola.ROOT, kontrola.KNIHY, kontrola._URLS
    kontrola.ROOT, kontrola.KNIHY, kontrola._URLS = Path(_t), Path(_t) / "knihy", None

    def _chyby_kontroly(nova, radky):
        h = kontrola.Hlaseni()
        kontrola.kontrola_knihy(_d, h, prisne=True, pridane={"knihy/zaopava/be930f8c/precteno.tsv": radky}, nova=nova)
        return h.chyby

    try:
        _nove = _chyby_kontroly(True, {2})
        over(len(_nove) == 2 and all(f"https://digi.archives.cz/da/permalink/{XID}" in c for c in _nove),
             "kontrola: vysledekDetail v url nové knihy i v přidaném řádku je chyba s funkčním odkazem")
        over(_chyby_kontroly(False, set()) == [], "kontrola: dřívější knihu a řádky s vysledekDetail nehlásí")
    finally:
        kontrola.ROOT, kontrola.KNIHY, kontrola._URLS = _puvodni
over(kontrola.url_zaopava(f"https://digi.archives.cz/da/vysledekDetail/{STARSI.replace(':', '%3A')}")
     == f"https://digi.archives.cz/da/permalink?xid={STARSI}"
     and kontrola.url_zaopava("https://digi.archives.cz/da/vysledekDetail/") is None,
     "kontrola: starší id ZA Opava má trvalý odkaz jako xid, adresa bez id žádný")

# odpověď správce přispěvateli (cteni-odpoved.yml) a stavy k opravě na webu
sys.path.insert(0, str(INDEX / "tools"))
import datetime  # noqa: E402

import cteni_issue as ci  # noqa: E402

TED = datetime.datetime(2026, 12, 20, 12, 0, tzinfo=datetime.timezone.utc)


def udalost(akce, stitky, stitek=None, state="open", duvod=None):
    return {"action": akce, "label": {"name": stitek} if stitek else None, "sender": {"login": "spravce"},
            "issue": {"number": 9, "state": state, "state_reason": duvod, "labels": [{"name": x} for x in stitky]}}


def komentar(login, text, den, typ="User"):
    return {"user": {"login": login, "type": typ}, "body": text, "created_at": f"2026-12-{den}T10:00:00Z"}


kom = [komentar("spravce", "starý", "01"), komentar("spravce", "<!-- x -->\r\nOpravte prosím snímek.\r\n", "20"),
       komentar("ctenar", "cizí", "20"), komentar("spravce", "<!-- jen značka -->", "20")]
d = ci.udalost_odpovedi(udalost("labeled", ["nové čtení", "k opravě"], "k opravě"), kom, TED)
over(d == {"issue": 9, "udalost": "oprava", "text": "Opravte prosím snímek."},
     "odpověď: štítek „k opravě“ pošle poslední nedávný komentář správce bez skrytých značek")
d = ci.udalost_odpovedi(udalost("labeled", ["čtu", "nepřijato"], "nepřijato"), kom[:1], TED)
over(d == {"issue": 9, "udalost": "neprijato", "text": ""}, "odpověď: odmítnutí bez nedávného komentáře jde bez textu")
over(ci.udalost_odpovedi(udalost("closed", ["prosba"], state="closed", duvod="not_planned"), [], TED)["udalost"]
     == "neprijato", "odpověď: zavření jako „not planned“ je odmítnutí")
over([ci.udalost_odpovedi(u, kom, TED) for u in (
    udalost("closed", ["prosba"], state="closed", duvod="completed"), udalost("labeled", ["chyba"], "k opravě"),
    udalost("labeled", ["prosba"], "přečteno"), udalost("labeled", ["prosba"], "k opravě", state="closed"))] == [None] * 4,
     "odpověď: vyřízené, jiné issue, jiný štítek ani zavřené issue nic neposílají")
dlouhy = ci.udalost_odpovedi(udalost("labeled", ["prosba"], "k opravě"), [komentar("spravce", "a" * 5000, "20")], TED)
over(len(dlouhy["text"]) == ci.MAX_ODPOVEDI + 2, "odpověď: dlouhý komentář se zkrátí")
over([ci.stav_zapisu({"state": "open", "labels": x}) for x in ([], ["k opravě"], ["nepřijato"])]
     == ["kontrola", "k-oprave", "zavreno"], "stav zápisů: k opravě a nepřijaté i u otevřeného issue")

print(f"\n{'všechno prošlo' if not chyby else f'{len(chyby)} chyb'}")
sys.exit(1 if chyby else 0)
