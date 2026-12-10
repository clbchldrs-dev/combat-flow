#!/usr/bin/env bash
# Sub-3-minute Combat Flow recording. Press Enter between steps.
# Safe to run from any directory. Removes the demo burn on the way out
# so the vault still answers "3 still cold" for the next take.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"
BURN="$DIR/vault/RepBurn/burn-collar-tie.md"
copied=0

cleanup() {
  if [[ "$copied" -eq 1 && -f "$BURN" ]]; then
    rm -f "$BURN"
  fi
}
trap cleanup EXIT

if [[ -e "$BURN" ]]; then
  echo "Stop. $BURN is already in the vault, so the cold list will not start at 3."
  echo "Move that file out, then run this again."
  exit 1
fi

say() {
  echo ""
  echo "----------------------------------------------------------------"
  echo "SAY"
  printf '  %s\n' "$@"
  echo "----------------------------------------------------------------"
}

pause() {
  read -r -p "Press Enter. " _
}

echo "Combat Flow — sub-3-minute demo"
echo "Read the SAY block, then press Enter. The command runs under it."
echo "When the script exits, the burn file is removed and the vault is back to 3 cold."

say \
  "A jab can turn into a grab. I keep that as a graph I can ask without writing a query." \
  "This is the line from jab to a rear naked choke. Three of the five steps are still cold. I have not logged them."
pause
python3 "$DIR/ask.py" cold

say \
  "Logging one is copying a markdown file into the vault. No import step."
pause
cp "$DIR/demo/burn-collar-tie.md" "$BURN"
copied=1
echo "copied demo/burn-collar-tie.md -> vault/RepBurn/burn-collar-tie.md"

say \
  "Same question. Collar tie drops off. Two left. The file showed up, so the answer changed."
pause
python3 "$DIR/ask.py" cold

say \
  "A different question on the same graph. Jab, uppercut, underhook, seoi nage. The collar tie reaches that throw too."
pause
python3 "$DIR/ask.py" line jab seoi-nage

say \
  "And the same throw under another art's name. Osoto gari is an outside trip in wrestling, and a rasteira in capoeira."
pause
python3 "$DIR/ask.py" translate osoto-gari

say \
  "That is the entry. Install Relate, and run this script."
echo ""
echo "Done. Removing the burn file so the next run still starts at 3 cold."
