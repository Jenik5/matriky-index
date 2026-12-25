# Společné kroky workflow cteni-*.yml (cesta 3 v CTENI-KNIHY.md): stav a komentáře v issue, štítky, větev a pull
# request knihy, podklady ve vydání podklady-k-prepisu. Načítá se v kroku workflow:  . tools/cteni_gh.sh
# Potřebuje REPO, ISSUE a GH_TOKEN. Text issue ani komentářů sem nepřichází: jen čísla, kniha a ruce ověřené
# v tools/cteni_issue.py a soubory, které připravil on.
set -euo pipefail

VYDANI=podklady-k-prepisu
VETEV="cteni-$ISSUE"
TMP="${RUNNER_TEMP:-/tmp}/cteni"
mkdir -p "$TMP"
export CTENI_HODNOTY="$TMP/hodnoty.env"
touch "$CTENI_HODNOTY"
BOT_JMENO="github-actions[bot]"
BOT_EMAIL="41898282+github-actions[bot]@users.noreply.github.com"

# Poslední hodnota, kterou zapsal tools/cteni_issue.py (vystup); bez eval.
hodnota() {
  sed -n "s/^$1=//p" "$CTENI_HODNOTY" | tail -n 1
}

# Soubor kostry knihy ve vydání, např. vca-62112025-kostra.zip.
kostra_jmeno() {
  printf '%s-kostra.zip' "${1//\//-}"
}

cteni_opravneni() {
  local perm
  perm=$(gh api "repos/$REPO/collaborators/$1/permission" --jq .permission 2>/dev/null || echo none)
  case "$perm" in admin|maintain|write) return 0 ;; *) return 1 ;; esac
}

cteni_stav_nacti() {
  gh api "repos/$REPO/issues/$ISSUE/comments" --paginate > "$TMP/komentare.json"
  python -I tools/cteni_issue.py stav "$TMP/komentare.json" "$TMP/stav.json"
}

# Komentář se stavem je v issue jeden: založí se poprvé a dál se přepisuje (úprava nikoho neupozorní).
cteni_stav_uloz() {
  local id
  python -I tools/cteni_issue.py stav-komentar "$TMP/stav.json" "$TMP/stav.md" --repo "$REPO"
  id=$(gh api "repos/$REPO/issues/$ISSUE/comments" --paginate --jq \
    ".[] | select(.user.login == \"$BOT_JMENO\" and (.body | startswith(\"<!-- cteni-stav\"))) | .id" | tail -n 1)
  if [ -n "$id" ]; then
    gh api -X PATCH "repos/$REPO/issues/comments/$id" -F body=@"$TMP/stav.md" --silent
  else
    gh api "repos/$REPO/issues/$ISSUE/comments" -F body=@"$TMP/stav.md" --silent
  fi
}

cteni_komentuj() {
  gh api "repos/$REPO/issues/$ISSUE/comments" -F body=@"$1" --silent
}

cteni_stitek() {
  gh api "repos/$REPO/issues/$ISSUE/labels" -f "labels[]=$1" --silent
}

cteni_bez_stitku() {
  gh api -X DELETE "repos/$REPO/issues/$ISSUE/labels/$(jq -rn --arg s "$1" '$s|@uri')" --silent 2>/dev/null || true
}

# Pracovní kopie na větvi knihy cteni-<issue>. Větev pokračuje (převinutá na main), když na ni míří otevřený pull
# request, nebo když nese commity, které main nemá, a žádný pull request z ní nebyl zavřen bez sloučení (výsledek ruky
# zapsaný po sloučení přepisu). Jinak je to nová větev z main. Nástroje jsou vždy z main; commituje se jen knihy/.
cteni_vetev() {
  local pr pokracuj=0 odmitnute
  git config user.name "$BOT_JMENO"
  git config user.email "$BOT_EMAIL"
  git fetch -q origin "+refs/heads/main:refs/remotes/origin/main"
  # sledovaná větev musí odpovídat GitHubu, podle ní hlídá push souběžné změny
  git fetch -q origin "+refs/heads/$VETEV:refs/remotes/origin/$VETEV" 2>/dev/null \
    || git update-ref -d "refs/remotes/origin/$VETEV" 2>/dev/null || true
  pr=$(gh pr list --repo "$REPO" --head "$VETEV" --state open --json number --jq '.[0].number // empty')
  if git rev-parse -q --verify "refs/remotes/origin/$VETEV" >/dev/null; then
    if [ -n "$pr" ]; then
      pokracuj=1
    elif [ -n "$(git rev-list -1 "origin/main..origin/$VETEV")" ]; then
      odmitnute=$(gh pr list --repo "$REPO" --head "$VETEV" --state closed --json mergedAt \
        --jq '[.[] | select(.mergedAt == null)] | length')
      if [ "$odmitnute" = 0 ]; then pokracuj=1; fi
    fi
  fi
  if [ "$pokracuj" = 1 ]; then
    git checkout -q -B "$VETEV" "origin/$VETEV"
    if ! git rebase -q origin/main; then
      git rebase --abort
      git checkout -q -B "$VETEV" "origin/$VETEV"
    fi
  else
    git checkout -q -B "$VETEV" origin/main
  fi
  git checkout -q origin/main -- tools
  git rev-parse HEAD > "$TMP/zaklad"
}

# Push větve knihy. Souběžný běh (převzetí přepisu během tréninku) mohl větev mezitím posunout: pak se na ni převinou
# jen commity tohoto běhu (od místa, kde cteni_vetev skončil) a zkusí se to znovu.
cteni_push() {
  local hlavicka cekano i
  hlavicka="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w0)"
  for i in 1 2 3; do
    cekano=$(git rev-parse -q --verify "refs/remotes/origin/$VETEV" || true)
    if git -c http.extraheader="$hlavicka" push -q --force-with-lease="refs/heads/$VETEV:$cekano" origin \
        "HEAD:refs/heads/$VETEV"; then
      git update-ref "refs/remotes/origin/$VETEV" HEAD
      return 0
    fi
    git fetch -q origin "+refs/heads/$VETEV:refs/remotes/origin/$VETEV" 2>/dev/null \
      || git update-ref -d "refs/remotes/origin/$VETEV" 2>/dev/null || true
    if git rev-parse -q --verify "refs/remotes/origin/$VETEV" >/dev/null; then
      if ! git rebase -q --autostash --onto "origin/$VETEV" "$(cat "$TMP/zaklad")"; then
        git rebase --abort
        return 1
      fi
      git rev-parse "origin/$VETEV" > "$TMP/zaklad"
    fi
  done
  return 1
}

# Pull request z větve knihy (název a popis z tools/cteni_issue.py pr), kontrola dat a její štítek jako u
# cteni-z-issue.yml: pull request založený tokenem workflow kontrola-pr.yml nespustí. Číslo zapíše do $TMP/pr.txt.
cteni_pr() {
  local pr url titul kontrola stitek jiny id
  titul=$(head -n 1 "$TMP/titul.txt")
  pr=$(gh pr list --repo "$REPO" --head "$VETEV" --state open --json number --jq '.[0].number // empty')
  if [ -z "$pr" ]; then
    url=$(gh pr create --repo "$REPO" --base main --head "$VETEV" --title "$titul" --body-file "$TMP/pr.md")
    pr=${url##*/}
  else
    gh pr edit "$pr" --repo "$REPO" --title "$titul" --body-file "$TMP/pr.md" >/dev/null
  fi
  echo "$pr" > "$TMP/pr.txt"
  set +e
  python -I tools/kontrola.py --zmeny origin/main > "$TMP/kontrola.txt" 2>&1
  kontrola=$?
  set -e
  cat "$TMP/kontrola.txt"
  python -I tools/kontrola_komentar.py "$TMP/kontrola.txt" "$kontrola" "$(git rev-parse HEAD)" > "$TMP/kontrola.md"
  if [ "$kontrola" = 0 ]; then stitek=k-posouzeni; jiny=kontrola-chyby; else stitek=kontrola-chyby; jiny=k-posouzeni; fi
  gh api -X DELETE "repos/$REPO/issues/$pr/labels/$jiny" --silent 2>/dev/null || true
  gh api "repos/$REPO/issues/$pr/labels" -f "labels[]=$stitek" --silent
  id=$(gh api "repos/$REPO/issues/$pr/comments" --paginate --jq \
    '.[] | select(.user.login == "github-actions[bot]" and (.body | startswith("<!-- kontrola-pr -->"))) | .id' \
    | tail -n 1)
  if [ -n "$id" ]; then gh api -X PATCH "repos/$REPO/issues/comments/$id" -F body=@"$TMP/kontrola.md" --silent
  else gh api "repos/$REPO/issues/$pr/comments" -F body=@"$TMP/kontrola.md" --silent; fi
}

# Nahraje soubory do vydání podklady-k-prepisu (předběžné vydání, založí se poprvé). Řádky souboru $1:
# <cesta><TAB><jméno ve vydání>; stejné jméno se přepíše.
cteni_podklady() {
  local zdroj jmeno
  if ! gh release view "$VYDANI" --repo "$REPO" >/dev/null 2>&1; then
    gh release create "$VYDANI" --repo "$REPO" --prerelease --target main --title "Podklady k přepisu řádků" \
      --notes "Formuláře prepis.html, hranice písařů a kostry knih, které čtou čtenáři cesty 3 (CTENI-KNIHY.md). Soubory spravuje workflow cteni-priprava.yml; nová příprava knihy je přepíše."
  fi
  mkdir -p "$TMP/podklady"
  while IFS=$'\t' read -r zdroj jmeno; do
    [ -n "$jmeno" ] || continue
    cp "$zdroj" "$TMP/podklady/$jmeno"
    gh release upload "$VYDANI" "$TMP/podklady/$jmeno" --repo "$REPO" --clobber
  done < "$1"
}

# Web indexu (pages.yml) se sestaví znovu, aby formulář na webu ukázal nový stav knihy (příprava, převzatý přepis).
cteni_web() {
  gh workflow run pages.yml --repo "$REPO" --ref main || echo "web indexu se nepodařilo obnovit"
}

# Oznámení prostředníkovi (tools/cteni_relay), který pošle čekající e-maily čtenářů: cteni_oznam <událost> [ruce JSON].
# Bez CTENI_RELAY a CTENI_OZNAM (proměnná a tajemství repozitáře) se nic neposílá.
cteni_oznam() {
  if [ -z "${CTENI_RELAY:-}" ] || [ -z "${CTENI_OZNAM:-}" ]; then return 0; fi
  python -I -c 'import json, sys
d = {"issue": int(sys.argv[1]), "udalost": sys.argv[2]}
if sys.argv[3]:
    d["ruce"] = json.loads(sys.argv[3])
print(json.dumps(d))' "$ISSUE" "$1" "${2:-}" > "$TMP/oznam.json"
  cteni_posli_oznameni "$TMP/oznam.json"
}

# Hotový JSON oznámení ze souboru $1 pošle prostředníkovi.
cteni_posli_oznameni() {
  if [ -z "${CTENI_RELAY:-}" ] || [ -z "${CTENI_OZNAM:-}" ]; then return 0; fi
  curl -sS --fail-with-body --max-time 60 -X POST "${CTENI_RELAY%/}/oznam" -H "Authorization: Bearer $CTENI_OZNAM" \
    -H "Content-Type: application/json" --data @"$1" || echo "prostředník oznámení nepřijal"
  echo
}

# Bot prostředníka (GitHub App) smí dávat štítky jako správce; jeho jméno je proměnná repozitáře CTENI_BOT.
cteni_spravce_nebo_bot() {
  if [ -n "${CTENI_BOT:-}" ] && [ "$1" = "$CTENI_BOT" ]; then return 0; fi
  cteni_opravneni "$1"
}

cteni_kostra_stahni() {
  gh release download "$VYDANI" --repo "$REPO" -p "$(kostra_jmeno "$1")" -D "$2" --clobber
}
