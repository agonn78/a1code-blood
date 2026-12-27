#!/usr/bin/env bash
# Rapport de taille du binaire a1code :
#   - brut stripé (sans .blood_blame/.comment), compressé auto-extractible (xz x86 + LZMA2 9e)
#   - nombre de copies compilées de run_turn_core (monomorphisation par provide)
#   - 10 plus gros symboles de code
# Usage : tools/size-report.sh [--top N]
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"

TOP=10
if [ "${1:-}" = "--top" ] && [ -n "${2:-}" ]; then
    TOP="$2"
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

line="$(./tools/build-slim.sh "$TMP/packed" --pack | tail -n 1)"
raw="$(printf '%s\n' "$line" | sed -n 's/.*raw \([0-9]*\) bytes.*/\1/p')"
packed="$(wc -c < "$TMP/packed")"

# Les copies monomorphisées de run_turn_core pèsent ~50 Ko ; les thunks de
# closure `par_map` (run_read_tool_one) partagent le préfixe mangled mais
# font quelques dizaines d'octets : ne compter que les vraies copies.
blood build a1code.main -o "$TMP/sym" --release --opt=z --lto=full --symbols >/dev/null
copies="$(nm --size-sort -S -t d "$TMP/sym" | awk '$2 >= 1024 && $4 ~ /agent\.run_turn_core/ {c++} END {print c+0}')"

echo "brut:      ${raw} octets"
echo "compressé: ${packed} octets"
echo "copies run_turn_core: ${copies}"
echo "--- ${TOP} plus gros symboles"
nm --size-sort -S -t d "$TMP/sym" | tail -n "$TOP" | awk '{printf "%8d  %s\n", $2, $4}' | cut -c1-160
