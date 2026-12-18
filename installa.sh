#!/bin/sh
# Collega plugin e icone a Xournal++ (Flatpak) e prepara il Python con PyMuPDF.
# Si può rilanciare: rifà solo quello che manca.
set -e
QUI=$(cd "$(dirname "$0")" && pwd)
APP=com.github.xournalpp.xournalpp
CONF="$HOME/.var/app/$APP/config/xournalpp"
ICONE="$HOME/.var/app/$APP/data/icons/hicolor/scalable/actions"

if [ ! -x "$QUI/.venv/bin/python" ]; then
  python3 -m venv "$QUI/.venv"
  "$QUI/.venv/bin/pip" install -q pymupdf
fi

mkdir -p "$CONF/plugins" "$ICONE"
for p in "$QUI"/plugins/*/; do
  n=$(basename "$p")
  [ -L "$CONF/plugins/$n" ] || { [ -e "$CONF/plugins/$n" ] && mv "$CONF/plugins/$n" "$CONF/plugins/$n.vecchio"; ln -s "$QUI/plugins/$n" "$CONF/plugins/$n"; }
done
for f in "$QUI"/icone/*.svg; do ln -sf "$f" "$ICONE/$(basename "$f")"; done

# permesso di lanciare gli script Python fuori dal Flatpak
flatpak override --user --talk-name=org.freedesktop.Flatpak "$APP"

echo "Fatto. Riavvia Xournal++ e aggiungi i pulsanti alla barra (vedi README.md)."
