#!/bin/sh
# Avvia la versione modificata di Xournal++ installata in ~/Programmi/Xournal++
# (cmake --build xournalpp/build --target install). La voce "Xournal++" del menu usa questo file.
# Usa le impostazioni di ~/.config/xournalpp (separate da quelle del Flatpak).
# Non aprire lo stesso .xopp anche nel Flatpak: il salvataggio automatico di uno
# sovrascriverebbe le modifiche dell'altro.
#
# Caratteri: quelli copiati dal vecchio Flatpak in ~/.local/share/xournal-personale/fonts
# ("Sans" = DejaVu Sans, Carlito, Liberation...), così i testi hanno sempre la stessa larghezza
# e vanno a capo negli stessi punti. Valgono per questo programma e per testo_latex.py
# (xelatex li trova con fontconfig): il resto del desktop non cambia.
CARTELLA="$(dirname "$(readlink -f "$0")")"
CONF="${XDG_CACHE_HOME:-$HOME/.cache}/xournal-personale/fonts.conf"
FONTS="${XDG_DATA_HOME:-$HOME/.local/share}/xournal-personale/fonts"
[ -d "$FONTS" ] || FONTS=""
mkdir -p "$(dirname "$CONF")"
{
    echo '<?xml version="1.0"?>'
    echo '<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">'
    echo '<fontconfig>'
    [ -n "$FONTS" ] && echo "  <dir>$FONTS</dir>"
    for coppia in "sans-serif:DejaVu Sans" "Sans:DejaVu Sans" "serif:DejaVu Serif" "Serif:DejaVu Serif"; do
        echo "  <alias binding=\"strong\"><family>${coppia%%:*}</family><prefer><family>${coppia#*:}</family></prefer></alias>"
    done
    echo '  <include ignore_missing="yes">/etc/fonts/fonts.conf</include>'
    echo '</fontconfig>'
} > "$CONF"
export FONTCONFIG_FILE="$CONF"

# Icone dei pulsanti (xpp-*-symbolic.svg in icone/), solo per questo programma
ICONE="${XDG_CACHE_HOME:-$HOME/.cache}/xournal-personale/dati"
mkdir -p "$ICONE/icons/hicolor/scalable/actions"
for svg in "$CARTELLA"/icone/*.svg; do
    ln -sfn "$svg" "$ICONE/icons/hicolor/scalable/actions/$(basename "$svg")"
done
export XDG_DATA_DIRS="$ICONE:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
# testo_latex.py per impaginare i riquadri Markdown (versione modificata)
export XOURNAL_PERSONALE_DIR="$CARTELLA"
exec "${XOURNAL_PERSONALE_BIN:-$HOME/Programmi/Xournal++/bin/xournalpp}" "$@"
