# Formát dat indexu

Jak jsou uložená data v `knihy/` a co znamenají jednotlivé soubory a sloupce. Pravidla pro přispěvatele (co se smí
měnit, lhůty, kontrola) jsou v [CONTRIBUTING.md](../CONTRIBUTING.md), co se s příspěvkem děje, v
[JAK-TO-FUNGUJE.md](../JAK-TO-FUNGUJE.md).

## Co v indexu je

Kromě matrik sem patří i další knihy se jmény: pozemkové (gruntovní) knihy, soupisy poddaných, familiantské knihy. Mají
stejnou strukturu; druh knihy říká pole `druh` v `kniha.yaml` (`matrika`, `pozemková kniha`, `urbář`,
`soupis poddaných`, `berní rula`, `sčítání lidu`, `policejní přihlášky`, `familianti`, `noviny`, `kronika`; chybí-li, jde o matriku). Zápisy přečtené dřív
při práci na rodokmenu mají ve sloupci `cetl` poznámku „(z rodokmenu …)“.

Skeny se neukládají (lze je kdykoli stáhnout z archivu). Plné exporty z PERO (PAGE XML s obrysy řádků) jsou mimo git.

## Struktura

```
knihy/<archiv>/<kniha>/
  kniha.yaml      popis knihy: archiv, název, farnost, roky, obsah (které snímky jsou N/O/Z), odkaz na portál,
                  volitelně mapa (odkaz na mapu knihy v Mapě matrik, github.com/ondrnovy/mapa-matrik), snimku
                  (počet snímků knihy na portálu; kontrola podle něj pozná snímek za koncem knihy), jak se
                  z čísla souboru dostat na snímek, a seznam ocr – u každého strojového čtení soubor, nástroj,
                  dokument, model, nastavení (rozbor rozložení, jazykový model, rozlišení), datum, snímky;
                  volitelně signatura a indexovano (viz Signatura a indexy jinde), precteno_cele (viz Celé přečtené
                  snímky) a pismo (viz Písmo)
  ocr-pero.tsv    strojový text z PERO: snímek, soubor, strana (L/R), řádek, obdélník x/y/šířka/výška v pixelech
                  obrázku, jistota (0–1), text – nekontrolovaný, s chybami
  stranky.tsv     stránky čtení ocr-pero.tsv: snímek, soubor, rozměry nahraného obrázku, počet řádků
  ocr-<cteni>.tsv,  další strojová čtení téže knihy (jiný nástroj nebo model, např. ocr-pero-czech.tsv,
  stranky-<cteni>.tsv   ocr-transkribus-czech-m1.tsv, doladěné ocr-pp6-<kniha>-<ruka>.tsv a ocr-trocr-<kniha>-<ruka>.tsv,
                  startovní ocr-pp6start-<kniha>-<ruka>.tsv) ve stejném formátu; každé čtení má vlastní dvojici souborů
  precteno.tsv    zápisy přečtené očima (formát níže)
  snimky.tsv      jen Porta fontium: snímek (pořadí na portálu) a soubor obrázku; z tools/scan/pf_snimky.py
  opravy.tsv      opravy strojového čtení (viz Vrstvy a opravy)
  vyklad.tsv      chyby písaře doložené jinými zápisy (formát níže)
  prepisy-radku.tsv  řádky přepsané pro doladění čtecího modelu: doslovný text řádku s polohou na snímku
                  (formát níže)
  doladeni.tsv    pokusy o doladění čtecího modelu na ruku písaře (tools/ocr, CTENI-KNIHY.md), i neúspěšné:
                  datum, ruka, úseky, řádků tréninku a kontroly, přesnost znaků doladěného a startovního modelu,
                  TužkyOCR a jiných čtení (např. pero 65.8), náskok před nejlepším z nich, výsledek (zapsáno,
                  nevede, bez tréninku), čtení, otisk startovního modelu, kdo přepsal
knihy/testy/      pokusná OCR (výřezy)
ciselniky/        části obcí z RÚIAN (okres stejnojmenných obcí pro web), převzato z Mapy matrik
tools/
  kontrola.py     kontrola dat (formát, povinná pole, lhůty pro žijící lidi, doklady výkladů, u pull requestu i body
                  k posouzení); běží u každého pull requestu
  hledej.py       volné hledání slova ve všech knihách (precteno, výklady, OCR s opravami; Levenshtein na začátku slova)
  cteni.py        kdo zápis četl a shoda nebo rozpor čtení různých čtenářů (pro kontrolu, web a hledej.py)
  pruhy.py        čtení skenů: rejstřík po svislých pruzích, kontrast vybledlé strany, mapa knihy z horních okrajů
  mapa.py         body pro Mapu matrik ze zápisů N/O/Z (bez jmen); posílá je workflow mapa.yml po každé změně dat
  opravy.py       přidání opravy strojového čtení do opravy.tsv
  vyklad.py       přidání výkladu (chyby písaře) do vyklad.tsv
  pero_import.py  převod exportu z PERO do knihy/…
  prehled.py      vygeneruje PREHLED.md
  z_issue.py      převod issue z formuláře Nové čtení na data (workflow cteni-z-issue.yml)
  cteni_issue.py  cesta 3 z CTENI-KNIHY.md na GitHubu: kniha a stav v issue „Čtu:“, kontrola přepisu z přílohy
                  nebo z formuláře na webu, podklady formulářů a data stránky web/cist.html, plán a výsledky
                  tréninku, popis pull requestu (workflow cteni-priprava.yml, cteni-prepis.yml, cteni-trenink.yml,
                  cteni-zverejneno.yml; společné kroky v cteni_gh.sh, zkouška zkouska_cteni_issue.py)
  cteni_relay/    prostředník formulářů na webu (Cloudflare Worker): žádosti o přípravu knihy, přepisy řádků, zápisy,
                  prosby o přečtení a žádosti o celou knihu od čtenářů bez účtu na GitHubu vloží jako bot do issue,
                  pošle e-maily; nastavení v cteni_relay/README.md
  ruian_body.py   definiční body částí obcí z RÚIAN pro mapu čtení (ciselniky/ruian_casti_obci_body.tsv)
  mista.py        tabulka míst a farních kostelů pro mapu čtení (ciselniky/mista.tsv, fary.tsv; návrhy z RÚIAN a Wikidat)
  web.py          vyrobí webovou stránku indexu do _site/ (GitHub Pages), i soubory po obcích s okresem podle RÚIAN
  ocr/            čtení celé knihy modelem doladěným na ruku písaře (ocr.py priprav a dokonci, kandidati.py,
                  install.ps1 a install.sh) – viz CTENI-KNIHY.md
  pero/           balik.py (skeny do balíků ≤ 9,4 MB), pero.js (nahrávání a export ve stránce PERO) – viz PERO.md
  scan/           stahování skenů: pfl.py (Porta fontium podle snímku, i pozemkové knihy a urbáře adresou knihy; pf_snimky.py = snimky.tsv knihy), ebget.py (eBadatelna SOA Praha), zget.py + rzip.py (VČA Zámrsk; vcakniha.py = celá kniha pro PERO),
                  zayt.py, books.py, bfilter.py (zayt.org), mza.py (Acta Publica, MZA Brno), zaopava.py (ZA Opava, cesty
                  ke snímkům zjistí tools/pero/zaopava.js v prohlížeči), cr.py (výřez skenu);
                  slusne.py = společný limit dotazů a mezipaměť stažených obrázků (~/.cache/rodokmen-snimky)
```

## Archivy

Složka `knihy/<archiv>/`: `portafontium` (SOA Plzeň; snímek = pořadí snímku na portálu, jak ho ukazuje prohlížeč a jak ho píše Mapa
matrik, ne číslo souboru obrázku – soubory mají mezery i vložené listy, převod dává `snimky.tsv` knihy z
`tools/scan/pf_snimky.py`), `soapraha` (eBadatelna, kniha = id matriky), `soatrebon`,
`soalitomerice` (digitální badatelna SOA Litoměřice; `url` = trvalý odkaz
`https://digi.soalitomerice.cz/digitalnibadatelna/permalink/<id>`, jak ho badatelna dává pod „Přímý odkaz na záznam“;
kniha viz níže), `vca` (ARON, `url` = `https://aron.vychodoceskearchivy.cz/apu/<uuid>`; kniha viz níže), `zayt`, `nacr`,
`mza` (Acta Publica, kniha = id z adresy matrika/detail/<id>; kolizi čísla se sčítací sadou řeší přípona, např. `10024-matrika`), `ahmp`, `familysearch` (kniha = číslo DGS),
`zaopava` (digitální badatelna ZA Opava, `url` = `https://digi.archives.cz/da/permalink/<id>`, u staršího id
s dvojtečkami `https://digi.archives.cz/da/permalink?xid=<id>`; adresu `…/da/vysledekDetail/<id>` badatelna v nové
relaci neotevře – nástroje ji při zápisu přepíšou a `tools/kontrola.py` ji u nové knihy a v přidaném sloupci `odkaz`
hlásí jako chybu; kniha viz níže),
`konskripce` (policejní přihlášky NA), `cuzk` (indikační skici stabilního katastru, kniha = id rastru
z adresy ags.cuzk.gov.cz/archiv/openmap.html?typ=skicic&idrastru=<id>; čtou se v prohlížeči archivu map ČÚZK),
`ndk` (Národní digitální knihovna, noviny; kniha = titul a ročník, snímek = strana ročníku), `zob` (fotodokumentace
židovských hřbitovů Židovské obce Brno, cemeteries.zob.cz; kniha = hřbitov, snímek = číslo hrobu, řádek = náhrobek typu Z).

**Kniha podle id v adrese** (`vca`, `zaopava`, `soalitomerice`). Nástroj nejdřív hledá knihu v indexu podle `url`
(každá kniha s adresou je v [data/knihy.json](https://pe-pan.github.io/matriky-index/data/knihy.json) na webu) a zápisy
přidá do její složky, ať se jmenuje jakkoli. Teprve knihu, která v indexu není, pojmenuje podle id v adrese: u uuid
jeho prvních 8 znaků malými písmeny (`14324801`), u staršího id `<počítač>:<běh>:<čas>:<počitadlo>` poslední dvě
části, dvojtečka nahrazená pomlčkou a minus počitadla ponechané (`09ddd7cea03b9b8d:4e496e4e:12216bae987:-7ce0` →
`12216bae987--7ce0`; počitadlo jde od záporných čísel ke kladným, `…:7ce0` je jiná kniha). Dřívější složky VČA
(`sign-…`) a ZA Opava (podle signatury) se nepřejmenovávají. Signatura patří do pole `signatura`. `tools/kontrola.py`
hlídá, že nová kniha má složku podle pravidla (u Litoměřic každá kniha) a že žádná jiná kniha téhož archivu nemá
v adrese stejné id.

## Signatura a indexy jinde

Dvě volitelná pole v `kniha.yaml`, aby šlo poznat, že knihu už někdo zpracoval jinde, a nečetla se zbytečně:

```yaml
signatura: "170-2"
indexovano:
  - kde: pmgenealogie.cz
    url: https://pmgenealogie.cz/Birth?Searchstring6=170-2
    typ: N
    roky: 1784–1798
    rozsah: celá
    zapsal: Jan Novák
    datum: 2026-12-16
    poznamka: jmenný rejstřík, ne doslovný přepis
```

| pole | obsah |
|---|---|
| `signatura` | signatura knihy v archivu, jak ji píše archiv. U VČA ji web odvodí z názvu knihy (`sign.: 170-2`), dokud pole chybí; ručně zapsané pole má přednost |
| `indexovano` | seznam míst, kde je kniha indexovaná; každá položka má pole níže |
| `kde` | název webu nebo projektu |
| `url` | odkaz na index té knihy (`https://` nebo `http://`) |
| `typ` | typy zápisů, které index pokrývá, jako ve sloupci `typ` (`N`, `N, O, Z`) |
| `roky` | rok nebo rozsah let indexu (`1784–1798`) |
| `rozsah` | `celá` (všechny zápisy těch typů a let), nebo `část` |
| `zapsal`, `datum` | kdo položku zapsal a kdy (`2026-12-16`) |
| `poznamka` | volitelně, nejvýš 300 znaků: jaký je to index (jmenný rejstřík, doslovný přepis, jen vybrané obce) |

Web ukazuje indexy jinde u knihy a v nabídce knih ke čtení; knihy indexované jinde řadí nabídka i
`tools/ocr/kandidati.py` na konec. Index jinde nic nezakazuje: kniha se smí číst dál, doslovný přepis s místem na
skenu je jiná práce než jmenný rejstřík. `tools/kontrola.py` obě pole ověří.

## Celé přečtené snímky

Volitelné pole `precteno_cele` v `kniha.yaml` říká, ze kterých snímků jsou v `precteno.tsv` všechny zápisy daného typu.
Bez něj nejde poznat, jestli je ze snímku přečteno všechno, nebo jen jeden zápis:

```yaml
precteno_cele:
  - snimky: "24–32, 66R, 71"
    typ: N
    cetl: claude-opus-5-5/medium 2026-12-24
    poznamka: na sn. 71 je spodní okraj pravé strany zakrytý
```

| pole | obsah |
|---|---|
| `snimky` | čísla snímků a rozsahy oddělené čárkou, číslované jako ve sloupci `snimek`. Samotné číslo znamená celý snímek; kde je celá přečtená jen jedna strana, patří za číslo `L` nebo `R` (`66R`). Rozsah je jen z celých snímků |
| `typ` | jeden typ zápisů jako ve sloupci `typ` (`N`); pro další typ patří další položka |
| `cetl` | kdo a čím snímky přečetl celé a kdy, stejně jako sloupec `cetl` (viz Kdo četl): čí je to tvrzení o úplnosti |
| `poznamka` | volitelně, nejvýš 300 znaků |

Celý snímek znamená, že každý zápis toho typu, který na něm je, má řádek v `precteno.tsv`, i když je část čtení
nejistá (`[?]`). Neznamená to, že je čtení správné: jistotu má každý zápis vlastní. Kdo si úplností není jistý, snímek
neuvádí. Neuvedený snímek nemusí být neúplný, jen o něm nikdo úplnost netvrdí. Snímky bez zápisů (desky, prázdné listy)
se neuvádějí.

`tools/kontrola.py` ověří tvar pole a to, že z každého uvedeného snímku (u `L` a `R` z té strany, nebo bez uvedené
strany) je v `precteno.tsv` aspoň jeden zápis daného typu. Úplnost sama z dat ověřit nejde.

## Písmo

Volitelné pole `pismo` v `kniha.yaml` říká, jakým písmem je kniha psaná: jeden krátký text pro celou knihu, nebo
písmo každé ruky (označení ruky jako v `doladeni.tsv`). Statistiky ho ukazují u pokusů o doladění, aby šlo srovnat
výsledky podle písma. Nejvýš 60 znaků; jazyk, písmo (kurent, latinka), století, souvislý text nebo tabulka:

```yaml
pismo: "latina 18. st., text"
```

```yaml
pismo:
  r8: "čeština, kurent 17. st., text"
  r5: "latina 17. st., tabulka"
```

## Přidání knihy

Celý postup (skeny podle archivu, nahrání do PERO, rozbor rozložení, volba modelu, export a import) je v
[PERO.md](../PERO.md). Zkráceně: skeny do PERO (Porta fontium a Acta Publica přímo z prohlížeče, ostatní z disku),
„Handwritten layout“, OCR „Czech Handwritten“ pro česky psané ruce a latinu, „Kurrent (German, Czech)“ pro německý
kurent, export, popis
exportu do `kniha.yaml` knihy a `python tools/pero_import.py <export.zip>`. Import čte vše z dat, do kódu se nesahá.

Strojový text z jiného nástroje (Transkribus, ScribbleSense) se importuje stejně, z exportu PAGE XML: položka v `ocr`
má vlastní `soubor` (`ocr-<cteni>.tsv`), `nastroj`, `model` a `nastaveni`; když export míchá víc modelů, má každý
model svou položku s `model_id`. Vznikne `ocr-<cteni>.tsv` a `stranky-<cteni>.tsv` vedle stávajících čtení.
Který nástroj čte které písmo a jak dobře, shrnuje [STROJOVE-CTENI.md](STROJOVE-CTENI.md).

## Vrstvy a opravy

Původní data se nepřepisují, opravy a výklady se přidávají zvlášť:

1. `ocr-pero.tsv` a `ocr-<cteni>.tsv` – strojový text, nemění se. Každé čtení (nástroj a model) má vlastní soubor;
   lepší čtení se přidá vedle, starší se nemaže – každý nástroj je silný na jiné písmo. Soubor se přepíše jen celý
   novým exportem téhož čtení.
2. `opravy.tsv` – opravy strojového čtení: co je na skenu opravdu napsáno (PERO „Plohar“, napsáno „Ploczar“). Oprava je
   ukotvená obdélníkem řádku na skenu, ne jeho číslem, takže přežije nové OCR. Přidává se nástrojem:

       python tools/opravy.py <kniha> <snímek+strana> <řádek> "<jak četl PERO>" "<co je napsáno>" --kdo "claude-opus-5-5/xhigh 2026-10-21"

   Sloupce: snimek, soubor, strana, x, y, sirka, vyska (obdélník řádku), puvodne (prázdné = celý řádek), spravne, kdo,
   jistota.
3. `precteno.tsv` – celé zápisy přečtené očima, doslovně, i s chybami písaře.
4. `vyklad.tsv` – chyby písaře: na skenu je čitelně napsáno něco, co jiné zápisy vyvracejí (jméno, věk, vztah). Zápis
   v `precteno.tsv` zůstává, jak je napsaný; výklad vedle něj říká, co je správně, a čím je to doložené (viz
   [vyklad.tsv](#vykladtsv--chyby-písaře)).

Jiný výklad (kdo osoba ve skutečnosti je, čí je sourozenec, ke které rodině patří) do indexu nepatří, ten je v rodokmenu
(ve sloupci `odkaz` se na něj dá odkázat).

`tools/hledej.py` prohledává `precteno.tsv` (zásah označen „[očima]“, s výkladem k zápisu „[výklad: …]“), správné hodnoty
z `vyklad.tsv` („[výklad]“ – hledání „Rozina“ najde i zápis, kde písař napsal Anna) a strojový text
s použitými opravami („[opraveno]“; hledá se i v původním znění).

## Kdo četl

Sloupec `cetl` v `precteno.tsv` (a stejně `kdo` v `opravy.tsv` a `vyklad.tsv`) uvádí u jazykového modelu jeho
identifikátor a nastavení effortu (`claude-sonnet-5-5/xhigh`), aby šlo zápisy přečtené slabším modelem nebo s nižším
effortem najít a přečíst znovu lepším. Na kvalitu čtení má vliv i rozlišení skenu (1600 px vs. výřez 4000 px); to
uvádí sloupec `ostatni`, pokud je známé.

Id modelu se píše, jak ho uvádí API (`claude-opus-5-5`, `gpt-5.2`, `o3`, `gemini-2.5-pro`, `grok-4`). Effort je
hodnota, jak ji nástroj nastavuje: `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max` (Anthropic, OpenAI,
Google a xAI používají různé podmnožiny), u starších modelů Gemini rozpočet na přemýšlení v tokenech
(`gemini-2.5-pro/8192`). V Claude Code je effort v záznamu sezení (`~/.claude/projects/<projekt>/<sezení>.jsonl`, pole
`effort`), v Codex CLI v nastavení `model_reasoning_effort`. Aplikace jako claude.ai, ChatGPT, Gemini nebo Copilot
obvykle ukazují jen model nebo režim: tam patří `neuvedeno` a u produktu model, který v něm četl
(`Copilot gpt-4.1/neuvedeno`). Kontrola (`tools/kontrola.py`) odmítne řádek, v jehož `cetl` je jazykový model bez id
a effortu (samotné „Claude“, „ChatGPT“ nebo „agent“) nebo s jinou hodnotou effortu.

Jméno člověka stojí na začátku, před modelem a datem (`Jan Novák + claude-opus-5-5/xhigh 2026-11-05`); podle něj web
počítá přispěvatele. Co je za prvním modelem nebo datem (`…, druhé čtení claude-opus-5-5/xhigh 2026-11-06`), je poznámka;
výjimkou je jméno za slovem `ověřil`.

## precteno.tsv – zápisy přečtené očima

Každý zápis, který člověk nebo agent při práci přečetl, i když se netýká hledané rodiny. Sloupce oddělené tabulátorem,
první řádek hlavička:

| sloupec | obsah |
|---|---|
| snimek | číslo snímku na portálu (pořadí v prohlížeči archivu) a strana, např. `124R` |
| datum | datum události v jednom z tvarů `1756-01-14`, `1757-04`, `~1723` nebo rozsah `1756–1758` (`1786/1787`); neznámý den nebo měsíc se vynechá, nejistě přečtené datum se zapíše bez otazníku a nejistota do `ostatni` (např. `datum nejisté`), aby šlo řadit a hledat; u `J` smí být prázdné |
| typ | `N` narození/křest, `O` sňatek, `Z` úmrtí/pohřeb, `P` převod gruntu v pozemkové knize (koupě, dědictví, přiženění, odhad), `S` řádek soupisu poddaných nebo sčítání lidu, `K` katastrální mapa (indikační skica: číslo domu, majitel), `J` jiné (ohlášky, atestát, rejstřík, familiant, prázdná strana) |
| obec | obec dnešním názvem a číslo domu (`Lhota 7`, `Praha – Nové Město 512`), aby šlo hledat podle místa; dobový tvar patří do `osoby` nebo `ostatni`, nejasnou obec nechte prázdnou; u pozemkové knihy i jméno gruntu (`Nová Ves 3, grunt Horákovský`) |
| osoby | hlavní osoby s rolí: `dítě: Jan; otec: Václav Novák; matka: Ludmila` (u O ženich, nevěsta a jejich rodiče; u P `prodávající: …; kupující: …; výměnkář: …`; u S `hospodář: …; manželka: …; děti: …`) |
| ostatni | kmotři, svědci, povolání, věk, příčina smrti – stručně; u P cena, splátky, výminek, svědci |
| jistota | `vysoká`, `střední`, `nízká` (smí následovat vysvětlení v závorce); nejisté čtení v textu značit `[?]` |
| cetl | kdo a kdy: jazykový model jako `model/effort datum` (`claude-sonnet-5-5/xhigh 2026-11-03`, ověření `…, ověřil claude-opus-5-5/xhigh 2026-11-04`), člověk jménem a datem (viz [Kdo četl](#kdo-četl)) |
| odkaz | volitelně odkaz na zpracovaný záznam jinde (např. v rodokmenu) |
| text | volitelně celý zápis doslovně, viz níže; povinně u zápisů přečtených jazykovým modelem |

Sloupec `text` je doslovné znění celého zápisu, znak po znaku, jak je napsaný: bez převodu do dnešního pravopisu
(`cz`, `rz`, `w`, `g` za j, `y`, `ss` zůstanou), zkratky nerozvedené a s tečkou (`Mž.`, `Pokrz.`), dlouhé s jako `s`,
nejistá místa `[?]`, nepřečtené kusy `…`. **Konec každého řádku zápisu se značí `|`** (bez mezer kolem); slovo
rozdělené na dva řádky se píše s `|` uprostřed (`Gete|nowicz`) a dělicí znaménko se vynechá. Podle `|` se zápis spáruje
s řádky skenu, takže každý takový zápis poslouží i k doladění čtecího modelu na ruku písaře
([CTENI-KNIHY.md](../CTENI-KNIHY.md)), a `tools/hledej.py` v něm najde i jména, která `osoby` a `ostatni` vynechávají.
Hlavička bez `text` platí také; kdo do takového souboru přidává první zápis s textem, připíše `text` na konec hlavičky. Prázdné
poslední sloupce (`odkaz`, `text`) smí v řádku chybět.

## prepisy-radku.tsv – přepsané řádky pro doladění modelů

Řádky, které člověk nebo Claude přepsal, aby se na nich doladil čtecí model na ruku písaře ([CTENI-KNIHY.md](../CTENI-KNIHY.md)).
Jsou to nejdražší data celého postupu (hodina až dvě člověka nebo miliony tokenů na ruku), a proto zůstávají v indexu,
i když doladěný model nevedl: kdykoli se na nich dá doladit jiný nebo lepší model. Výřezy řádků se do indexu nedávají;
snímek se stáhne z archivu a řádek se vyřízne podle polohy. Zapisuje je `tools/ocr/ocr.py dokonci` sám
(`tools/ocr/prepisy.py`), u přepisu přiloženého do issue knihy workflow `cteni-prepis.yml` hned po přiložení.
Sloupce oddělené tabulátorem, první řádek hlavička:

| sloupec | obsah |
|---|---|
| snimek, soubor, strana | snímek jako v `ocr-*.tsv` knihy, název obrázku a strana (L, R) |
| x, y, sirka, vyska | rámeček řádku v pixelech obrázku: z účaří a výšky písma TužkaOCR, proto zasahuje i do sousedních řádků; přesný výřez dá nové rozložení TužkaOCR (řádek, jehož rámeček se s tímto nejvíc překrývá) |
| sirka_obrazku, vyska_obrazku | rozměry obrázku, ke kterým se poloha vztahuje (jiné rozlišení se přepočítá poměrem) |
| text | doslovný přepis řádku podle pravidel v CTENI-KNIHY.md: pravopis písaře, zkratky nerozvedené, bez závorek a otazníků |
| jistota | `jistá`, `nejistá` (sporné místo popisuje poznámka) nebo prázdná |
| ucel | `trenink` nebo `kontrola` (řádky, na kterých se měřila přesnost a na kterých se netrénovalo) |
| ruka | označení ruky písaře v té knize (jako v `doladeni.tsv`) |
| prepsal | kdo a kdy přepsal, jako `cetl` v `precteno.tsv` |
| poznamka | poznámka přepisujícího k řádku |

Řádky z cizích přepisů se nemění ani nemažou. Přepisy řádků jen z knih, které končí nejpozději před 100 lety.

## vyklad.tsv – chyby písaře

Farář se občas spletl: zapsal matku jménem babičky, věk zemřelého odhadl o několik let vedle, popletl jméno. Kdo to
dokáže jinými zápisy, zapíše to do `vyklad.tsv` téže knihy. Sloupce oddělené tabulátorem, první řádek hlavička:

| sloupec | obsah |
|---|---|
| snimek, datum | vykládaný zápis, přesně jako v `precteno.tsv` téže knihy |
| udaj | který údaj je chybný: `věk zemřelého`, `jméno matky`, `jméno babičky (matky matky)`, … |
| napsano | co je v zápisu čitelně napsáno (`67`, `Anna`), bez `[?]` |
| spravne | co je správně (`63`, `Rozina`) |
| doklady | zápisy v indexu, které to dokazují: `<archiv>/<kniha>/<snimek> <datum> (popis)`, víc dokladů oddělených `; ` |
| kdo | kdo a kdy, stejně jako `cetl` (u jazykového modelu id a effort) |
| jistota | `vysoká` nebo `střední`; domněnka s nízkou jistotou sem nepatří |

Příklad (smyšlený):

    124R	1768-03-12	jméno matky	Anna	Rozina	portafontium/lhota-03/88L 1762-02-04 (sňatek rodičů); portafontium/lhota-03/131R 1770-05-02 (křest sourozence)	Jan Novák 2026-11-05	vysoká

Pravidla:

- **Doklady jsou zápisy v indexu.** Vykládaný zápis i každý doklad musí být v `precteno.tsv`, aby šel kdokoli ověřit
  na skenu; kontrola jinak řádek odmítne. Rodinná tradice nebo vlastní rodokmen doklad nejsou.
- **Jen čitelně napsaný údaj.** Je-li zapsaná hodnota nejistá (`24 [?]`), může jít o chybu čtení, ne písaře; pak
  patří do `precteno.tsv` nové, lepší čtení zápisu, ne výklad.
- **Původní čtení se nemění.** Kdo s výkladem nesouhlasí, přidá vlastní řádek.
- Přidává se nástrojem, který řádek před zápisem zkontroluje:

      python tools/vyklad.py <archiv>/<kniha> <snimek> <datum> "<udaj>" "<napsano>" "<spravne>" \
          --doklad "<archiv>/<kniha>/<snimek> <datum> (popis)" --kdo "Jan Novák 2026-11-05" [--jistota střední]
