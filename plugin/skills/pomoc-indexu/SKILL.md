---
name: pomoc-indexu
description: >-
  Pomoc indexu matrik (pe-pan/matriky-index) zbylými tokeny: přečíst zápis, o který někdo prosí, nebo přepsat 70
  řádků jednoho písaře připravené knihy, na kterých se pak na GitHubu sám doladí čtecí model a přečte strany toho písaře.
  Bez instalace OCR, podklady jsou na webu indexu. Použij, když uživatel chce pomoct indexu matrik, má volné tokeny
  nebo limit, ptá se, co by mohl přečíst nebo přepsat, zmíní prosby o přečtení, „hledá čtenáře“ nebo přepis řádků.
---

# Pomoc indexu matrik zbylými tokeny

Index matrik je veřejný soupis zápisů přečtených z matrik a dalších pramenů, se strojovým čtením celých knih
(https://pe-pan.github.io/matriky-index/). Dvě práce, na které stačí Claude a pár minut uživatele:

| práce | co uživatel dostane | tokeny (odhad) |
|---|---|---|
| **prosba o přečtení**: jeden zápis, o který někdo požádal | přečtený zápis v indexu, žadatel dostane zprávu | 0,1–0,3 milionu na zápis (neměřeno) |
| **přepis řádků písaře**: 50 řádků na učení a 20 kontrolních | GitHub na nich sám doladí model PP-OCRv6 (u německého kurentu nejspíš nepovede), přečte všechny stránky toho písaře a výsledek napíše do issue knihy | 1–12 milionů na písaře (měřeno, model Opus 5.5, effort high; v cenách API 1,2–6 USD) |

Celou knihu na vlastním počítači (stažení, rozdělení na písaře, trénink) dělá skill `cteni-knihy` v klonu indexu;
sem patří jen to, co jde bez instalace.

Skripty: `"${CLAUDE_SKILL_DIR}/formular.py"` (spouštěj `python -I`; stahuje jen z webu indexu, potřebuje Pillow).

## 1. Co je k práci

`python -I "${CLAUDE_SKILL_DIR}/formular.py" seznam` vypíše písaře, kteří hledají čtenáře, a prosby o přečtení.
Ukaž uživateli krátce obojí, s odhadem tokenů z tabulky, a zeptej se jednou otázkou:
- co udělat (prosba / písař; písaře doporuč, když na přepis zbývá dost limitu),
- jak ho uvést v indexu (jméno, přezdívka; k němu se připíše model a effort: `Jan Novák + claude-opus-5-5/high`),
- jakým modelem přepisovat: Opus 5.5 s effortem high (doporučeno, na přepisu změřeno); Fable nečte lépe než Opus
  a je dražší. Effort xhigh se nevyplatí: na 20 řádcích se s high shodl na 95 % znaků.

Kolik ubere z limitu předplatného, ukáže https://claude.ai/settings/usage; řekni stav před prací a po ní. Bez
souhlasu s odhadem nic nespouštěj.

## 2. Přepis řádků písaře

1. `python -I "${CLAUDE_SKILL_DIR}/formular.py" stahni <archiv>/<kniha> <ruka>` – do `~/matriky-ocr/<archiv>/<kniha>`
   archy po 10 řádcích, řádky, zmenšené strany a prázdný `ruce/<ruka>/prepis.tsv`. Popis knihy (název, roky,
   jazyk, obsah) najdeš v `https://pe-pan.github.io/matriky-index/data/cteni-knihy.json` podle `id`; ukázky písma
   v hlavním sezení neotvírej.
2. Pošli jednoho pomocného agenta podle [zadani-prepisu.md](zadani-prepisu.md) v **lehkém režimu** (odstavec na
   začátku zadání): model podle volby uživatele, effort high, jen místní soubory, nejvýš 30 obrázků, žádní další
   agenti. Hlavní sezení obrázky neotvírá; drž ho štíhlé (každé volání znovu čte celý kontext).
3. `python -I "${CLAUDE_SKILL_DIR}/formular.py" over <archiv>/<kniha> <ruka>` musí projít bez chyb. Řekni
   uživateli, kolik řádků je jistých, nejistých a vyřazených, a kolik tokenů agent spotřeboval (součet `usage` jeho
   volání; číslo, které vrátí nástroj Agent, je jen poslední volání).
4. Odeslání, vždy až po výslovném souhlasu uživatele:
   - **s účtem GitHub** (`gh auth status` je přihlášený): `formular.py komentar <archiv>/<kniha> <ruka> --jmeno
     "<jméno> + <model>/<effort>"` napíše `komentar.md`. Ukaž uživateli celý text komentáře a issue, kam půjde, a
     teprve po souhlasu ho pošli příkazem, který skript vypíše (`gh issue comment <issue> --body-file …`).
   - **bez účtu**: na https://pe-pan.github.io/matriky-index/cist.html#cist otevře uživatel knihu a písaře,
     tlačítkem „Načíst přepis ze souboru“ nahraje `prepis.tsv`, projde řádky s obrázky, napíše jméno a odešle.
     Ověření, že odesílá člověk, dělá jen on; Claude ho nikdy neřeší ani neobchází.
5. Co bude dál, řekni jednou větou: index přepis převezme za pár minut, sám spustí trénink (1–3 h na písaře) a
   výsledek (přesnost na kontrolních řádcích, odkaz na přečtený text) napíše do issue knihy; kdo do issue psal,
   dostane upozornění od GitHubu, kdo odeslal přes web s e-mailem, dostane e-mail. Čekat na výsledek není potřeba.
   Umí-li prostředí naplánovanou úlohu, nabídni jednorázovou kontrolu issue za 3 hodiny.

## 3. Prosba o přečtení

1. Prosba má knihu, snímek a stranu, typ a rok, někdy obec, pořadí zápisu na straně a poznámku žadatele. Snímek
   otevři podle odkazu z prosby:
   - v klonu indexu (je tam `tools/scan/slusne.py`) u archivů, které skripty stahují:
     `python tools/ocr/stahni.py <archiv>/<kniha> <složka> --snimky <číslo>` (jen ten jeden snímek);
   - jinak si snímek uloží uživatel z prohlížeče archivu a dá ti cestu k souboru.
   Každý dotaz na archiv jde přes `tools/scan/slusne.py`. Ověření robotů (CAPTCHA, ALTCHA, Turnstile) nikdy
   neřeš a neobcházej. DigiArchiv SOA Třeboň (`[DigiArchiv]` ve výpisu) Claude neotvírá; takovou prosbu přečte
   uživatel sám.
2. Zápis přečti doslovně a připrav řádek podle `docs/FORMAT.md` indexu (oddíl precteno.tsv): `snimek` jako v prosbě,
   `datum` ISO, `typ`, `obec` dnešním názvem, `osoby` s rolemi, `ostatni` (kmotři, svědci, povolání, věk),
   `jistota`, `cetl` (`<jméno> + <model>/<effort> <datum>`), prázdný `odkaz` a `text`: celý zápis doslovně, konec
   každého řádku zápisu `|`, nejisté `[?]`, nepřečtené `…`. Ukaž uživateli výřez a své čtení.
3. Odeslání po souhlasu uživatele:
   - **s gitem a `gh`**: řádek do `knihy/<archiv>/<kniha>/precteno.tsv` ve forku indexu, commit, `python tools/kontrola.py
     --zmeny upstream/main` s „chyb: 0“, pull request podle `AGENTS.md` indexu; do popisu samostatný řádek
     `<!-- prosba: <číslo issue prosby> -->`, aby žadatel po sloučení dostal zprávu. Text pull requestu ukaž předem.
   - **bez gitu**: na https://pe-pan.github.io/matriky-index/cist.html#prosby tlačítko „Přečíst“ u prosby; formulář
     vyplní a odešle uživatel, hodnoty polí mu dej připravené.

## Pravidla

- Index je veřejný (CC BY 4.0). Nic o uživateli, jeho rodině ani o žijících lidech; žádné výklady, kdo je kdo.
- Přepis je doslovný: pravopis písaře, zkratky nerozvedené, nic neopravovat ani nedoplňovat (pravidla v zadání).
- Bez výslovného souhlasu uživatele nic neodesílej: komentář, pull request ani formulář.
