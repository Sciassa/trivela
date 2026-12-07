#!/bin/bash
# Independent verification of every question of the packs (SPEC §0.15): each script recomputes one family of answers
# from the raw tables and the tournament sources, sharing no code with the generators. Run after `generate` (about
# 30-40 minutes); exit code 1 when any script reports an error. Usage: data/verify/run_all.sh [log file]
cd "$(dirname "$0")/.." || exit 2
export PYTHONPATH=.
LOG=${1:-cache/verify.log}
: > "$LOG"
for s in sets tournament_sets rankings tournament_rankings chains incrocio incrocio_refused maglia formazione bandiere clues \
         figurina_numbers figurina_clues stemma_logos stemma_options tiro_secco_curiosities tiro_secco_records tiro_secco_seasons \
         tiro_secco_nations; do
  echo "== $s" | tee -a "$LOG"
  uv run python "verify/$s.py" 2>&1 | grep -v UV_NATIVE | tee -a "$LOG" | grep -E "'bad'|\('B'|manca|di troppo|unverif|non valida|Traceback|Error" | head -20
done
if grep -qE "'bad'|\('B'|manca|di troppo|unverif|non valida|Traceback" "$LOG"; then echo "ERRORI: vedi $LOG"; exit 1; fi
echo "Nessun errore."
