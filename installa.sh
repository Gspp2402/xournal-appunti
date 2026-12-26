#!/bin/sh
# Prepara ciò che serve alla versione modificata di Xournal++ (xournalpp/, ramo personale):
# Python con PyMuPDF e markdown-it-py, tipo di file .xopp, voce del menu.
# Compilare e installare il programma:  cmake --build xournalpp/build -j3 --target install
# Si può rilanciare: rifà solo quello che manca.
set -e
QUI=$(cd "$(dirname "$0")" && pwd)
PREFISSO="$HOME/Programmi/Xournal++"
DATI="${XDG_DATA_HOME:-$HOME/.local/share}"

[ -x "$QUI/.venv/bin/python" ] || python3 -m venv "$QUI/.venv"
"$QUI/.venv/bin/python" -c "import pymupdf, markdown_it" 2>/dev/null ||
  "$QUI/.venv/bin/pip" install -q pymupdf markdown-it-py

# lanciatore usato dalla voce del menu
[ -d "$PREFISSO/bin" ] && ln -sfn "$QUI/xournal-personale.sh" "$PREFISSO/bin/xournalpp-personale"

# tipo di file .xopp/.xoj (lo registrava il Flatpak)
if [ -f "$PREFISSO/share/mime/packages/com.github.xournalpp.xournalpp.xml" ]; then
  mkdir -p "$DATI/mime/packages"
  cp "$PREFISSO/share/mime/packages/com.github.xournalpp.xournalpp.xml" "$DATI/mime/packages/"
  update-mime-database "$DATI/mime"
fi

# controlli: cose che questo script non installa
for p in xelatex pdflatex; do
  command -v "$p" >/dev/null || echo "Manca $p: installa TeX Live (sudo apt install texlive-xetex texlive-latex-extra)."
done
[ -d "$DATI/xournal-personale/fonts" ] ||
  echo "Mancano i caratteri in $DATI/xournal-personale/fonts (DejaVu, Carlito...): vedi docs/NOTE-TECNICHE.md."
[ -f "$DATI/applications/com.github.xournalpp.xournalpp.desktop" ] ||
  echo "Manca la voce del menu: vedi docs/NOTE-TECNICHE.md, sezione \"Versione modificata\"."

echo "Fatto."
