# Jak přispět do indexu

Index je společný: co jednou někdo přečetl, nemusí už nikdo číst znovu. Když si necháte přečíst matriku, pozemkovou knihu,
sčítání lidu nebo jiný pramen (očima, strojovým čtením, s Claudem nebo jinak), pošlete výsledek sem, ne jen do svého
klonu. Přečtené zápisy se hodí, i když se netýkají vaší rodiny – právě ty ušetří práci ostatním.

## Čtyři cesty

1. **Pull request** (doporučeno; Claude Code nebo jiný agent ho připraví sám, viz [AGENTS.md](AGENTS.md)):
   fork repozitáře → nová větev → přidané řádky v `knihy/<archiv>/<kniha>/` → `python tools/kontrola.py` →
   pull request proti větvi `main`.
2. **Formulář „Nové čtení“** v [Issues](../../issues/new/choose) pro ty, kdo nepoužívají git ani AI agenta: odkaz na
   knihu a pod ním přečtené zápisy (tabulka zkopírovaná z Excelu), pak další kniha. Jedna dávka = jedno issue, i když
   je z více knih. Pull request z issue založí GitHub Action sama; když kontrola najde chybu, opravte issue (Edit)
   a pull request se přepíše. S gitem nebo s agentem pošlete pull request (cesta 1), ne formulář.
3. **Úprava v prohlížeči**: na GitHubu otevřete `precteno.tsv` knihy, tužkou ho upravte (přidejte řádky na konec) a
   zvolte „Propose changes“ – GitHub sám vytvoří fork a pull request.
4. **Formulář na webu** [Poslat čtení](https://pe-pan.github.io/matriky-index/cist.html#zapis) bez účtu na GitHubu:
   zápisy po polích a doslovný text po řádcích, odeslané v dávce. Issue „Nové čtení“ z nich založí bot a dál to běží
   jako u cesty 2; co se děje krok za krokem, popisuje [JAK-TO-FUNGUJE.md](JAK-TO-FUNGUJE.md).

Zápisy přečtené při práci na rodokmenu se skillem [rodokmen](https://github.com/sarsonj/rodokmen-skill) pošle plugin
`do-indexu` pro Claude Code (viz [README](README.md#tady-na-githubu)) pull requestem, nebo bez gitu formulářem
„Nové čtení“.

Než začnete číst celou knihu, podívejte se do [PREHLED.md](PREHLED.md) a `python tools/hledej.py`, jestli už přečtená
není, a založte Issue „Čtu: <archiv>/<kniha>“ (formulář „Čtu knihu“), ať ji nečte někdo další souběžně. Do popisu
pull requestu, který knihu dočte, napište `Closes #<číslo issue>`; GitHub issue po sloučení zavře sám.

## Co se přidává

- `precteno.tsv` – zápisy přečtené očima, jeden řádek na zápis, doslovně, nejistá místa s `[?]`; formát v
  [docs/FORMAT.md](docs/FORMAT.md#prectenotsv--zápisy-přečtené-očima). Do `cetl` napište, kdo četl a kdy, např.
  `Jan Novák 2026-11-05`; s jazykovým modelem i jeho id a effort, např.
  `Jan Novák + claude-opus-5-5/xhigh 2026-11-05` (viz [Kdo četl](docs/FORMAT.md#kdo-četl)). Když můžete, přidejte
  do sloupce `text` celý zápis doslovně s koncem každého řádku značeným `|`: pomůže doladit model na ruku písaře
  a přečíst zbytek knihy ([CTENI-KNIHY.md](CTENI-KNIHY.md)). U čtení jazykovým modelem je `text` povinný.
- `ocr-pero.tsv`, `stranky.tsv` – strojový text z PERO; postup v [PERO.md](PERO.md). Strojový text z jiného
  nástroje nebo modelu (Transkribus, ScribbleSense) jako další čtení `ocr-<cteni>.tsv` a `stranky-<cteni>.tsv` vedle
  něj – stávající čtení se nemaže ani nepřepisuje; nástroj, model, nastavení a snímky do `ocr` v `kniha.yaml`.
  Nástroje a jejich výsledky popisuje [docs/STROJOVE-CTENI.md](docs/STROJOVE-CTENI.md).
- `opravy.tsv` – opravy strojového čtení, nástrojem `tools/opravy.py`.
- `vyklad.tsv` – chyby písaře (špatné jméno, věk, vztah), které dokazují jiné zápisy v indexu, nástrojem
  `tools/vyklad.py`; formát a pravidla v [docs/FORMAT.md](docs/FORMAT.md#vykladtsv--chyby-písaře).
- Nová kniha potřebuje `kniha.yaml` aspoň s poli `archiv`, `kniha`, `nazev`, `url` (odkaz na knihu na portálu archivu),
  ideálně i `roky`, `farnost`, `obsah`, a pokud knihu má [Mapa matrik](https://github.com/ondrnovy/mapa-matrik), i `mapa`
  (odkaz na mapu knihy, např. `https://ondrnovy.github.io/mapa-matrik/v1/svazky/soa-plzen/kozlany-22.json`).

## Informace z jiných zápisů

Řádek v `precteno.tsv` říká jen to, co stojí v tomto jednom zápisu. Co se k němu dozvíte z jiných zápisů, patří do
jedné ze tří skupin:

1. **Poznámka ke čtení** – jak byl údaj tohoto zápisu přečten a podle čeho; jako pomůcku smí citovat jiný zápis nebo
   stranu téže knihy. Patří do `ostatni`. Příklady: „příjmení čteno podle sn. 46, kde je zřetelně Hrbek“, „měsíc podle
   předchozího zápisu“, „rok podle záhlaví strany“, „věk čten 107 – ověřit“.
2. **Chyba písaře** – údaj zápisu odporuje jinému zápisu (věk při úmrtí 50, ale křest dokládá 54). Patří do
   `vyklad.tsv` (nástroj `tools/vyklad.py`), ne do `ostatni`.
3. **Genealogický výklad** – kdo osoba ve skutečnosti je a s kým je spřízněná nebo co se dělo kolem („bratr
   předchozího“, „tentýž Jan jako ženich 1765“, „rodina Kleinů“, „příbuzný faráře?“, „epidemie cholery 1849“). Do
   indexu nepatří ani do `osoby` a `ostatni`; patří do vašeho rodokmenu, na který jde odkázat sloupcem `odkaz`.
   Příbuzenství, které stojí přímo v zápisu („svědek Jan, bratr ženicha“), výklad není a do `osoby` patří.

Překlad nebo vysvětlení slova ze zápisu („Brechruhr – cholera“, „vietor = bednář“) je čtení, ne výklad, a smí zůstat.

Dál sem nepatří skeny a celé exporty z PERO (dají se kdykoli stáhnout znovu) a nic o žijících lidech.

## Pravidla

- **Jen přidávat.** Řádky se nemažou ani nepřepisují – cizí ani vlastní, které už jsou v `main`. Nesouhlasíte se čtením
  nebo jste ho zpřesnili? Přidejte nový řádek k témuž zápisu nebo opravu do `opravy.tsv`; čtení zůstanou vedle sebe a
  rozhodne sken. Jediná výjimka: k vlastnímu řádku jde dodatečně připojit poznámku ke čtení na konec `ostatni`
  (za „; “, do prázdného `ostatni` samotnou), ostatní sloupce zůstanou znak po znaku stejné; kontrola to dá správci
  k posouzení.
- **Vlastní čtení zápisu, který už v indexu je, pošlete taky**, když jste ho přečetli ze snímku sami (třeba proto, že
  jde o vašeho přímého předka): i shodné čtení od jiného čtenáře je cenné, potvrzuje zápis. Index z něj pozná shodu
  nebo rozpor (viz [docs/HLEDANI.md](docs/HLEDANI.md#víc-čtení-téhož-zápisu-shoda-a-rozpor)). Jen kvůli ověření ale snímky znovu nestahujte.
- **`PREHLED.md` neměňte.** Po sloučení ho z dat v `main` přegeneruje GitHub Action; v pull requestech by se hádal.
- **Žijící lidé.** Matriky narozených jsou veřejné po 100 letech, oddaných a zemřelých po 75 letech (zákon o matrikách
  301/2000 Sb.); stejnou lhůtu držíme u sčítání lidu. Mladší zápisy kontrola odmítne.
- **Ohleduplnost k archivům.** Stahujte jen, co potřebujete, a přes `tools/scan/slusne.py` (viz
  [Ohleduplnost k archivům](#ohleduplnost-k-archivům)). Blokaci archivu neobcházejte.
- **Každý řádek musí jít ověřit**: archiv, kniha a snímek vedou na sken. Proto se nepřidávají zápisy bez snímku.

## Ohleduplnost k archivům

Digitální badatelny jsou veřejná služba pro všechny badatele, ne zdroj dat pro hromadné stahování. Když po nich začne
skeny tahat víc lidí s automatickými nástroji najednou, archiv přestane stíhat a odnesou to všichni, i ti, kdo listují
ručně. Na přelomu října a listopadu 2026 přestala Acta Publica (MZA Brno) odpovídat řadě badatelů a některé IP adresy
zablokovala.

- Stahujte jen knihy, které opravdu potřebujete, a jen jejich potřebnou část (rejstřík, roky, obec). Celou knihu do
  PERO teprve tehdy, když hledané jméno nejde najít jinak.
- Každé stahování jde přes `tools/scan/slusne.py`. Výchozí limit: stránky a hledání 1 dotaz za 2 s, obrázky 5 za 1 s.
  Přetížené archivy mají přísnější limit (`POMALE`, Acta Publica 1 snímek za 2 s). Po 429/503 je server půl hodiny
  zablokovaný pro všechny procesy (`python -I tools/scan/slusne.py stav`). Vlastní jednorázové skripty volají
  `slusne.urlopen()` / `slusne.get()`, ne přímo `urllib`, `requests` ani `curl`. Souběžné procesy limit nezrychlí, jen
  se o něj dělí.
- Když archiv odpovídá pomalu, píše o přetížení nebo vás zablokuje, dejte mu pauzu: `python -I tools/scan/slusne.py
  zablokuj <server> <hodin>`. Blokaci neobcházejte jinou sítí ani jinou IP adresou.
- Než knihu stáhnete, podívejte se do `knihy/`, jestli ji tu už někdo nepřečetl. Proto index existuje: jednou přečtená
  kniha se nemusí stahovat znovu.

## Kontrola a schválení

1. U každého pull requestu běží automaticky `python tools/kontrola.py --zmeny main`; totéž si spusťte předem. Výsledek
   uvidíte u pull requestu jako štítek, při chybách nebo bodech k posouzení i s komentářem a výpisem:
   - `kontrola-chyby` – formát, povinná pole, lhůty, smazané nebo změněné řádky, soubor, který do indexu nepatří (sken,
     `PREHLED.md`), e-mail nebo cesta na disk, kniha, která už v indexu je pod jinou složkou, u Porta fontium číslo souboru místo
     snímku (snímek je pořadí v prohlížeči portálu, viz `snimky.tsv` knihy). Opravte a pošlete změny
     do téže větve, kontrola proběhne znovu.
   - `k-posouzeni` – bez chyb, jen pár míst nechává kontrola na správci: snímek za koncem knihy, slovo příbuzenství
     nebo ztotožnění v `osoby` či `ostatni`, poznámka ke čtení připojená k existujícímu řádku, nové jméno v `cetl`,
     hodně nízké jistoty, oprava, výklad nebo přepsané řádky strojového čtení, nový archiv, soubor mimo `knihy/`.
     Opravovat nic nemusíte, správce pull request projde a sloučí. Tato pravidla jsou zatím přísná a podle zkušeností
     se budou povolovat. Další místa (rok mimo roky knihy, spojení s jiným zápisem, víc než 150 řádků, strojové čtení,
     změna `kniha.yaml` existující knihy, zápis, který od téhož čtenáře už v knize je) kontrola jen vypíše pro
     informaci.
   - `kontrola-ok` – bez chyb i bez bodů k posouzení.
2. Správce pull request projde a namátkou porovná několik řádků se skeny. U ověřených přispěvatelů se pull request se
   štítkem `kontrola-ok` může sloučit sám; i takové správce namátkou vybírá k porovnání, před sloučením i po něm.
   Pull requesty ze [sběrné schránky Mapy matrik](https://github.com/ondrnovy/mapa-matrik/tree/main/schranka) (skill
   rodokmen, bez účtu GitHub) mají všechny účet schránky; přispěvatele u nich rozlišuje pseudonym, který schránka
   zapíše do popisu.
   Chybné čtení není problém, pokud je označené nižší jistotou; vymyšlená data bez snímku se nepřijímají.
3. Po sloučení se kniha sama objeví v [PREHLED.md](PREHLED.md) a na webu. Celý průběh krok za krokem popisuje
   [JAK-TO-FUNGUJE.md](JAK-TO-FUNGUJE.md).

## Licence

Odesláním pull requestu nebo formuláře souhlasíte, že vaše data budou zveřejněna pod licencí
[CC BY 4.0](LICENSE-DATA.md) jako zbytek indexu a příspěvky do `tools/` pod licencí [MIT](LICENSE). Autorství zůstává
vidět ve sloupci `cetl` a v historii gitu.
