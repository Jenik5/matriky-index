---
name: do-indexu
description: >-
  Pošle zápisy přečtené při práci na rodokmenu (projekt skillu rodokmen, sarsonj/rodokmen-skill: data/zaznamy.json,
  prepisy.json) do veřejného indexu matrik pe-pan/matriky-index – doslovný přepis s konci řádků, odkaz na snímek,
  kdo a čím četl – pull requestem, nebo bez gitu formulářem „Nové čtení“. Nikdy neposílá závěry rodokmenu
  (osoby.py), překlady ani shrnutí. Použij, když uživatel chce sdílet nebo nahrát přečtené zápisy do indexu matrik,
  poslat čtení z rodokmenu, vrátit indexu, z čeho čerpal, nebo na konci kola rodokmenu, kde se četly matriky.
---

# Přečtené zápisy z rodokmenu do indexu matrik

Index matrik (https://pe-pan.github.io/matriky-index/) sbírá zápisy přečtené z matrik, aby je nikdo nemusel číst
znovu, a z doslovných přepisů ladí čtecí modely na ruce písařů, které pak přečtou celé knihy. Projekt skillu
rodokmen už přečtené zápisy má: `data/zaznamy.json` (kniha, snímek, druh, datum) a doslovný přepis `orig` v
`data/prepisy.json`. Tento skill je převede do formátu indexu.

Skript: `python -I "${CLAUDE_SKILL_DIR}/z_rodokmenu.py" <příkaz> <projekt>`, kde `<projekt>` je složka projektu
rodokmenu (ta s `data/zaznamy.json`). Skript samotný potřebuje jen Python bez dalších balíků (kontrola indexu
v kroku 6 PyYAML).

## Co jde do indexu a co ne

- **Jde:** číslo snímku, datum, druh (N, O, Z), obec, osoby s rolemi, kmotři a svědci, jistota, kdo a čím četl a
  doslovný text zápisu – jen to, co stojí v zápisu.
- **Nejde nikdy:** `osoby.py`, překlad `cs`, `shrnuti`, výřezy a fotky, údaje od rodiny, závěry (kdo je kdo,
  příbuzenství mezi zápisy), odkaz na web rodokmenu. Skript tyto soubory a pole vůbec nečte; výřezy slouží jen
  k ověření čtení na počítači uživatele (krok 5).

## Postup

1. **Souhlas, jednou za projekt.** Řekni uživateli krátce, co se sdílí a proč (stejné knihy čtou desítky rodin;
   přečtené zápisy ušetří ostatním čtení a archivům zátěž; doslovný text pomůže strojově přečíst celou knihu) a
   že vše je veřejné pod CC BY 4.0. Zeptej se, jak ho uvést: jméno, přezdívka, nebo nic (pak jen model). Jméno
   nenavrhuj z dat rodokmenu.
2. **Čím se četlo.** `z_rodokmenu.py modely <projekt>` vypíše modely a efforty ze záznamů sezení Claude Code
   v projektu. Ukaž je uživateli a ať potvrdí, čím se zápisy četly (`claude-opus-5-5/high`). Má-li zápis v
   `zaznamy.json` pole `cetl` (`model/effort datum`, zapsané při čtení), použije skript to. Četl-li každý zápis
   jiný model a dá se to poznat, oprav `cetl` u jednotlivých zápisů v kroku 4. Četlo-li se v jiném nástroji
   (Antigravity, Copilot, Cursor…), zeptej se na model, který v něm byl vybraný: do indexu patří id modelu, ne název
   nástroje; neznámý effort se píše `/neuvedeno`.
3. **Návrh.** `z_rodokmenu.py navrh <projekt> --jmeno "<jméno>" --model <model>/<effort> [--index <klon>]` napíše
   `pracovni/do-indexu/zapisy.jsonl` a vypíše, co vynechal a proč. Datum čtení vezme z historie gitu projektu;
   bez gitu dá dnešní datum s poznámkou. Konec řádku pozná v `orig` podle nového řádku, `|` nebo ` / `. Přepisům
   v jednom kuse konce řádků nedoplňuj, ze samotného textu se poznat nedají; kontrola na ně jen upozorní.
4. **Doplnění polí jen z textu.** U každého zápisu doplň `obec` (dnešní název a číslo domu; nejistou nech prázdnou
   a dobový tvar napiš do `ostatni`), `osoby` (`dítě: Josef; otec: Matěj Mudra, podruh; matka: Magdalena`, u sňatku
   ženich, nevěsta a jejich rodiče, u úmrtí zemřelý), `ostatni` (kmotři, svědci, kněz, věk, příčina smrti; už
   předvyplněnou poznámku nech na začátku) a `jistota` (vysoká / střední / nízká). Zdrojem je **jen** `text` a
   `_orig` téhož řádku: nic z ostatních souborů projektu ani z paměti sezení, jména v pravopisu zápisu, nejisté
   místo `[?]`, ne slovy „nejspíš“ nebo „pravděpodobně“. Příbuzenství (bratr, teta, zeť) jen když stojí v textu.
   Pole `text`, `snimek`, `datum`, `typ` neměň; nesouhlasí-li datum s textem, nech zápis nedoplněný a řekni to
   uživateli. Je-li zápisů víc než 20, doplň je v pomocném agentovi (model sonnet, effort medium): dostane
   jen cestu k `zapisy.jsonl` a tento krok jako zadání. Odhad: 1–3 tisíce tokenů na zápis.
5. **Ověření vzorku.** Formální kontrola špatně přečtené jméno nepozná. `z_rodokmenu.py vzorek <projekt>` vybere
   z každé skupiny zápisů (podle modelu, který četl) 5 až 10 a vypíše jejich výřezy. Pošli je jednomu pomocnému
   agentovi (model opus, effort high): dostane jen cesty k výřezům, ne přepisy ani `zapisy.jsonl`, a u každého vrátí
   datum, místo, jména všech osob s rolí a povoláním a jméno kněze, jak je sám čte. Porovnej to s `text`; kde se liší
   víc než pravopis, podívej se na výřez a rozhodni.
   - Chyby oprav v `orig` v `data/prepisy.json` projektu a spusť znovu `navrh`; opravené zápisy pak doplň podle kroku 4.
   - Je-li ve skupině špatně jméno, povolání nebo místo u víc než jednoho z pěti zápisů, neposílej ji: v
     `zapisy.jsonl` jí vyprázdni `jistota` (`zapis` i `formular` takové zápisy vynechají), řekni uživateli, co vyšlo,
     a nabídni, že ji z výřezů přečte znovu silnější model. Ostatní skupiny poslat jdou.
   - Skupinu bez výřezů ověřit nejde. Řekni to uživateli a napiš to do pull requestu; snímky kvůli tomu nestahuj.
6. **Odeslání**, až po výslovném souhlasu uživatele; předtím mu ukaž počet zápisů po knihách, výsledek ověření vzorku
   a dva tři řádky na ukázku.
   - **S gitem a přihlášeným `gh`:** fork a klon indexu jednou (`gh repo fork pe-pan/matriky-index --clone`,
     složku si zapamatuj), v klonu `git fetch upstream`, nová větev z `upstream/main`, pak
     `z_rodokmenu.py zapis <projekt> --index <klon>`, v klonu příkaz `pf_snimky.py`, pokud ho skript vypsal (nejde-li
     to, pokračuj bez něj), commit a po něm `python tools/kontrola.py --zmeny upstream/main` (necommitnuté změny
     nevidí; „chyb: 0“; „k posouzení“ u nového čtenáře je v pořádku), push do forku a pull request do
     pe-pan/matriky-index podle `AGENTS.md` v klonu, s výsledkem ověření vzorku. Text pull requestu ukaž uživateli
     předem. `kontrola.py` i `pf_snimky.py` potřebují PyYAML; chybí-li v systémovém Pythonu
     (`ModuleNotFoundError: No module named 'yaml'`), vytvoř venv a nainstaluj ho (`python -m venv .venv`, `.venv/bin/pip install pyyaml`, na Windows `.venv\Scripts\pip`),
     kontrolu pak spusť jeho Pythonem.
   - **Bez gitu, s účtem GitHub:** `z_rodokmenu.py formular <projekt>` napíše `nove_cteni.txt`; uživatel ho vloží
     do formuláře „Nové čtení“ (odkaz vypíše skript), pole „Kdo a čím četl“ vyplní, jak skript vypíše, a odešle.
   Po odeslání `z_rodokmenu.py hotovo <projekt>`: odeslané se příště nepošlou znovu.
7. Řekni výsledek jednou větou s odkazem (pull request nebo issue). Kontrola indexu běží sama, správce pak zápisy
   namátkou porovná se skeny a sloučí.

## Aby další čtení pomohlo víc

Index páruje doslovný text se řádky skenu podle konců řádků. Když se při dalším čtení pro rodokmen zápis v jednom
poli (sloupci) rukopisu láme na další řádek, zapiš v `orig` pokračování na nový řádek, bez nového `[Sloupec]`.
Pravopis a zkratky jako písař; nic jiného se na rodokmenu nemění.

Zápis, který už v indexu je od jiného čtenáře, se posílá také: shodné čtení ho potvrdí, rozdílné ukáže, co přečíst
znovu. Snímek jen kvůli ověření ale znovu nestahuj.
