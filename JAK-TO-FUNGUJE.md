# Jak to funguje

Index matrik ukládá doslovné přepisy zápisů z matrik a dalších knih se jmény, každý s místem na skenu v archivu,
a strojový text celých knih, ve kterém jde hledat jména. Tady je popsané, co se stane, když něco pošlete nebo
o něco požádáte: kdo co dělá, jak dlouho to trvá, kam výsledek dojde, co je veřejné a co se děje s vašimi údaji.

Kdo v textu vystupuje:

- **čtenář** – kdokoli, kdo čte nebo přepisuje; účet na GitHubu nepotřebuje;
- **správce** – správce repozitáře; slučuje příspěvky;
- **prostředník** – malý program u Cloudflare, přes který web posílá formuláře na GitHub (statická stránka sama
  nic zapsat nemůže); jen on zná e-maily čtenářů;
- **bot** – účet `matriky-index-prepis[bot]`, jehož jménem prostředník zakládá issue a píše komentáře;
- **workflow** – automatické kroky na GitHubu (GitHub Actions).

## Poslání vlastního čtení

Přečetli jste zápis nebo celou stranu, třeba při hledání vlastních předků? Pošlete ho, ať ho nikdo nemusí číst
znovu. Hodí se i zápisy, které se vaší rodiny netýkají.

| cesta | pro koho | jak |
|---|---|---|
| pull request | s gitem nebo s AI agentem (Claude Code, Codex …) | nové řádky v `knihy/<archiv>/<kniha>/precteno.tsv`; agent ho připraví sám podle [AGENTS.md](AGENTS.md) |
| formulář „Nové čtení“ | bez gitu, s účtem na GitHubu | [Issues → Nové čtení](../../issues/new?template=nove-cteni.yml): odkaz na knihu a pod ním zápisy zkopírované z tabulky |
| úprava v prohlížeči | s účtem na GitHubu | `precteno.tsv` knihy na GitHubu → tužka → nové řádky na konec → „Propose changes“ |
| plugin `do-indexu` | s Claude Code a skillem [rodokmen](https://github.com/sarsonj/rodokmen-skill) | zápisy přečtené při práci na rodokmenu pošle pull requestem, nebo bez gitu formulářem „Nové čtení“ ([README](README.md#tady-na-githubu)) |
| formulář zápisu na webu | bez účtu | [Poslat čtení](https://pe-pan.github.io/matriky-index/cist.html#zapis): kniha z indexu nebo odkaz na portál archivu, zápis po polích a doslovný text po řádcích; zápisy se sbírají do dávky |

Co se pak stane:

| krok | kdo | jak dlouho | co se stane |
|---|---|---|---|
| odeslání z webu | prostředník, bot | sekundy | ověří, že odesílá člověk, zkontroluje tvar a lhůty a založí issue se štítkem `nové čtení` ve stejném tvaru jako formulář na GitHubu; nejvýš 20 dávek denně za celý web |
| převod | workflow | minuty | z issue „Nové čtení“ vznikne pull request sám; issue dostane komentář s odkazem na něj |
| kontrola dat | workflow | minuty | `tools/kontrola.py` ověří formát a pravidla a dá pull requestu štítek (viz [Kontrola a sloučení](#kontrola-a-sloučení)) |
| oprava | vy | | při štítku `kontrola-chyby` opravíte pull request nebo issue (Edit); kontrola proběhne znovu. Zápisy z webu opravíte, až o to správce požádá (viz [Odpověď na příspěvek z webu](#odpověď-na-příspěvek-z-webu)) |
| kontrola modelem | správce | dny | u zápisů z webu porovná jazykový model pole zápisu s vaším doslovným textem; rozdíly popíše správce komentářem v issue |
| sloučení | správce | dny | namátkou porovná několik zápisů se skeny a pull request sloučí; issue se zavře samo |
| zveřejnění | workflow | minuty | zápisy jsou na webu a v [PREHLED.md](PREHLED.md); body bez jmen jdou do [Mapy matrik](https://github.com/ondrnovy/mapa-matrik) |

Veřejné je všechno, co pošlete: zápisy, jméno ve sloupci `cetl` a účet na GitHubu, ze kterého jste je poslali
(z webu účet nepotřebujete, issue založí bot). Necháte-li ve formuláři e-mail, dozvíte se o přijetí i o dotazu
správce. Stav odeslaných zápisů z webu ukazuje rámeček „Moje zápisy“ na
stránce [Pomoci číst](https://pe-pan.github.io/matriky-index/cist.html); pamatuje si ho jen váš prohlížeč.
Pravidla (co se smí měnit, lhůty, licence) jsou v [CONTRIBUTING.md](CONTRIBUTING.md), formát v
[docs/FORMAT.md](docs/FORMAT.md).

## Přečtení celé knihy: přepis řádků v prohlížeči

Chcete, aby se dalo hledat v celé knize vaší vesnice? Přepíšete 70 řádků jednoho písaře, model PP-OCRv6 se na nich
naučí jeho ruku a přečte jeho část knihy. Hodí se na česky psané ruce 17.–18. století (kurent i latinka) a na latinu;
německý kurent 19. století čte lépe TrOCR, který se zatím ladí jen
[s Claudem nebo se skripty](#čtení-celé-knihy-s-claudem-nebo-se-skripty). Funguje to u knih z Porta fontium (SOA Plzeň) a z Východočeských archivů
(VČA); stačí prohlížeč na stránce [Přepis řádků](https://pe-pan.github.io/matriky-index/cist.html).

| krok | kdo | jak dlouho | co se stane |
|---|---|---|---|
| výběr knihy | čtenář | | „Chci číst tuto knihu“ na webu; můžete nechat e-mail |
| žádost | prostředník, bot | sekundy | ověří, že odesílá člověk, a založí issue „Čtu: <archiv>/<kniha>“ (nebo vrátí otevřené) |
| příprava | workflow | 1–2 h na 300 snímků, s čekáním několik hodin | stáhne skeny z archivu, najde řádky, rozdělí knihu podle písařů a na web dá formuláře rukou, které hledají čtenáře; do issue napíše tabulku rukou. Knihy VČA se připraví samy, nejvýš 3 denně; knihy Porta fontium připravuje správce |
| oznámení | prostředník | minuty | nechali-li jste e-mail, přijde zpráva, že je kniha připravená |
| přepis | čtenář | 1–2 h na ruku | přepíšete 50 řádků na trénink a 20 na kontrolu přímo na stránce; rozpracovaný přepis si pamatuje váš prohlížeč; e-mail pro odpověď nepovinně |
| převzetí | prostředník, workflow | minuty | přepis přijde do issue jako komentář bota; workflow ho ověří a přepsané řádky zapíše do `prepisy-radku.tsv` knihy v pull requestu |
| učení a čtení | workflow | 1–3 h na ruku, spustí se samo po převzetí přepisu | model se doladí na každou přepsanou ruku, změří se na kontrolních řádcích a přečte její úseky knihy; výsledek, i „model nevede“, jde do pull requestu |
| sloučení | správce | dny | po kontrole dat pull request sloučí; issue se zavře |
| výsledek | workflow, prostředník | minuty | na webu je stránka výsledku (rámeček „Moje knihy“) a strojový text celé knihy; nechali-li jste e-mail, přijde zpráva |

Přepsané řádky zůstanou v indexu, i když model nevede: kdykoli se na nich dá doladit jiný model. Podrobnosti
a pravidla přepisu jsou v [CTENI-KNIHY.md](CTENI-KNIHY.md#cesta-3-jen-přepis-řádků).

Veřejné je: issue knihy, váš přepis řádků, jméno, které ve formuláři napíšete (sloupec `prepsal`), a výsledek
učení. E-mail veřejný není, viz [Osobní údaje a lhůty](#osobní-údaje-a-lhůty).

## Kniha z jiného archivu

Knihy jiných archivů (eBadatelna SOA Praha, Acta Publica MZA, ZA Opava, FamilySearch …) GitHub sám nestáhne.

1. Čtenář nabídne přepis formulářem [„Přepíšu řádky“](../../issues/new?template=prepisu-radky.yml): jaké písmo čte
   a kterou knihu nebo vesnici by rád.
2. Někdo s počítačem (správce nebo dobrovolník, cesta 1 nebo 2 níže) knihu připraví a do issue knihy „Čtu: …“
   přiloží `prepis.html` rukou, které hledají čtenáře; čtenář dostane odkaz.
3. Čtenář přepíše řádky v `prepis.html` ve svém prohlížeči a hotový `prepis.tsv` přetáhne do komentáře v issue.
4. Kdo knihu připravil, doladí model a pošle výsledek jako pull request; dál jako výše.

Kniha z DigiArchivu (SOA Třeboň) se nestahuje vůbec, čte ji jen člověk v prohlížeči archivu.

## Čtení celé knihy s Claudem nebo se skripty

Kdo má počítač, udělá celou knihu sám, i bez čekání na správce:

- **s Claudem** (Claude Code): ve složce klonu indexu napíšete „Přečti knihu <archiv>/<kniha> doladěným modelem“;
  skill `cteni-knihy` se zeptá, co chcete dělat sami, a zbytek obstará;
- **se skripty**: `tools/ocr/ocr.py priprav`, přepis řádků v `prepis.html`, `ocr.py dokonci`.

Nejdřív založte issue „Čtu: <archiv>/<kniha>“ (formulář „Čtu knihu“), ať knihu nečte někdo další souběžně.
Výsledek pošlete pull requestem s `Closes #<číslo issue>`; dál jako u vlastního čtení. Návod se všemi kroky, časy
a nároky na počítač je v [CTENI-KNIHY.md](CTENI-KNIHY.md).

## Prosba o přečtení zápisu

Našli jste předka v knize, ale zápis nepřečtete? Požádejte o přečtení a dobrovolníci, kteří staré písmo čtou, vám
ho přečtou. Obrázek se neposílá: čtenář si snímek otevře v archivu, proto prosba popisuje co nejpřesněji, kde zápis
je.

| krok | kdo | jak dlouho | co se stane |
|---|---|---|---|
| prosba | žadatel | | na webu u řádku strojového textu knihy „požádat o přečtení“ (přenese knihu, snímek, stranu a místo řádku), nebo [formulář prosby](https://pe-pan.github.io/matriky-index/cist.html#prosba): kniha z indexu nebo odkaz na portál archivu, snímek, strana, kolikátý zápis shora nebo datum, typ a rok (povinný kvůli lhůtám), co jste už přečetli, krátká poznámka; e-mail nepovinně |
| zveřejnění | prostředník, bot | sekundy | ověří, že odesílá člověk, tvar a lhůty, a založí issue „Prosba: <archiv>/<kniha> sn. <snímek>“ se štítkem `prosba`; nejvýš 20 proseb denně za celý web |
| seznam proseb | workflow | při nejbližší aktualizaci webu | prosba se objeví v [seznamu proseb](https://pe-pan.github.io/matriky-index/cist.html#prosby) s odkazem přímo na snímek, kde to archiv dovolí, jinak na knihu |
| čtení | čtenář | | otevře snímek v archivu, zápis přečte a pošle ho tlačítkem „Přečíst“, tedy formulářem zápisu s číslem prosby, nebo pull requestem s řádkem `<!-- prosba: <číslo> -->` v popisu (skill `pomoc-indexu`); dál jako [vlastní čtení](#poslání-vlastního-čtení) |
| oznámení | workflow, prostředník | minuty po sloučení | do prosby přibude komentář a štítek `přečteno`; nechal-li žadatel e-mail, přijde mu zpráva s odkazem na knihu v indexu |
| uzavření | správce | | prosba zůstává otevřená pro druhé čtení, které by první potvrdilo; zavírá ji správce |

Žadatel je anonymní: prosba neobsahuje jeho jméno ani účet. Do poznámky nepatří nic o rodině ani o žijících lidech,
prosba je veřejná. O zápisy mladší než 100 let (narození) nebo 75 let (sňatky, úmrtí) žádat nejde; hlídá to
prohlížeč, prostředník i sestavení webu. Skeny knih z DigiArchivu (SOA Třeboň) žádný automatický krok indexu
neotevírá.

## Žádost o přečtení celé knihy

Kniha vaší farnosti ještě přečtená není a hledat v ní nejde? Požádejte o přečtení celé knihy nebo jejího úseku.
Žádosti o tutéž knihu se sčítají; dobrovolníci a správce podle nich vybírají, co číst nebo připravit ke strojovému
čtení. Termín slíbit nejde.

| krok | kdo | jak dlouho | co se stane |
|---|---|---|---|
| žádost | žadatel | | na stránce knihy „Požádat o přečtení celé knihy“, nebo [formulář žádosti](https://pe-pan.github.io/matriky-index/cist.html#kniha-prosba): kniha z indexu nebo odkaz na portál archivu, nepovinně roky, typ zápisů, obec a krátká poznámka; e-mail nepovinně |
| zveřejnění | prostředník, bot | sekundy | ověří, že odesílá člověk, a založí issue „Žádost o knihu: <archiv>/<kniha>“ se štítkem `žádost o knihu`; další žádost téže knihy jen zvýší počet v tomtéž issue a doplní svůj úsek; tentýž e-mail se u knihy počítá jednou; nejvýš 20 žádostí denně za celý web |
| seznam | workflow | při nejbližší aktualizaci webu | kniha se objeví v [seznamu knih, o které se žádá](https://pe-pan.github.io/matriky-index/cist.html#knihy-zadosti), seřazená podle počtu žádostí; stránka knihy ukáže, kolik lidí o ni žádá |
| čtení | čtenář, správce | dny až měsíce | kdokoli knihu přečte [přepisem řádků](#přečtení-celé-knihy-přepis-řádků-v-prohlížeči) nebo [s Claudem či se skripty](#čtení-celé-knihy-s-claudem-nebo-se-skripty); správce ji může připravit ke strojovému čtení |
| oznámení | workflow, prostředník | minuty po sloučení | když kniha dostane v `main` nové strojové čtení (aspoň 500 řádků) nebo aspoň 20 přečtených zápisů, přibude do žádosti komentář a štítek `přečteno`; kdo nechal e-mail, dostane zprávu s odkazem na knihu |
| uzavření | správce | | žádost zůstává otevřená, dokud není přečtené, o co se žádalo; zavírá ji správce |

Žadatel je anonymní. Prostředník si kvůli počítání hlasů pamatuje 180 dní jen otisk e-mailu (ne adresu samotnou);
adresa pro zprávu se po vyřízení smaže, nejpozději po 180 dnech. O úseky mladší než 75 let žádat nejde.

## Odpověď na příspěvek z webu

Účet na GitHubu čtenář z webu nemá, komentáře v issue mu samy nepřijdou. Nechal-li ve formuláři e-mail, pošle mu je
prostředník:

| co udělá správce v issue příspěvku | co dostane přispěvatel |
|---|---|
| napíše komentář a přidá štítek `k opravě` | e-mail s komentářem; u přepisu řádků a u zápisů i odkaz, kterým příspěvek opraví ve formuláři a pošle znovu |
| napíše komentář a zavře issue jako „not planned“ (nebo přidá štítek `nepřijato`) | e-mail s komentářem, že příspěvek přijat nebyl |
| sloučí pull request se zápisy z webu | e-mail, že zápisy jsou v indexu |

- Komentář napište **dřív** než štítek: posílá se poslední komentář toho, kdo štítek přidal nebo issue zavřel, ne starší
  než tři dny. Píše se do issue, ne do pull requestu, a srozumitelně pro někoho, kdo GitHub nezná.
- Jako „not planned“ zavírejte jen to, co se opravdu nepřijímá: e-mail to tak přispěvateli řekne.
- Opravená dávka zápisů přepíše totéž issue a jeho pull request, opravený přepis přibude jako nový komentář; štítek
  `k opravě` se sundá sám. První přepis další ruky ho nechává být.
- Stejný stav ukazují i rámečky „Moje knihy“, „Moje zápisy“ a „Moje prosby“ v prohlížeči, ze kterého přispěvatel
  posílal.
- U prosby a žádosti o knihu se ve formuláři nic neopravuje; odpovědět jde komentářem na GitHubu, nebo novým
  příspěvkem.
- Odkaz na opravu zápisů dovolí dávku přepsat, proto ho nepřeposílejte.

## Kontrola a sloučení

- **Kontrola dat** (`tools/kontrola.py`) běží u každého pull requestu a dá mu štítek:
  - `kontrola-chyby` – formát, povinná pole, lhůty, změněné nebo smazané řádky; opraví autor;
  - `k-posouzeni` – bez chyb, ale pár míst nechává na správci (slovo příbuzenství, nové jméno čtenáře, hodně nízké
    jistoty …); opravovat nic netřeba;
  - `kontrola-ok` – bez chyb i bez bodů k posouzení.
- **Správce** pull request projde a namátkou porovná několik řádků se skeny. Pull requesty z issue slučuje vždy
  správce.
- **Kontrola modelem** u zápisů z webu: jazykový model porovná pole zápisu (datum, typ, obec, osoby, ostatní)
  s doslovným textem téhož čtenáře, ne se skenem. Hledá jméno nebo datum, které v textu není, typ, kterému text
  odporuje, a výklad v polích. Rozdíly navrhne a komentář do issue napíše správce.
- **Jen přidávat.** Řádky, které už v indexu jsou, se nemění ani nemažou. Jiné čtení téhož zápisu se přidá jako
  další řádek; index pak ukáže **shodu** (čtení se ve jménech shodují), nebo **rozpor**, který rozhodne sken
  ([docs/HLEDANI.md](docs/HLEDANI.md#víc-čtení-téhož-zápisu-shoda-a-rozpor)).
- **Do indexu patří jen to, co stojí v zápisu.** Kdo osoba ve skutečnosti je a s kým je spřízněná, do indexu
  nepatří; chyba písaře doložená jinými zápisy jde do `vyklad.tsv`.

## Osobní údaje a lhůty

- **Veřejné** je vše v repozitáři: zápisy, jméno čtenáře ve sloupcích `cetl` a `prepsal`, účet na GitHubu, ze
  kterého přišel pull request nebo issue, a historie změn.
- **E-mail** z formulářů na webu je nepovinný. Zůstává jen u prostředníka (ne na GitHubu, ne v datech indexu)
  a chodí na něj jen zprávy k vašemu příspěvku. Po poslední z nich (výsledek, přijetí, nepřijetí) se smaže, nejpozději
  sám po 180 dnech (žádost o knihu, prosba o přečtení) nebo roce (přepis, zápisy). Zprávy rozesílá služba Resend,
  která si záznam o odeslaných zprávách drží 30 dní.
- **Lhůty.** Zápisy narozených a sčítání lidu se přidávají jen starší než 100 let, sňatků a úmrtí starší než
  75 let (zákon o matrikách 301/2000 Sb.); mladší kontrola odmítne. Přepisy řádků jen z knih, které končí
  nejpozději před 100 lety.
- **Skeny** index neukládá; zůstávají v archivech a stahují se ohleduplně
  ([CONTRIBUTING.md](CONTRIBUTING.md#ohleduplnost-k-archivům)).
- **Licence:** data CC BY 4.0, nástroje MIT. Autorství zůstává vidět ve sloupci `cetl` a v historii.

## Diskuze

V [Diskuzích](../../discussions) se ptejte a radíte, ne v issue:

- **Otázky a nápověda** – jak přečíst slovo, kde najít knihu, jak poslat čtení;
- **Nápady** – co by indexu pomohlo;
- **Představte se** – kdo jste a kterou vesnici nebo písmo čtete;
- **Oznámení** – novinky indexu, píše správce;
- **Obecné** – vše ostatní.

Issue jsou pro konkrétní práci: „Čtu: <archiv>/<kniha>“, „Nové čtení“, „Přepíšu řádky“, prosby o přečtení a chyby
v indexu. Do
diskuzí ani issue nepište údaje o žijících lidech ani rodinné podrobnosti, které nechcete mít veřejně.
