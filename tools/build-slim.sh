#!/usr/bin/env bash
# Construit un binaire a1code compacté :
#   1) blood build --release --opt=z --lto=full
#   2) strip + retrait des sections non-exécutables (.blood_blame, .comment)
#   3) option --pack : enveloppe auto-extractible xz (filtre x86 + LZMA2 9e, avec cache dans $XDG_CACHE_HOME/a1code)
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"

OUT="${1:-a1code}"
PACK=0
if [ "${2:-}" = "--pack" ] || [ "${1:-}" = "--pack" ]; then
    PACK=1
    if [ "${1:-}" = "--pack" ]; then
        OUT="${2:-a1code}"
    fi
fi

RAW="$(mktemp)"
trap 'rm -f "$RAW" "$RAW.xz"' EXIT

blood build a1code.main -o "$RAW" --release --opt=z --lto=full
strip --strip-all "$RAW"
if command -v objcopy >/dev/null 2>&1; then
    objcopy --remove-section=.blood_blame --remove-section=.comment "$RAW" "$RAW" 2>/dev/null || true
fi

if [ "$PACK" -eq 0 ]; then
    mv "$RAW" "$OUT"
    chmod +x "$OUT"
    echo "ok: $OUT ($(wc -c < "$OUT") bytes)"
    exit 0
fi

xz --x86 --lzma2=preset=9e,pb=0 -c "$RAW" > "$RAW.xz"
SHA="$(sha256sum "$RAW.xz" | awk '{print substr($1,1,16)}')"
cat > "$OUT" <<EOF
#!/bin/sh
set -eu
CACHE="\${XDG_CACHE_HOME:-\$HOME/.cache}/a1code/bin-${SHA}"
if [ ! -x "\$CACHE" ]; then
    mkdir -p "\$(dirname "\$CACHE")"
    TMP="\$CACHE.\$\$"
    MARKER=\$(awk '/^__PAYLOAD__$/ {print NR+1; exit 0}' "\$0")
    tail -n +\$MARKER "\$0" | xz -dc > "\$TMP"
    chmod +x "\$TMP"
    mv "\$TMP" "\$CACHE"
fi
exec "\$CACHE" "\$@"
__PAYLOAD__
EOF
cat "$RAW.xz" >> "$OUT"
chmod +x "$OUT"
echo "ok: $OUT ($(wc -c < "$OUT") bytes, payload xz $(wc -c < "$RAW.xz") bytes, raw $(wc -c < "$RAW") bytes)"
