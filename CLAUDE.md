# xournal-appunti

Strumenti personali per prendere appunti su PDF con una **versione modificata di Xournal++ 1.3.8**
(`xournalpp/`, ramo `personale`, installata in `~/Programmi/Xournal++`, avviata da
`xournal-personale.sh`). Dal 2026-12-20 non ci sono più plugin Lua: tutto è nel C++ del fork,
più due script Python. L'utente scrive in italiano: rispondi in italiano, codice, commenti e
messaggi all'utente in italiano. Pubblicato su GitHub il 2026-12-26: `Gspp2402/xournal-appunti` (questo repo, istantanea senza storia)
e `Gspp2402/xournalpp` (fork, ramo `personale`). Push solo se richiesto.
Dettagli tecnici, decisioni già prese e come testare: `docs/NOTE-TECNICHE.md` (leggilo prima di
modificare qualcosa di non banale).

## Cosa c'è

| Parte | File | Pulsanti (toolbarId) |
|---|---|---|
| Testo con LaTeX inline | `testo_latex.py` + C++ (`control/tools/MarkdownRenderer`) | nessuno: strumento T |
| Gomma PDF / Sposta PDF | `applica.py` + C++ (`control/SegniPdf`) | `GOMMA_PDF`, `SPOSTA_PDF` |
| Guide di margine + quadretti | C++ (`control/Bordi`) | `BORDI` (Ctrl+Alt+B), `BORDI_MENO`, `BORDI_PIU` |
| Colori della barra modificabili (clic destro) | C++ (`control/ColoriBarra`) | `COLOR(n)`, `COLORE_PIU` (+) |
| Evidenziatori per formule e testo (e evidenziatore sempre sotto) | C++ (`control/tools/EvidenziaFormula`, `view/LayerView`) | `EVIDENZIA_FORMULA`, `EVIDENZIA_TESTO` |
| Coseno e Modulazione (come JupyterDraw) | C++ (`control/tools/Forme*`) | `DRAW_COSINE`, `DRAW_MODULATION` |

- `personale.ini`: impostazioni dell'utente, sezioni `[bordi]`, `[latex]`; letto dal C++
  (`bordi::attuali`, riletto quando cambia) e dagli script.
- `latex/preambolo_personale.tex`: comandi e pacchetti dell'utente aggiunti al preambolo.
  `latex/testo_inline.tex`: modello per il dialogo LaTeX nativo (impostato in `settings.xml`).
- `icone/`: SVG `xpp-*-symbolic.svg` (le rende visibili `xournal-personale.sh`).
- `installa.sh`: crea `.venv` (PyMuPDF, markdown-it-py), registra il tipo `.xopp`, controlla TeX e caratteri.

## Come è collegato

- Il C++ trova il repo con `XOURNAL_PERSONALE_DIR` (impostata da `xournal-personale.sh`) e lancia
  `.venv/bin/python testo_latex.py|applica.py` con `g_subprocess`.
- `testo_latex.py` usa xelatex/pdflatex **del sistema** e i caratteri copiati dal vecchio Flatpak in
  `~/.local/share/xournal-personale/fonts` (fontconfig solo per questo programma, `fonts.conf` scritto
  dal lanciatore): così le larghezze del testo restano quelle di prima.
- Impostazioni del programma in `~/.config/xournalpp`; i pulsanti sono nella riga `toolbarTop1` di
  `toolbar.ini` (l'utente la riordina a mano: aggiungi voci, non riscriverla). Backup prima di toccarla.
- Compilare e installare: `cmake --build xournalpp/build -j3 --target install` (6 GB di RAM: `-j3`).
  Prima di installare controlla che l'utente non abbia Xournal++ aperto (`pgrep -af Programmi/Xournal`).
  Commit nel fork: push solo su richiesta, mai su `origin`.

## Regole pratiche

- Per prove usa cartelle sotto `~/.cache/` e cancellale dopo.
- Non lasciare file di prova nel progetto (`.gitignore` esclude `.xopp`, PDF, `.bak`, `.venv`);
  `test-units` lascia `xournalpp/non-existing-file-path`: cancellalo.
- Commit con autore `Gspp2402 <38716991+Gspp2402@users.noreply.github.com>` (già nel config locale).
  Nel repo esterno chiedi prima di fare commit.
- L'interfaccia si può provare da qui su uno schermo virtuale (Xvfb + xdotool, config copiata,
  binario installato con `cmake --install --prefix`): procedura e trappole in `docs/NOTE-TECNICHE.md`,
  "Provare l'interfaccia della versione modificata da qui". Mai `dbus-run-session`; chiudere con
  Ctrl+Q, non `kill`. Di' sempre all'utente cosa è stato provato e cosa no (penna Wacom: mai).
- Stato del lavoro e cose rimaste aperte: fine di `docs/NOTE-TECNICHE.md`.
