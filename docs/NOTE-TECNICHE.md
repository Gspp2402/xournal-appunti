# Note tecniche

Il contesto che non si ricava leggendo il codice: come funziona dentro, cosa l'utente ha già
scartato, cosa è stato verificato e come provarlo.

## Ambiente

- Xournal++ 1.3.8 Flatpak. Configurazione: `~/.var/app/com.github.xournalpp.xournalpp/config/xournalpp/`
  (`settings.xml`, `toolbar.ini`, `palette.gpl`, `plugins/`). `XDG_DATA_HOME` del Flatpak:
  `~/.var/app/com.github.xournalpp.xournalpp/data` (icone personalizzate lì).
- Il Flatpak ha accesso a tutto il filesystem (`filesystems=host`), ma `/tmp` è privato.
- Font: il Flatpak ha i suoi (Carlito, Liberation, DejaVu…). "Sans" = DejaVu Sans. Controlla i
  font **dentro** il Flatpak: `flatpak run --command=sh com.github.xournalpp.xournalpp -c 'fc-match X'`.
- TeX: incluso nel Flatpak in `/app/tinytex` (pdflatex, xelatex, fontspec, unicode-math,
  `latinmodern-math.otf`; mancano mathastext e mathspec). Si lancia con
  `flatpak run --command=xelatex com.github.xournalpp.xournalpp ...`.
- Python dell'host: `.venv` del repo (Python 3.14 + pymupdf). Per i test Lua usa un venv usa e
  getta nello scratchpad con `lupa` (offre lua54 e lua55); `luaparser` per la sola sintassi.
- Documentazione API Lua: `$(flatpak info --show-location com.github.xournalpp.xournalpp)/files/share/xournalpp/plugins/luapi_application.def.lua`
  (lì ci sono anche i plugin di esempio).

## API Lua: cosa serve sapere

- `app.registerUi{menu?, callback, accelerator?, toolbarId?, iconName?}`; senza `menu` il
  pulsante sta solo nella barra (`Plugin::<toolbarId>` in `toolbar.ini`).
- `app.getStrokes("layer"|"selection")` → tratti con `x`, `y`, `pressure?`, `width`, `color`,
  `lineStyle`, `tool`, `ref`. I tratti nuovi vengono aggiunti in fondo all'elenco.
- Cancellare tratti: `app.clearSelection()`, `app.addToSelection(refs)`, `app.activateAction("delete")`.
- `app.addStrokes{strokes=..., allowUndoRedoAction="grouped"}` (solo pen/highlighter).
  Cancellare e aggiungere restano **due** passi di annullamento: non si riesce a unirli.
- Strumenti: `app.changeActionState("select-tool", app.C.Tool_pen)`, forme con
  `"tool-draw-rectangle"`, `"tool-draw-line"`… a `true`/`false`; colore con `"tool-color"`.
- Livelli: `setCurrentLayer(i, false)`, `activateAction("layer-new-below-current" | "layer-delete")`,
  `setCurrentLayerName`, `setLayerVisibility`.
- `app.changeCurrentPageBackground` accetta solo un tipo: non si può disegnare sullo sfondo.
- Nessun evento di mouse, tastiera o cambio pagina.

## Formato .xopp

XML compresso con gzip. `<page width height>`, `<background type="pdf" domain="absolute"
filename=... pageno="Nll"/>`, `<layer name=...>`, `<stroke tool color="#rrggbbaa" width="w [pressioni]">x y ...</stroke>`,
`<text font size x y color>`, `<teximage text="sorgente" left top right bottom>PDF in base64</teximage>`.
ElementTree scrive i livelli vuoti come `<layer />`.

## Testo con LaTeX inline (`testo_latex.py`)

- L'utente vuole scrivere con lo strumento **T** normale, **non** nel dialogo LaTeX di Xournal++.
- `rendi file.xopp`: ogni `<text>` con `$...$` o un titolo `#` diventa un `<teximage>` nella
  stessa posizione. `modifica file.xopp PAGINA` fa l'inverso. La prima riga del sorgente
  (`% testo-xpp font=... size=... color=...`) conserva carattere, dimensione e colore per il ritorno.
- Compila con XeLaTeX + unicode-math usando **lo stesso carattere del riquadro** (fontspec,
  nomi trovati con `fc-match` dentro il Flatpak; grassetto vero se esiste, altrimenti FakeBold).
  Le lettere delle formule usano il carattere più usato; i simboli restano Latin Modern Math.
  `[latex] carattere = latex` torna a pdflatex + Computer Modern.
- Un solo `xelatex` per tutti i riquadri (`standalone`, `multi=cella`); se fallisce si
  ricompila riquadro per riquadro e quelli con errori restano testo.
- Sintassi: Invio = nuovo paragrafo; riga vuota = spazio; `$$...$$` = formula centrata su una
  riga sua (anche a metà frase o su più righe); `# `..`###### ` = titoli con le proporzioni di
  Jupyter. `<br>` è stato aggiunto e poi **tolto** su richiesta (la riga vuota basta).
- A capo automatico al margine destro `[bordi] destro` (minipage larga quanto lo spazio
  disponibile; poi la pagina è ritagliata sull'inchiostro). Parole di 25+ lettere si possono
  spezzare. Il bordo destro di standalone è 400pt per non tagliare ciò che sporge.
- Dopo l'impaginazione, un riquadro che si sovrappone a un altro viene spostato sotto.
- Limite noto: mentre si scrive con la T, Xournal++ non va a capo (non modificabile da plugin).
- Dopo la ricarica, `attivaLivelloAppunti()` attiva il livello più alto che non sia Bordi,
  altrimenti la T non può modificare il testo.

## Gomma PDF / Spazio PDF (`applica.py`)

- Coprire di bianco non basta: il testo resta nel PDF. Si modifica il PDF vero.
- 1° clic: penna rettangolo magenta `#FF00FE` (Gomma) o linea ciano `#00FEFF` (Spazio);
  2° clic: lo script applica e ripristina lo strumento precedente.
- Gomma: redazione PyMuPDF sul riquadro di ogni tratto magenta (testo, immagini, grafica).
- Spazio: la pagina diventa una Form XObject disegnata a fasce ritagliate e spostate; la
  pagina si allunga verso il basso e gli appunti sotto il taglio scendono. Non copiare le pagine
  una per una: il PDF condivide un grande dizionario di risorse e raddoppierebbe di peso.
- Output: `<nome> - modificato.pdf` accanto all'originale (con `.bak` prima di sovrascrivere);
  `.xopp` riscritto in modo atomico con `.bak`. Prova misurata: 160 pagine in circa 0,5 s.

## Bordi

- Livello "Bordi" **in fondo** (sotto gli appunti), su **una sola pagina** alla volta: il clic
  lo toglie dalla pagina precedente. Sullo sfondo vero non si può disegnare (accettato dall'utente).
- Riconoscimento: ogni tratto ha spessore arrotondato al decimo + `0.0011` ("firma").
  Qualunque tratto nuovo nel livello deve avere la firma, o il livello non viene più riconosciuto.
- Quadretti dentro i margini (0,5 cm, linea più marcata ogni 1 cm), opzioni in `[bordi]`.
- "Esporta senza bordi" nasconde il livello, esporta con `app.export`, lo rimostra.

## Forme (Coseno, Modulazione)

- Devono disegnare **come JupyterDraw** (`~/Documenti/vibeCoding/JupyterDraw`, `lib/drawing.mjs`:
  `createCosinePoints`, `modulatePoints`). La prima versione (curva dentro un rettangolo) è stata scartata.
- Gesto attuale: pulsante → tre tocchi di penna (puntini) → pulsante.
  Coseno: picco, valle, punto sulla perpendicolare (periodo). Modulazione: segnale, finestra,
  zero; il segnale diventa `#d6d6d6`, la finestra `#9e9e9e`.
- `modula()` in Lua dà gli **stessi punti** di `modulatePoints` di JupyterDraw (confronto fatto con node).
- L'utente trova il gesto poco intuitivo e vorrebbe l'anteprima dal vivo come la spline: si
  può fare solo nel codice C++ di Xournal++ (build personale). In attesa di una sua decisione.

## Come testare

- Python: crea un `.xopp` di prova in `~/.cache/<cartella>`, lancia lo script, esporta con
  `flatpak run com.github.xournalpp.xournalpp file.xopp --create-pdf=out.pdf`, guarda il PDF
  con PyMuPDF (`get_pixmap`) e leggi l'immagine. Cancella la cartella alla fine.
- Lua: carica `main.lua` in lupa (lua54 e lua55) con un finto `app` che registra le chiamate;
  per `io.popen` serve un sostituto (lupa non lo offre).
- Non si può cliccare nell'interfaccia di Xournal++: dichiara sempre cosa non è stato provato.
