"""Zkouška skriptů pluginu (plugin/skills/*) bez sítě: z_rodokmenu.py na vymyšleném projektu rodokmenu a klonu
indexu, kontrola přepisu ve formular.py.

    python -I tools/zkouska_pluginu.py
"""
import csv
import datetime
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLY = ROOT / "plugin" / "skills"
chyb = 0


def over(podminka, popis):
    global chyb
    print(("ok   " if podminka else "CHYBA") + " " + popis)
    chyb += 0 if podminka else 1


def modul(cesta, jmeno):
    spec = importlib.util.spec_from_file_location(jmeno, cesta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


z = modul(SKILLY / "do-indexu" / "z_rodokmenu.py", "z_rodokmenu")
f = modul(SKILLY / "pomoc-indexu" / "formular.py", "formular")

# převody
over(z.text_z_orig("[Datum] 14. února 1890\n[Dům] 112\n[Otec] Jan Nowak(?) z Lhoty\n[Kmotr] […] Swoboda")
     == "14. února 1890|112|Jan Nowak[?] z Lhoty|… Swoboda", "orig → text: bez názvů sloupců, [?], …, |")
over(z.text_z_orig("Anno 1750 die [...] baptizatus\nest Joannes") == "Anno 1750 die … baptizatus|est Joannes",
     "orig bez sloupců: řádky → |")
over(z.text_z_orig("Dne 23. / 24. Julii / farář | [Otec] Jan Nowak, nar. 31/10 1913 v Ústí n/Lab. / [Svědci] Karel /\nAnna")
     == "Dne 23.|24. Julii|farář|Jan Nowak, nar. 31/10 1913 v Ústí n/Lab.|Karel|Anna",
     "orig v jednom kuse: „ / “ a | → |, lomítko bez mezer zůstane")
over([bool(z.chyba_modelu(m)) for m in ("claude-opus-5-5/high", "gpt-5.2/neuvedeno", "o3/8000", "antigravity/neuvedeno",
                                        "claude-code/high", "gemini/high", "claude-opus-5-5", "Claude")]
     == [False] * 3 + [True] * 5, "--model: id modelu/effort, ne název nástroje")
over(z.datum_iso("27. 1. 1755") == "1755-01-27" and z.datum_iso("14. února 1890") == "1890-02-14"
     and z.datum_iso("březen 1801") == "1801-03" and z.datum_iso("kolem 1723") == "~1723" and z.datum_iso("?") == "",
     "datum na ISO")
over(z.snimek_a_poznamka("34 (str. 62)") == ("34", "str. 62") and z.snimek_a_poznamka("0124R") == ("124R", "")
     and z.snimek_a_poznamka(7) == ("7", ""), "číslo snímku a poznámka")
over(z.ctenar("Jan + claude-opus-5-5/high 2026-11-01") == z.ctenar("Jan + claude-sonnet-5-5/medium (z rodokmenu, přeneseno 2026-12-18)")
     and z.ctenar("claude-opus-5-5/high 2026-01-01") != z.ctenar("claude-sonnet-5-5/high 2026-01-01"),
     "čtenář: jméno bez modelu a data, anonymně model")
over(z.id_z_odkazu("https://aron.vychodoceskearchivy.cz/apu/4470bbc4-1111-2222-3333-444455556666")[2] == "4470bbc4",
     "odkaz ARON → složka")

letos = datetime.date.today().year
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    projekt, klon = tmp / "rodokmen", tmp / "index"
    (projekt / "data").mkdir(parents=True)
    (projekt / "data" / "svazky.json").write_text(json.dumps({
        "pf": {"svazek": "Lhota 03, N 1780–1800", "url": "https://www.portafontium.eu/register/soap-pn/lhota-03"},
        "aron": {"svazek": "Holice N 1880–1900", "url": "https://aron.vychodoceskearchivy.cz/apu/4470bbc4-1111-2222-3333-444455556666"},
        "jinde": {"svazek": "Matricula", "url": "https://data.matricula-online.eu/de/x"}}), encoding="utf-8")
    (projekt / "data" / "zaznamy.json").write_text(json.dumps([
        {"klic": "a", "svazek": "pf", "snimek": "34 (str. 62)", "druh": "N", "datum": "27. 1. 1785", "shrnuti": "SOUKROMÉ"},
        {"klic": "b", "svazek": "aron", "snimek": 5, "druh": "O", "datum": "3. 2. 1890", "cetl": "claude-fable-5-2/high 2026-12-01"},
        {"klic": "mlady", "svazek": "pf", "snimek": 40, "druh": "Z", "datum": f"1. 1. {letos - 10}"},
        {"klic": "jinde", "svazek": "jinde", "snimek": 1, "druh": "N", "datum": "1. 1. 1800"},
        {"klic": "bez", "svazek": "pf", "snimek": 2, "druh": "N", "datum": "1. 1. 1790"}]), encoding="utf-8")
    (projekt / "data" / "prepisy.json").write_text(json.dumps({
        "a": {"orig": "[Datum] 27. Jan.\n[Dítě] Joannes(?)", "cs": "SOUKROMÉ"},
        "b": {"orig": "[Ženich] Wáclaw Nowák", "cs": "x"}, "mlady": {"orig": "x"}, "jinde": {"orig": "x"}}),
        encoding="utf-8")
    (projekt / "data" / "osoby.py").write_text("P = {1: dict(n='SOUKROMÉ')}", encoding="utf-8")
    (klon / "tools").mkdir(parents=True)
    (klon / "tools" / "kontrola.py").write_text("", encoding="utf-8")
    k = klon / "knihy" / "portafontium" / "lhota-03"
    k.mkdir(parents=True)
    (k / "kniha.yaml").write_text('archiv: "portafontium"\nkniha: "lhota-03"\nurl: "https://www.portafontium.eu/register/soap-pn/lhota-03"\n', encoding="utf-8")
    puvodni = "snimek\tdatum\ttyp\tobec\tosoby\tostatni\tjistota\tcetl\todkaz\r\n1\t1780\tN\t\tdítě: X\t\tvysoká\tPetr 2026-01-01\t\r\n"
    with open(k / "precteno.tsv", "w", encoding="utf-8", newline="") as fh:
        fh.write(puvodni)

    def spust(*a):
        return subprocess.run([sys.executable, "-I", str(SKILLY / "do-indexu" / "z_rodokmenu.py"), *map(str, a)],
                              capture_output=True, text=True, encoding="utf-8")

    r = spust("navrh", projekt, "--jmeno", "Jan Novák", "--model", "claude-opus-5-5/high", "--index", klon)
    navrh = [json.loads(x) for x in (projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").read_text(encoding="utf-8").splitlines()]
    over(r.returncode == 0 and [d["klic"] for d in navrh] == ["a", "b"], "navrh: jen N/O/Z s přepisem, ve lhůtě, známý archiv")
    vse = json.dumps(navrh, ensure_ascii=False)
    over("SOUKROMÉ" not in vse, "navrh: nic ze shrnuti, cs ani osoby.py")
    over(navrh[0]["text"] == "27. Jan.|Joannes[?]" and navrh[0]["snimek"] == "34" and navrh[0]["ostatni"] == "str. 62"
         and navrh[0]["kniha"] == "lhota-03" and navrh[1]["kniha"] == "4470bbc4", "navrh: text, snímek, kniha")
    over(navrh[0]["cetl"].startswith("Jan Novák + claude-opus-5-5/high ")
         and navrh[1]["cetl"] == "Jan Novák + claude-fable-5-2/high 2026-12-01", "navrh: cetl jménem a modelem, ze záznamu")
    over("vca/4470bbc4" in (projekt / "pracovni" / "do-indexu" / "nove_knihy.json").read_text(encoding="utf-8"),
         "navrh: nová kniha")
    r = spust("navrh", projekt, "--model", "antigravity/neuvedeno", "--index", klon)
    over(r.returncode != 0 and "nástroj" in r.stderr, "navrh: název nástroje místo modelu odmítne")
    navrh[0].update(obec="Lhota", osoby="dítě: Joannes [?]", jistota="střední")
    navrh[1].update(osoby="ženich: Wáclaw Nowák", jistota="vysoká")
    (projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").write_text(
        "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in navrh), encoding="utf-8")
    r = spust("vzorek", projekt)
    over(r.returncode == 0 and "Není co ověřit" in r.stdout and "bez výřezu" in r.stdout, "vzorek: bez výřezů není co ověřit")
    (projekt / "vyrezy").mkdir()
    for klic in "ab":
        (projekt / "vyrezy" / f"{klic}.jpg").write_bytes(b"")
    r = spust("vzorek", projekt)
    over(all(x in r.stdout for x in ("a.jpg", "b.jpg", "claude-opus-5-5/high: 1 z 1", "claude-fable-5-2/high: 1 z 1"))
         and "Nowák" not in r.stdout, "vzorek: výřezy po modelech, bez přepisu")
    over("Není co ověřit" in spust("vzorek", projekt).stdout, "vzorek podruhé: ověřené znovu nenabídne")
    prepisy = projekt / "data" / "prepisy.json"
    zaloha = prepisy.read_text(encoding="utf-8"), (projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").read_text(encoding="utf-8")
    prepisy.write_text(zaloha[0].replace("Now\\u00e1k", "Nowotny"), encoding="utf-8")
    spust("navrh", projekt, "--jmeno", "Jan Novák", "--model", "claude-opus-5-5/high", "--index", klon)
    znovu = [json.loads(x) for x in (projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").read_text(encoding="utf-8").splitlines()]
    over(znovu[0]["osoby"] == "dítě: Joannes [?]" and znovu[1]["text"] == "Wáclaw Nowotny" and not znovu[1]["osoby"],
         "navrh znovu: opravený přepis se doplňuje znovu, ostatní zůstanou doplněné")
    prepisy.write_text(zaloha[0], encoding="utf-8")
    (projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").write_text(zaloha[1], encoding="utf-8")
    r = spust("zapis", projekt, "--index", klon)
    over("pf_snimky.py lhota-03" in r.stdout, "zapis: u knihy Porta fontium bez snimky.tsv vypíše příkaz pf_snimky.py")
    with open(k / "precteno.tsv", encoding="utf-8", newline="") as fh:
        po = fh.read()
    over(r.returncode == 0 and po.startswith("snimek\tdatum\ttyp\tobec\tosoby\tostatni\tjistota\tcetl\todkaz\ttext\r\n1\t1780")
         and po.endswith("27. Jan.|Joannes[?]\r\n"), "zapis: hlavička +text, původní řádky beze změny, nový řádek")
    over((klon / "knihy" / "vca" / "4470bbc4" / "kniha.yaml").exists(), "zapis: kniha.yaml nové knihy")
    spust("zapis", projekt, "--index", klon)
    with open(k / "precteno.tsv", encoding="utf-8", newline="") as fh:
        over(fh.read() == po, "zapis podruhé: totéž čtení téhož čtenáře se nepřidá")
    r = spust("hotovo", projekt)
    over(r.returncode == 0 and json.loads((projekt / "pracovni" / "do-indexu" / "odeslano.json").read_text()) == ["a", "b"],
         "hotovo: odeslané klíče")
    spust("navrh", projekt, "--model", "claude-opus-5-5/high", "--index", klon)
    over((projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").read_text(encoding="utf-8") == "",
         "navrh po odeslání: nic znovu")

# kniha podle id v adrese: plugin má vlastní vzory, id a složka musí vyjít stejně jako v tools/kontrola.py
kontrola = modul(ROOT / "tools" / "kontrola.py", "kontrola")
XID_A = "29e3f91ac933f2f4:-2641c770:149084a24a7:-7f65"
XID_B = "29e3f91ac933f2f4:-6467383a:14a3e495562:-7f90"
r1 = z.id_z_odkazu(f"https://digi.archives.cz/da/permalink?xid={XID_A}")
r2 = z.id_z_odkazu(f"https://digi.archives.cz/da/permalink/{XID_B}/12345")
r3 = z.id_z_odkazu(f"https://digi.archives.cz/da/entityDetail/{XID_A}?actualDetailTab=attachmentsImg")
over(r1 and r1[:2] == ("zaopava", XID_A) and r2 and r2[:2] == ("zaopava", XID_B) and r3 and r3[1] == XID_A
     and r1[2] == "149084a24a7--7f65" and r1[3] == f"https://digi.archives.cz/da/permalink?xid={XID_A}",
     "odkaz ZA Opava se starším id: složka z času a počitadla, minus zůstává")
over(z.id_z_odkazu("https://digi.archives.cz/da/permalink?xid=be876c18-f13c-102f-8255-0050568c0263")[2] == "be876c18",
     "odkaz ZA Opava s UUID: složka z id")
BEZ_POMLCEK = "1df393a386fb467e8617b664c57b13b3"
UUID_Z = "be876c18-f13c-102f-8255-0050568c0263"
VD = "https://digi.archives.cz/da/vysledekDetail/"
over([z.id_z_odkazu(VD + i)[1:] for i in (UUID_Z, BEZ_POMLCEK)]
     == [(UUID_Z.replace("-", ""), "be876c18", f"https://digi.archives.cz/da/permalink/{UUID_Z}"),
         (BEZ_POMLCEK, "1df393a3", f"https://digi.archives.cz/da/permalink/{BEZ_POMLCEK}")],
     "odkaz ZA Opava vysledekDetail, uuid s pomlčkami i bez: trvalý odkaz /permalink/<uuid>")
over(z.radek({"odkaz": VD + XID_A}).split("\t")[8] == f"https://digi.archives.cz/da/permalink?xid={XID_A}"
     and z.radek({"odkaz": VD + BEZ_POMLCEK}).split("\t")[8] == f"https://digi.archives.cz/da/permalink/{BEZ_POMLCEK}"
     and z.radek({"odkaz": "https://jinde.example/zaznam/1"}).split("\t")[8] == "https://jinde.example/zaznam/1",
     "zapis: sloupec odkaz s vysledekDetail se přepíše, jiný odkaz zůstane")
LIT = "09ddd7cea03b9b8d:4e496e4e:12216bae987:-7ce0"
LIT_URL = f"https://digi.soalitomerice.cz/digitalnibadatelna/permalink/{LIT}"
over({z.id_z_odkazu(u) for u in (LIT_URL, LIT_URL.replace("permalink", "vysledekDetail"), LIT_URL.replace(":", "%3A").replace("https%3A", "https:"))}
     == {("soalitomerice", LIT, "12216bae987--7ce0", LIT_URL)}, "odkaz SOA Litoměřice: složka z id, trvalý odkaz")
UUID_A = "14324801-C7DE-4efa-93ab-e1a46b95a0dd"
ADRESY = [("vca", f"https://aron.vychodoceskearchivy.cz/apu/{UUID_A}")] + [
    ("zaopava", f"https://digi.archives.cz/da/{t}{i}") for t in ("permalink?xid=", "permalink/", "vysledekDetail/", "entityDetail/")
    for i in (UUID_A, XID_A, XID_B)] + [
    ("soalitomerice", f"https://digi.soalitomerice.cz/digitalnibadatelna/{t}/{i}") for t in ("permalink", "vysledekDetail")
    for i in (UUID_A, LIT)]
over(all((o := z.id_z_odkazu(u)) and o[0] == a and o[1].replace("-", "") == kontrola.id_knihy(a, u).replace("-", "")
         and o[2] == kontrola.klic_knihy(kontrola.id_knihy(a, u))
         and kontrola.id_knihy(a, o[3]) == kontrola.id_knihy(a, u) for a, u in ADRESY),
     "id, složka i trvalý odkaz knihy jako v tools/kontrola.py, ve všech tvarech adresy")
with tempfile.TemporaryDirectory() as tmp:
    for slozka, url in (("zaopava/vk-vii-19", f"https://digi.archives.cz/da/entityDetail/{XID_A}?actualDetailTab=attachmentsImg"),
                        ("vca/sign-120-1", f"https://aron.vychodoceskearchivy.cz/apu/{UUID_A}"), ("soalitomerice/12216bae987--7ce0", LIT_URL)):
        (Path(tmp) / "knihy" / slozka).mkdir(parents=True)
        (Path(tmp) / "knihy" / slozka / "kniha.yaml").write_text(f'url: "{url}"\n', encoding="utf-8")
    znamo = z.knihy_indexu(tmp)
    over([znamo.get(z.id_z_odkazu(u)[:2]) for u in (f"https://digi.archives.cz/da/permalink?xid={XID_A}",
                                                     f"https://aron.vychodoceskearchivy.cz/apu/{UUID_A.lower()}",
                                                     LIT_URL.replace("permalink", "vysledekDetail"))]
         == ["vk-vii-19", "sign-120-1", "12216bae987--7ce0"], "kniha z indexu podle id, i ve složce podle signatury")
over(z.roky_knihy("N Nové Veselí 1747–1784, kniha č. 15951") == "1747–1784"
     and z.roky_knihy("Prace, kn. 1598, N 1852–1914 (s indexem)") == "1852–1914"
     and z.roky_knihy("O Brno-Husovice 1919–1928, kniha č. 17485; rejstřík O 1911–1949") == "1919–1928"
     and z.roky_knihy("sign. VM I 59, inv. č. 1998, N 1886") == "1886"
     and z.roky_knihy("Holice, sign. X 1", {"N": "1700–1710", "O": "1705"}) == "1700–1710"
     and z.roky_knihy("Holice") == "", "roky knihy z názvu: bez signatury, inventárního čísla a čísla knihy")

# datum čtení z historie gitu: hlavičky hunků diffu nejsou datum
def git(slozka, *a, datum=None):
    env = {**os.environ, "GIT_AUTHOR_DATE": f"{datum}T12:00:00", "GIT_COMMITTER_DATE": f"{datum}T12:00:00"} if datum else None
    return subprocess.run(["git", "-C", str(slozka), "-c", "user.name=t", "-c", "user.email=t@example.com", *a],
                          capture_output=True, text=True, encoding="utf-8", env=env)


def zaznam(klic, svazek="op", snimek=3):
    return {"klic": klic, "svazek": svazek, "snimek": snimek, "druh": "N", "datum": "1. 2. 1790"}


if shutil.which("git"):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        projekt, klon = tmp / "rodokmen", tmp / "index"
        (projekt / "data").mkdir(parents=True)
        zaznamy = projekt / "data" / "zaznamy.json"
        git(projekt, "init", "-q")
        zapis = [zaznam(f"k{i}") for i in range(1, 13)]
        for n, den in ((4, "2026-01-05"), (8, "2026-02-06"), (12, "2026-03-07")):
            zaznamy.write_text(json.dumps(zapis[:n], indent=1), encoding="utf-8")
            git(projekt, "add", "-A")
            git(projekt, "commit", "-q", "-m", f"zapisy do {n}", datum=den)
        kdy = z.data_cteni(projekt)
        over(kdy.get("k1") == "2026-01-05" and kdy.get("k5") == "2026-02-06" and kdy.get("k12") == "2026-03-07"
             and len(kdy) == 12 and all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) for v in kdy.values()),
             "data_cteni: datum commitu, ne hlavička hunku (@@ -1 +1,12 @@)")
        (projekt / "data" / "svazky.json").write_text(json.dumps({"op": {
            "svazek": "Valašské Meziříčí (fara), N, I-N Krhová 1886–1912, sign. VM I 59, inv. č. 11982, kniha č. 15951",
            "url": f"https://digi.archives.cz/da/permalink/{XID_A}/987"}}), encoding="utf-8")
        (projekt / "data" / "prepisy.json").write_text(
            json.dumps({f"k{i}": {"orig": f"[Datum] 1. 2. 1790\n[Dítě] Jan{i}"} for i in range(1, 13)}), encoding="utf-8")
        (klon / "tools").mkdir(parents=True)
        (klon / "tools" / "kontrola.py").write_text("", encoding="utf-8")

        def spust2(*a):
            return subprocess.run([sys.executable, "-I", str(SKILLY / "do-indexu" / "z_rodokmenu.py"), *map(str, a)],
                                  capture_output=True, text=True, encoding="utf-8")

        r = spust2("navrh", projekt, "--jmeno", "Jan Novák", "--model", "claude-opus-5-5/high", "--index", klon)
        zapisy = [json.loads(x) for x in (projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").read_text(encoding="utf-8").splitlines()]
        over(r.returncode == 0 and len(zapisy) == 12 and "@@" not in json.dumps(zapisy)
             and zapisy[0]["cetl"] == "Jan Novák + claude-opus-5-5/high 2026-01-05"
             and zapisy[11]["cetl"] == "Jan Novák + claude-opus-5-5/high 2026-03-07", "navrh: cetl s datem čtení z gitu")
        over(all(d["archiv"] == "zaopava" and d["kniha"] == "149084a24a7--7f65" and d["snimek"] == "3" for d in zapisy),
             "navrh: nová kniha ZA Opava se starším id, složka z id i při signatuře v názvu")
        for d in zapisy:
            d.update(osoby="dítě: Jan", jistota="vysoká")
        (projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").write_text(
            "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in zapisy), encoding="utf-8")
        r = spust2("zapis", projekt, "--index", klon)
        ky = klon / "knihy" / "zaopava" / "149084a24a7--7f65" / "kniha.yaml"
        over(r.returncode == 0 and ky.exists() and 'roky: "1886–1912"' in ky.read_text(encoding="utf-8")
             and f"permalink?xid={XID_A}" in ky.read_text(encoding="utf-8"), "zapis: kniha.yaml s roky z názvu, ne z čísel v něm")

        # kniha už v indexu pod složkou podle signatury, url v jiném tvaru: najde se podle url
        (klon / "knihy" / "zaopava" / "149084a24a7--7f65").rename(klon / "knihy" / "zaopava" / "jina-slozka")
        (klon / "knihy" / "zaopava" / "jina-slozka" / "kniha.yaml").write_text(
            f'archiv: "zaopava"\nkniha: "jina-slozka"\nurl: "https://digi.archives.cz/da/permalink?xid={XID_A}"\n', encoding="utf-8")
        shutil.rmtree(projekt / "pracovni")
        spust2("navrh", projekt, "--model", "claude-opus-5-5/high", "--index", klon)
        zapisy = [json.loads(x) for x in (projekt / "pracovni" / "do-indexu" / "zapisy.jsonl").read_text(encoding="utf-8").splitlines()]
        over(len(zapisy) == 12 and all(d["kniha"] == "jina-slozka" for d in zapisy),
             "navrh: kniha s xid už v indexu se najde podle url")

# kontrola.py --zmeny upozorní na necommitnuté změny v knihy/, které v porovnání větví nevidí
with tempfile.TemporaryDirectory() as t:
    klon = Path(t)
    (klon / "tools").mkdir()
    for soubor in (ROOT / "tools").glob("*.py"):
        shutil.copy(soubor, klon / "tools")
    shutil.copytree(ROOT / "ciselniky", klon / "ciselniky")
    (klon / "knihy").mkdir()
    (klon / "knihy" / "pozn.txt").write_text("a\n", encoding="utf-8")

    def git(*a):
        subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@example.org", *a], cwd=klon, check=True,
                       capture_output=True)

    def zmeny():
        p = subprocess.run([sys.executable, "-I", "tools/kontrola.py", "--zmeny", "zaklad"], cwd=klon,
                           capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})
        return p.returncode, p.stdout + p.stderr

    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "zaklad")
    git("branch", "zaklad")
    (klon / "mimo.txt").write_text("a\n", encoding="utf-8")
    kod, text = zmeny()
    over(kod == 0 and "necommitnuté" not in text, "kontrola --zmeny: soubor mimo knihy/ nevadí")
    nova = klon / "knihy" / "vca" / "žižkov"
    nova.mkdir(parents=True)
    (nova / "x.txt").write_text("a\n", encoding="utf-8")
    kod, text = zmeny()
    over(kod == 1 and "necommitnuté" in text and "knihy/vca/žižkov/x.txt" in text,
         "kontrola --zmeny: nic commitnutého a nová kniha = chyba")
    git("add", "mimo.txt")
    git("commit", "-qm", "mimo knihy")
    kod, text = zmeny()
    over(kod == 1 and "CHYBA: knihy: necommitnuté" in text,
         "kontrola --zmeny: commit jen mimo knihy/ a nová kniha = chyba")
    git("add", "-A")
    git("commit", "-qm", "kniha")
    (klon / "knihy" / "pozn.txt").unlink()
    kod, text = zmeny()
    over("varování: knihy: necommitnuté" in text and "souborů: 1 (knihy/pozn.txt)" in text
         and "CHYBA: knihy: necommitnuté" not in text, "kontrola --zmeny: vedle commitnuté knihy jen varování")
    radek = "1\t1790\tO\t\tženich: Jan Nowak; svědek: Karel, bratr ženicha\t\tvysoká\tJan Novák + claude-opus-5-5/high 2026-12-26\t\t"
    kniha = klon / "knihy" / "vca" / "4470bbc4"
    kniha.mkdir()
    (kniha / "precteno.tsv").write_text("\t".join(z.HLAVICKA) + f"\n{radek}Jan Nowak|Karel bratr ženichůw\n{radek}Jan Nowak|Karel Nowak\n",
                                        encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "zapisy")
    kod, text = zmeny()
    over(re.findall(r"vyklad-v-osobach\]: \S+:(\d+): „(\w+)“", text) == [("3", "bratr")],
         "kontrola --zmeny: k posouzení jen příbuzenství, které v textu není")

# pravidlo vyklad-v-osobach: příbuzenství, které stojí i v textu, výklad není
for slovo, text, je in (("bratr", "Zeuge: Johann Nowak Bruder|der Braut", True), ("sestra", "Panna Anna Schwe|ster des Franz", True),
                        ("Sestra", "Panna Theresia ses[tra] mea[?]", True), ("švagr", "Swědek Jan Nowak Sswagr ženi|chů", True),
                        ("tchyně", "Anna socrus Joannis", True), ("teta", "Yan Dussek a Teta geho", True),
                        ("bratr", "Georg Blazek|Franz Augustin beide von Lagnau", False), ("bratr", "", False),
                        ("bratr", "Anna Schwester des Franz", False), ("nejspíš", "nejspíš", False), ("tentýž", "tentýž", False)):
    over(kontrola.pribuzenstvi_v_textu(slovo, text) == je, f"„{slovo}“ v textu „{text}“: {'je' if je else 'není'}")

# kontrola přepisu ve formular.py
def prepis(radky):
    out = io.StringIO()
    w = csv.writer(out, delimiter="\t", lineterminator="\n")
    w.writerow(f.SLOUPCE)
    w.writerows(radky)
    return list(csv.DictReader(io.StringIO(out.getvalue()), delimiter="\t"))


dobre = [[f"0018L_{i:02d}", "trenink", "Jan Nowak", "jistá", "", ""] for i in range(1, 51)] + \
        [[f"0019L_{i:02d}", "kontrola", "Anna", "", "", ""] for i in range(1, 21)]
over(f.chyby_prepisu(prepis(dobre)) == [], "formular: úplný přepis projde")
spatne = [r[:] for r in dobre]
spatne[0][2] = "Jan|Nowak"
spatne[1][5] = "návrh: zápis"
over(len(f.chyby_prepisu(prepis(spatne))) == 2, "formular: | v textu a nezkontrolovaný návrh")
over(any("kontrola" in c for c in f.chyby_prepisu(prepis(dobre[:55]))), "formular: málo kontrolních řádků")

print(f"\n{'vše v pořádku' if not chyb else f'{chyb} chyb'}")
sys.exit(1 if chyb else 0)
