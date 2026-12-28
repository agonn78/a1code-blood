#!/usr/bin/env bash
# Construit un binaire a1code compacté :
#   1) blood build --release --opt=z --lto=full
#   2) strip + retrait des sections non-exécutables (.blood_blame, .comment)
#   3) option --pack : enveloppe auto-extractible xz (filtre x86 + LZMA2 9e, avec cache dans $XDG_CACHE_HOME/a1code)
# Option --raw-out <chemin> : copie aussi le binaire brut issu du MÊME build
# Blood (la CI et la release évitent ainsi un second build).
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"

OUT="a1code"
OUT_SET=0
PACK=0
RAW_OUT=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --pack)
            PACK=1
            ;;
        --raw-out)
            shift
            if [ "$#" -eq 0 ]; then
                echo "usage: $0 [sortie] [--pack] [--raw-out chemin]" >&2
                exit 2
            fi
            RAW_OUT="$1"
            ;;
        --raw-out=*)
            RAW_OUT="${1#--raw-out=}"
            ;;
        -*)
            echo "option inconnue : $1" >&2
            exit 2
            ;;
        *)
            if [ "$OUT_SET" -ne 0 ]; then
                echo "sortie déjà fournie : $1" >&2
                exit 2
            fi
            OUT="$1"
            OUT_SET=1
            ;;
    esac
    shift
done

RAW="$(mktemp)"
trap 'rm -f "$RAW" "$RAW.xz"' EXIT

blood build a1code.main -o "$RAW" --release --opt=z --lto=full
strip --strip-all "$RAW"
if command -v objcopy >/dev/null 2>&1; then
    objcopy --remove-section=.blood_blame --remove-section=.comment "$RAW" "$RAW" 2>/dev/null || true
fi

copy_raw_out() {
    if [ -n "$RAW_OUT" ]; then
        mkdir -p "$(dirname "$RAW_OUT")"
        cp "$RAW" "$RAW_OUT"
        chmod +x "$RAW_OUT"
    fi
}

if [ "$PACK" -eq 0 ]; then
    mkdir -p "$(dirname "$OUT")"
    mv "$RAW" "$OUT"
    chmod +x "$OUT"
    if [ -n "$RAW_OUT" ] && [ "$RAW_OUT" != "$OUT" ]; then
        cp "$OUT" "$RAW_OUT"
        chmod +x "$RAW_OUT"
    fi
    echo "ok: $OUT ($(wc -c < "$OUT") bytes)"
    exit 0
fi

copy_raw_out
xz --x86 --lzma2=preset=9e,dict=4MiB,pb=0,lc=4,mf=bt3,nice=112 -c "$RAW" > "$RAW.xz"
SHA="$(sha256sum "$RAW.xz" | awk '{print substr($1,1,16)}')"
mkdir -p "$(dirname "$OUT")"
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
