# Note tecniche

Il contesto che non si ricava leggendo il codice: come funziona dentro, cosa l'utente ha già
scartato, cosa è stato verificato e come provarlo.

## Ambiente

- **Dal 2026-12-20 niente plugin né Flatpak nel progetto** (richiesta dell'utente): si usa solo la
  versione modificata di Xournal++ (sezione "Versione modificata" più sotto). I plugin Lua (AppuntiPDF,
  Bordi, Forme) sono nella storia di git fino al commit `b127e58`; le note sulla loro API e sul
  Flatpak sono state tolte (restano nella storia di questo file).
- Impostazioni: `~/.config/xournalpp/` (`settings.xml`, `toolbar.ini`, `palette.gpl`; `plugins/` vuota).
- Caratteri: copiati dal runtime del Flatpak (`org.gnome.Platform//51`, `share/fonts`: DejaVu, Carlito,
  Caladea, Liberation, Cantarell, TeX Gyre, Noto Emoji…) in `~/.local/share/xournal-personale/fonts`.
  `xournal-personale.sh` scrive `~/.cache/xournal-personale/fonts.conf` (quella cartella + alias
  "Sans"→DejaVu Sans + i caratteri di sistema) e lo passa con `FONTCONFIG_FILE` al programma e
  quindi agli script; `testo_latex.py` lo usa da solo se lanciato a mano. Sull'host senza questo
  "Sans" è Noto Sans e Carlito manca: larghezze e a capo cambierebbero.
- TeX: quello del sistema (`/usr/bin/xelatex`, `pdflatex`; TeX Live). Confronto del 2026-12-20 con il
  TeX del Flatpak su riquadri in Sans e Carlito: stesse misure e **pixel identici**; anche
  `carattere = latex` (pdflatex) funziona.
- Python: `.venv` del repo (Python 3.14 + pymupdf + markdown-it-py).
- Tipo di file `.xopp`: lo registrava il Flatpak; ora `installa.sh` copia
  `~/Programmi/Xournal++/share/mime/packages/com.github.xournalpp.xournalpp.xml` in
  `~/.local/share/mime/packages` (`update-mime-database`).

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
  nomi trovati con `fc-match` con i caratteri di Xournal++; grassetto vero se esiste, altrimenti FakeBold).
  Le lettere delle formule usano il carattere più usato; i simboli restano Latin Modern Math.
  `[latex] carattere = latex` torna a pdflatex + Computer Modern.
- Un solo `xelatex` per tutti i riquadri (`standalone`, `multi=cella`); se fallisce si
  ricompila riquadro per riquadro e quelli con errori restano testo.
- Sintassi: **Invio da solo = spazio** (righe consecutive = un paragrafo, come in Markdown:
  l'utente va a capo mentre scrive con la T solo per vedere il testo, perché lì non c'è a capo
  automatico; prima "Invio = nuovo paragrafo", cambiato su sua richiesta); riga vuota = spazio
  e nuovo paragrafo; due spazi finali = `\newline`; `*` nelle formule = `\cdot` (non dopo `^`); `$$...$$` = formula centrata su una
  riga sua (anche a metà frase o su più righe); `# `..`###### ` = titoli con le proporzioni di
  Jupyter. `<br>` è stato aggiunto e poi **tolto** su richiesta (la riga vuota basta): resta testo.
- Markdown "completo come Jupyter" (richiesta dell'utente). I blocchi li riconosce
  `blocchi_latex` riga per riga (non markdown-it, che unirebbe le righe in un paragrafo):
  elenchi con `\hangindent` (annidati per rientro), caselle, citazioni (minipage con `\vrule`),
  linee, tabelle `tabular`, codice ``` (`\bloccocodice`), titoli setext. Dentro la riga usa
  **markdown-it-py** (`parseInline`, `text_join` disattivato così gli escape `\*` restano
  `text_special`): `$...$` è prima sostituita da segnaposto `\ue000N\ue001` (NON `\x00`:
  CommonMark lo trasforma in U+FFFD), così `_` e `*` nelle formule non diventano corsivo.
  Un `\comando` LaTeX fuori formula passa ancora (text_special di 2 caratteri resta com'è).
- Mancavano nel TeX del Flatpak `ulem` e `soul`: barrato con macro `\barrato` (box + regola, non va a capo).
  `hyperref` non serve (il teximage non è cliccabile).
- Non gestiti: blocchi di codice rientrati di 4 spazi (il rientro serve agli elenchi), note a
  piè di pagina, a capo dentro una cella di tabella.
- `ha_formule`: un riquadro si impagina se ha formule o un qualunque costrutto Markdown;
  il testo semplice resta testo. Nota: anche `2*3*4` è corsivo per CommonMark.
- XeLaTeX: `unicode-math` con `mathbf=sym` (prima `\mathbf{\theta}` era vuoto e `\mathbf{y}`
  usciva in Latin Modern con grazie); le lettere in grassetto/grassetto corsivo delle formule
  vengono dal grassetto del carattere del riquadro (`range=bfup/...`, `bfit/...`). La famiglia del
  testo ha `ItalicFont`/`BoldItalicFont` espliciti (finti con FakeSlant se il carattere non li ha).
- A capo automatico al margine destro `[bordi] destro` (minipage larga quanto lo spazio
  disponibile; poi la pagina è ritagliata sull'inchiostro). Parole di 25+ lettere si possono
  spezzare. Il bordo destro di standalone è 400pt per non tagliare ciò che sporge.
- Dopo l'impaginazione, un riquadro che si sovrappone a un altro viene spostato sotto.
- `testo_latex.py rendi|modifica FILE` (riscrivono il `.xopp`) erano usati dal plugin; i pulsanti
  nativi non ci sono più (restano per l'uso a mano). Il C++ usa solo `riquadro`.

## Gomma PDF / Sposta PDF (`applica.py`)

- **Dal 2026-12-20 nella versione modificata i pulsanti sono nel C++** (`control/SegniPdf.{h,cpp}`,
  azioni `gomma-pdf`/`sposta-pdf`, pulsanti `GOMMA_PDF`/`SPOSTA_PDF` senza `Plugin::`). I segni
  restano tratti magenta/arancioni veri (Ctrl+Z vale prima di applicare; `applica.py` invariato). Entrando si salvano strumento, colore e tipo di disegno della penna
  (`Tool&` della penna, non quello attivo: il plugin lasciava la penna magenta) e si ripristinano
  uscendo; scegliere un altro strumento esce senza applicare. Applicare: `Control::save` →
  `g_subprocess` asincrono di `.venv/bin/python applica.py` (stdout+stderr) con la finestra
  bloccata (`gtk_widget_set_sensitive`, così niente va perso) → `openFileWithoutSavingTheCurrentDocument`
  sulla stessa pagina. Nessun segno: niente (in silenzio). Anteprima: `DocumentView` (solo schermo)
  copre di bianco il riquadro dei tratti magenta, prima delle guide e degli appunti.
  Test `SegniPdfTest.cpp`; provato sullo schermo virtuale con un PDF di prova (rettangolo, Ctrl+Z/Y,
  applica: testo tolto; tratto dopo la
  riapertura; uscita cambiando strumento). Trappola delle prove: la penna dell'utente è salvata in
  modalità Modulazione, quindi un tratto a mano non disegna finché non la si spegne.

- **Correzioni del 2026-12-21** (segnalate dall'utente in `bug.txt`):
  - *Pagina duplicata*: Xournal++ (e `doc.select`) fa puntare le due pagine allo **stesso oggetto** del
    PDF, anche quando nel PDF hanno numeri diversi. `applica.py` conta gli usi per `page_xref` e, se una
    pagina con segni è condivisa, lavora su una copia (`fullcopy_page`); le gemelle non cambiano (provato
    con testo, immagini, linee e pagine già allungate). Non c'è più l'errore "compare due volte".
  - *Ritorno a pagina 1*: `fileLoaded` ignora la pagina richiesta se il file non ha ancora metadati su disco
    (li scrive `Control::close`, che qui non passa). `SegniPdf::riapri` li scrive prima di riaprire e poi,
    con un idle a priorità bassa, rimette lo stesso punto della pagina nella finestra.
  - *Cambio strumento*: Gomma/Sposta finiscono senza applicare anche scegliendo cose che restano sulla penna
    (stile di linea, che nella barra dell'utente fa da "penna", colore, forma): `SegniPdf::sceltaUtente`,
    chiamata dalle azioni in `ActionProperties.h`. La Modulazione finisce al cambio di strumento della barra o
    scegliendo uno stile di linea (`Control::lasciaModulazione`), non cambiando colore o spessore, né all'avvio;
    il Coseno resta com'era. Conta lo strumento della **barra**: l'estremità gomma della penna e i pulsanti
    del mouse non fanno più uscire da Gomma/Sposta.
- Coprire di bianco non basta: il testo resta nel PDF. Si modifica il PDF vero.
- 1° clic: penna rettangolo magenta `#FF00FE` (Gomma) o arancione `#FF7F01` (Sposta);
  2° clic: lo script applica e ripristina lo strumento precedente.
- Gomma: redazione PyMuPDF sul riquadro di ogni tratto magenta (testo, immagini, grafica).
- **Spazio PDF tolto il 2026-12-21** ("è inutile", dopo Sposta PDF): non riproporlo. Apriva o toglieva una fascia
  della pagina ridisegnandola a pezzi (`/Fx`). Le pagine già modificate così restano com'erano: altezza cambiata e
  testo doppio per poppler (che non rispetta i ritagli: per questo Sposta usa `_togli_testo`).
- **Sposta PDF** (2026-12-21, chiesto dall'utente; `SPOSTA_PDF`, azione `sposta-pdf`, arancione `#FF7F01`):
  rettangolo attorno al pezzo, poi lo si trascina; più pezzi insieme; 2° clic applica. **Trascinamento dal vivo** (chiesto
  dall'utente, "come la selezione"): `SegniPdf::premi/muovi/posa`, chiamate da `XojPageView` prima degli strumenti di
  disegno (`PenInputHandler` non ferma il puntatore al bordo); l'immagine del pezzo (PDF + appunti contenuti) la disegna
  `SegniPdf::disegna` da `gtk_xournal_draw`; vicino al bordo della finestra le pagine scorrono (`scorri`). Posando si aggiunge
  una linea dal centro del rettangolo al centro del pezzo; riprendendo il pezzo se ne aggiunge un'altra e **vale l'ultima**
  (così Ctrl+Z torna alla posizione prima). Le linee e i rettangoli già spostati non si vedono: si vede il pezzo al
  posto nuovo con il contorno tratteggiato (`DocumentView`, anche per gli appunti che vanno con lui).
  Abbinamento rettangolo-linea scritto due volte, da tenere uguale:
  `SegniPdf::spostamenti` (anteprima in `DocumentView`) e `abbina_spostamenti` (`applica.py`). Un segno
  arancione ridisegna tutta la pagina (`XojPageView::elementChanged`). Rettangolo senza linea o linea fuori: errore,
  non si applica niente. Il pezzo resta dentro la pagina di arrivo; quello che c'è a destinazione resta sotto; gli appunti
  tutti dentro il rettangolo si spostano con lui (anche nell'anteprima). Dei riquadri di testo si guarda solo l'angolo in alto
  a sinistra. Ordine sulla pagina: prima Gomma, poi Sposta.
  **Su un'altra pagina** (2026-12-21, chiesto dall'utente): la linea del segno esce dal bordo e continua nella pagina
  dopo (sotto) o prima (sopra) come se fossero attaccate, così non dipende da ingrandimento e disposizione; la
  scrive `SegniPdf::posa`, la leggono `paginaDiArrivo` e `abbina_spostamenti`. Arrivo su una pagina bianca di Xournal++: diventa pagina PDF; a righe/colorata: errore.
  `sposta_tra`: il testo si toglie davvero dal fondo e da ogni pezzo con strisce sottili a metà parola
  (`_togli_testo`), il resto è ritagliato; così anche poppler trova la parola una volta sola (salvo quelle a
  cavallo del bordo). Provato: PDF finto (pagina duplicata, fuori pagina, errori), copia della dispensa
  (17 KB in più), schermo virtuale (gesto, anteprima, Ctrl+Z/Ripeti prima e dopo, cambio strumento).
- Output: `<nome> - modificato.pdf` accanto all'originale (con `.bak` prima di sovrascrivere);
  `.xopp` riscritto in modo atomico con `.bak`. Prova misurata: 160 pagine in circa 0,5 s.
- **Annullare l'applicazione con Ctrl+Z** (2026-12-21, scelto dall'utente): finiti i passi normali, Ctrl+Z rimette
  `.xopp` e PDF modificato com'erano prima e Ripeti li riapplica (`SegniPdf::annulla`/`ripeti`, chiamate dalle
  azioni UNDO/REDO; `Passo` = un'applicazione). Lo stato di prima torna **senza i segni** (altrimenti
  l'anteprima lo mostrerebbe ancora cancellato): lo scrive `applica.py FILE COPIA`. Copie in
  `~/.cache/xournal-personale/annulla/<pid>`: il PDF è un hard link (non occupa spazio, perché il PDF è sempre
  sostituito e mai riscritto sul posto: mantenerlo così). Massimo 20 passi.
  Valgono solo finché il documento resta aperto (`documentoChiuso`): riaprendo il file potrebbe avere altri
  appunti. Dopo la chiusura restano i `.bak` dell'ultimo passo (anche `testo_latex.py` a mano sovrascrive
  `<file>.xopp.bak`). Se tornando indietro sparirebbero appunti (scritti tra due applicazioni, `impronta`, o
  appena annullati) chiede conferma. Provato sullo schermo virtuale: due passi avanti e indietro, conferma,
  Esc, tratto nuovo dopo un'annullata, nuova applicazione, pulizia alla chiusura.
- Il testo del PDF (anche lo strato OCR di una scansione) resta testo: la Gomma lo toglie
  solo dentro il riquadro, Sposta lo porta con sé senza duplicarlo (verificato
  con PyMuPDF e poppler su una finta scansione con testo invisibile). Non verificato: che i teximage
  impaginati restino testo selezionabile nel PDF esportato da Xournal++.

## Bordi

- **Dal 2026-12-20 nella versione modificata i Bordi sono nel C++** (`xournalpp/src/core/control/Bordi.{h,cpp}`):
  guide e quadretti disegnati da `DocumentView` tra lo sfondo e i livelli **solo per lo schermo**
  (`setBordi(true)` lo fa solo `RenderJob`; esportazione, stampa, anteprime e salvataggio non li hanno),
  su **tutte le pagine**. Non sono più elementi del documento: niente livello, niente firma sullo spessore,
  niente "Esporta senza bordi" (al suo posto nella barra c'è `SAVEPDF`).
- Azioni `bordi` (stato, Ctrl+Alt+B), `bordi-meno`, `bordi-piu`; pulsanti `BORDI`, `BORDI_MENO`, `BORDI_PIU`
  con le icone del repo. Lo stato è `mostra = si/no` in `[bordi]` di `personale.ini` (scritto dal C++
  cambiando solo quella riga, `bordi::conValore`); il file è riletto quando cambia (mtime).
- `BordiGrid::fromPage` (aggancio della T, incolla, selezioni spostate) prende i margini da lì.
- All'apertura `LoadHandler` toglie i vecchi livelli "Bordi" del plugin (nome "Bordi" e solo tratti con
  lo spessore firmato; un livello con appunti veri resta). Nei file dell'utente non ce n'erano.
- Test: `BordiTest.cpp`, `BordiGrid.testFromPage`. Provato nell'interfaccia (schermo virtuale): vecchio
  livello tolto, Ctrl+Alt+B, guide sulle due pagine, Bordi + (2,5 cm in personale.ini), T agganciata
  alla riga, PDF esportato senza guide. Non provato: penna Wacom, Bordi − fino a 0.
## Forme (Coseno, Modulazione)

- Devono disegnare **come JupyterDraw** (`~/Documenti/vibeCoding/JupyterDraw`, `lib/drawing.mjs`:
  `createCosinePoints`, `modulatePoints`). Il vecchio plugin Lua (cancellato il 2026-12-20, nella
  storia di git) dava gli stessi punti; ora è tutto nel C++ (sezione "Coseno e Modulazione nel C++").

## Come testare

- Python: crea un `.xopp` di prova in `~/.cache/<cartella>`, lancia lo script, esporta con
  `XOURNAL_PERSONALE_DIR=<repo> ~/Programmi/Xournal++/bin/xournalpp file.xopp --create-pdf=out.pdf`,
  guarda il PDF con PyMuPDF (`get_pixmap`) e leggi l'immagine. Cancella la cartella alla fine.
- Interfaccia: schermo virtuale (sezione "Provare l'interfaccia della versione modificata da qui");
  dichiara sempre cosa non è stato provato.

## Versione modificata di Xournal++ (C++)

- Decisione del 2026-12-19: modificare Xournal++ per scrivere Markdown + LaTeX sulla pagina
  "come in Obsidian". Dal 2026-12-20 è l'unico Xournal++ del progetto.
- Sorgente in `xournalpp/` (escluso da `.gitignore`, repo git a sé), ramo `personale` da `v1.3.8`.
  Commit lì, autore già configurato; non fare push.
- Compilare: `cmake --build xournalpp/build -j3 && cmake --build xournalpp/build --target install`
  (RelWithDebInfo, `ENABLE_CPPTRACE=OFF`; `-j3` perché il PC ha 6 GB di RAM; prima volta ~5 min).
  Test: `cmake --build xournalpp/build-test -j3 --target test-units` poi `build-test/test/test-units`.
- **Installata** (dal 2026-12-20, richiesta dell'utente) in `~/Programmi/Xournal++`
  (`CMAKE_INSTALL_PREFIX` della build: l'install va lì). È il Xournal++ del PC: la voce del menu
  `~/.local/share/applications/com.github.xournalpp.xournalpp.desktop` (stesso nome della voce del
  vecchio Flatpak, che nascondeva; apre anche `.xopp`/`.xoj`); `Exec` =
  `~/Programmi/Xournal++/bin/xournalpp-personale` = symlink a `xournal-personale.sh` (lo rifà `installa.sh`).
- Avvio: `./xournal-personale.sh` (caratteri, icone, `XOURNAL_PERSONALE_DIR`; vedi "Ambiente").
  Impostazioni in `~/.config/xournalpp` (copiate a suo tempo dal Flatpak).
- Plugin: **nessuno**; tutti i pulsanti sono nel C++. Le icone le rende visibili `xournal-personale.sh`
  (XDG_DATA_DIRS con symlink in `~/.cache/xournal-personale/dati`).

### A capo automatico del testo

- Riquadri nuovi: `<text ... wrap="LARGHEZZA">`, larghezza = pagina − x − `textWrapMarginRight`
  (impostazione in `settings.xml`, punti, 2 cm; negativa = disattivato). I testi senza `wrap`
  non cambiano. La 1.3.8 ignora l'attributo e, se salva, lo perde.
- Copia e incolla: la larghezza va in un oggetto `TextWrap` in fondo agli appunti (non dentro
  `Text::serialize`, altrimenti la 1.3.8 non riesce a incollare).
- Motore per il Markdown sulla pagina: scelto XeLaTeX (≈1,3 s a riquadro col Flatpak, 0,9–1,2 s
  con il TeX dell'host, ora usato), non MicroTeX: file leggibili dalla 1.3.8 (teximage), Markdown completo,
  preambolo e caratteri dell'utente. Quando si farà: `testo_latex.py` deve usare e conservare `wrap`.

### Riquadri Markdown impaginati in automatico

- **Tolti il 2026-12-21** T personale, Impagina e Riporta a testo (Ctrl+Alt+P/R/M, `control/TestoPersonale`):
  doppioni della T, non riproporli. Per molti testi insieme resta `testo_latex.py rendi` a mano.
- Uscendo dal programma con Gomma/Sposta attivi, `Control::saveSettings` rimette prima la penna.
- `TextEditor::finalizeEdition` → `MarkdownRenderer::renderAsync` (`src/core/control/tools/`):
  GSubprocess `.venv/bin/python testo_latex.py riquadro FONT SIZE COLORE LARGHEZZA OUT.pdf` con il
  testo su stdin; stampa `SCOSTAMENTO LARGHEZZA ALTEZZA` oppure `NIENTE` (niente Markdown).
  Il testo diventa TexImage con sorgente `% testo-xpp font=… size=… color=… wrap=…`
  (`wrap=` è nuovo, `testo_latex.py modifica` lo ignora). Annulla: TextBoxUndoAction.
  Attivo solo con `XOURNAL_PERSONALE_DIR` (impostata da `xournal-personale.sh`).
- Clic con la T su quel TexImage: `MarkdownRenderer::textFromTexImage` lo riporta testo (un
  passo di annullamento in più). Errori LaTeX: il riquadro resta testo, messaggio solo nel terminale.
- Provato nell'interfaccia il 2026-12-20 (schermo virtuale, vedi sotto): impaginazione all'uscita,
  clic con la T per tornare testo nello stesso punto, frazioni alte sulle righe.

### Righe su cui scrivere (PDF e Bordi)

- Il riquadro **nuovo** della T si aggancia a righe fisse (`TextEditor::snapToPdfLines`, poi
  `snapToBordi`; calcoli puri in `control/tools/PdfLineGrid.{h,cpp}`, testati in `TextWrapTest.cpp`).
- **Bordi attivi** (`mostra = si`): i margini si leggono da `[bordi]` di `personale.ini` (prima: dalle
  guide del livello "Bordi"). Righe alte quanto una riga vuota del carattere scelto
  (`Text::getElementHeight`, es. Sans 9 = 12 pt), dal margine in alto; non coincidono con i quadretti
  (scelta dell'utente). Clic fuori dai margini → riga e margine più vicini. Vale sulle pagine
  senza testo PDF o fuori dalla sua colonna.
- **Pagina PDF con testo** (dal 2026-12-21 anche con i Bordi attivi, su richiesta: prima vincevano i
  Bordi e la T restava col carattere della barra; con i Bordi va a capo al loro margine destro): solo se il clic è nella colonna del testo; prende carattere e dimensione
  del corpo del PDF (`XojPdfPage::getTextLines`, poppler) e prosegue le righe del paragrafo sopra.
  Il riquadro prende anche l'**interlinea del PDF** (`Text::linePitch`, attributo `pitch` nel .xopp,
  oggetto `TextPitch` negli appunti, `pitch=` nell'intestazione dei riquadri impaginati; applicata con
  `pango_layout_set_line_spacing`): l'altezza naturale di Carlito 10 è 11,04 pt, le righe della
  dispensa 12,2. La prima linea di base va su quella del PDF: poppler-glib dà solo il rettangolo della
  riga, quindi `XojPdfPage::findBaseline` disegna la riga ×8 e prende l'ultima riga di pixel con
  almeno il 40% dell'inchiostro massimo (mediana su 5 righe del corpo; senza: 0,25 × dimensione).
  Verificato nell'interfaccia sulla dispensa: linee di base uguali al PDF (esportando con
  `--create-pdf` e leggendo le posizioni con PyMuPDF).
- **Impaginazione**: `testo_latex.py riquadro … PASSO` (7° argomento, in **bp**, non pt: 72 vs
  72,27). Il testo si impagina in una scatola con `\offinterlineskip`, poi `\rggriglia` riprende le
  righe dal basso (`\lastbox`, `\lastnodetype` di e-TeX) e arrotonda altezza (0,7 P) e profondità
  (0,3 P) di ciascuna a righe intere: una riga con `\dfrac` o `$$…$$` occupa 2–3 righe intere, conta
  la formula più alta della riga, il testo dopo resta sulla griglia. Spazi verticali arrotondati alla
  riga più vicina; riga vuota = `\vspace{\rgP}`. (Provati e scartati: `\lineskiplimit=-\maxdimen`
  → le formule alte si sovrappongono; `\vadjust pre` per formula → spazi doppi con due formule
  sulla stessa riga.) Risponde con la 4ª cifra = BORDO + 0,7 P (prima linea di base); il C++
  allinea l'immagine lì e scrive `dy=` nell'intestazione per rimettere il testo dov'era.
- `\newenvironment{cella}` finisce con `\ignorespaces`: prima lo spazio dopo `\begin{cella}{…}`
  finiva nel riquadro (standalone lo mette in una scatola orizzontale) e il testo partiva 3 pt a destra.
- Con i Bordi si agganciano anche il testo incollato (`Control::clipboardPaste`,
  `clipboardPasteXournal`) e le selezioni spostate a mano (`EditSelection::snapToBordiRows` al
  rilascio): conta il testo più in alto della selezione; non si agganciano selezioni ingrandite o
  ruotate né gli spostamenti con le frecce. Durante la selezione gli elementi hanno ancora le
  coordinate di partenza (e se c'è un testo con `pitch`, cioè sulle righe del PDF, non si aggancia): posizione attuale = elemento + (x selezione − originalBounds.x).
- Non agganciati: titoli/elenchi/tabelle Markdown (hanno spaziature loro); le righe consecutive di
  Markdown diventano un solo paragrafo.

### Evidenziatore: sempre sotto, e per le formule

- **Sempre sotto**: `LayerView::ordinati` cambia solo l'ordine di *disegno* (schermo, anteprime, esportazione),
  non quello salvato: prima i tratti dell'evidenziatore, poi il resto, così vale anche per i file vecchi.
  Le immagini fanno da barriera: l'evidenziatore resta sopra quelle inserite prima di lui (se no sparirebbe).
  Vale dentro un livello. `PageView::elementChanged` ridisegna sempre dopo un tratto dell'evidenziatore,
  che dal vivo è disegnato sopra.
- **Per le formule** (`EVIDENZIA_FORMULA`, azione `evidenzia-formula`, `control/tools/EvidenziaFormula`):
  è l'evidenziatore con `DRAWING_TYPE_FORMULA`; quando si spegne o si cambia strumento torna la forma di prima
  (`Control::lasciaModulazione`), e nelle impostazioni non viene mai salvato. La pagina (PDF, immagine di
  sfondo, appunti senza evidenziatore) è disegnata a 3 px per punto e si cerca l'inchiostro:
  clic = parte dal pezzo più vicino e si allarga finché trova altro a meno di 12 pt in orizzontale e 5 in
  verticale (il numero dell'equazione resta fuori); clic su una riga con il carattere del testo = solo la
  parola; trascinamento = il rettangolo resta com'è disegnato (stringerlo sul contenuto non è piaciuto
  all'utente: non riproporlo); clic a vuoto = nulla.
  Il risultato è un rettangolo pieno dell'evidenziatore (`fill` 120), un solo passo di annullamento.
- **Per il testo** (`EVIDENZIA_TESTO`, `DRAWING_TYPE_TEXT_LINE`): linea retta di `RulerHandler`, spessore e
  colore suoi; quasi orizzontale si raddrizza (aggancio rotazione delle impostazioni). I due
  evidenziatori con pulsante proprio passano da `isEvidenziatoreSpeciale` e `Control::evidenziatoreSpeciale`.
- **Colore e spessore propri** (normale, formule, testo): `Control::cambiaEvidenziatore` è l'unico punto in cui cambia la
  forma dell'evidenziatore, e scambia anche colore e spessore (`evidenziatori`). Tra un avvio e l'altro stanno in
  `settings.xml`, `evidenziatori`.
- Icone `-symbolic`: solo forme piene; GTK ignora contorni (`stroke`) e maschere. Quelle dei due evidenziatori sono
  `xopp-tool-highlighter` convertita in forme piene, con la lettera nell'angolo e lo stesso grigio (`!important`).
- Il filtro dei tocchi brevi (`strokeFilter*`, nelle impostazioni dell'utente 150 ms) scartava i clic veloci:
  `PenInputHandler::isCurrentTapSelection` lo salta per questo strumento.

### Coseno e Modulazione nel C++

- Due tipi di disegno della penna (anche evidenziatore), come la spline: `DRAWING_TYPE_COSINE`,
  `DRAWING_TYPE_MODULATION` (nomi `cosine`/`modulation` nelle impostazioni), azioni
  `tool-draw-cosine`/`tool-draw-modulation`, pulsanti `DRAW_COSINE`/`DRAW_MODULATION` con le icone
  `xpp-coseno-symbolic`/`xpp-modulazione-symbolic` del repo. `isMultiClickDrawingType` (ToolEnums.h)
  sostituisce i vecchi controlli `== DRAWING_TYPE_SPLINE` (PageView, Control, ToolHandler).
- Calcoli in `control/tools/Forme.{h,cpp}` (stessi punti del plugin Lua: `test/unit_tests/control/FormeTest.cpp`,
  valori attesi presi dal plugin con lupa); gesto in `FormeHandler`, anteprima in `view/overlays/FormeToolView`.
- Gesto: i punti si fissano **al rilascio** (trascinando si vede dove cadrà). Coseno: picco, valle,
  poi il coseno segue il puntatore e il 3° clic fissa il periodo. Modulazione: clic sul segnale e sulla
  finestra (evidenziate in blu, solo curve del livello attivo, tolleranza 10 px), poi il prodotto segue il
  puntatore e il 3° clic fissa lo zero (linea tratteggiata rossa se il prodotto non si può fare).
  Esc annulla, Backspace toglie l'ultimo punto/curva; cambiare strumento o pagina annulla.
- **Normalizzazione** (problema segnalato dall'utente: triangolo alto quanto l'onda con il vertice su
  una cresta, ma la cresta del prodotto restava sotto il vertice). Il segnale è diviso per la sua
  distanza massima dallo zero: con lo zero cliccato un po' più vicino alle creste, la più lontana è
  una valle e le creste non arrivano a 1 (3 pt fuori asse → 5 pt sotto il vertice). Correzioni:
  lo zero si **aggancia all'asse del segnale** (metà tra punto più alto e più basso) entro 10 px, e
  `modula` campiona anche i **vertici** delle due curve oltre al passo fisso (prima il vertice poteva
  cadere tra due campioni). Per questo il C++ ha qualche punto in più del vecchio plugin Lua. Test: `Forme.crestaSulVerticeDellaFinestra`; nell'interfaccia cresta = vertice esatti.
- Modulazione = **un solo passo di annullamento** (GroupUndoAction: ColorUndoAction + InsertUndoAction),
  i colori delle curve di partenza cambiano senza ricrearle.
- I pulsanti valgono per penna ed evidenziatore (come la spline): con un altro strumento sono spenti,
  quindi prima si sceglie la penna (il plugin invece la sceglieva da solo).
- **Filtro dei tocchi** (`strokeFilterEnabled`, attivo nelle impostazioni dell'utente): un clic breve
  arriva come `onSequenceCancelEvent` + `onTapEvent` (PenInputHandler). Per questo FormeHandler non
  annulla nulla alla sequenza annullata e fissa i punti al rilascio (il tocco passa da press + release).
- Nella versione modificata `toolbar.ini` usa `DRAW_MODULATION,DRAW_COSINE` al posto dei `Plugin::…`
  (backup `toolbar.ini.bak-forme`); il plugin è stato poi cancellato del tutto.
- Provato nell'interfaccia il 2026-12-20 (schermo virtuale): anteprima del coseno con le linee di
  costruzione, modulazione con curve evidenziate e linea dello zero, colori e punti nel `.xopp` salvato,
  un Ctrl+Z per forma, Esc. Non provato: penna Wacom, Backspace, evidenziatore, zoom diversi da 100%.

### Colori della barra modificabili

- `control/ColoriBarra` (2026-12-21): clic destro o pressione lunga su un colore → solo Cambia ed
  Elimina; si aggiunge con `COLORE_PIU`, pallino vuoto con il + (azione `aggiungi-colore`), che mette il
  colore nuovo subito prima di sé (scelta dell'utente, 2026-12-22: niente "Aggiungi" nel menu). Collegato in `ToolMenuHandler::load`.
- Tavolozza: `Control::modificaTavolozza` la salva in `~/.config/xournalpp/palettes/personale.gpl`
  (creata alla prima modifica, poi in `settings.xml` → `colorPalette`). Quella di serie non si tocca. I colori
  nuovi vanno in fondo: gli indici `COLOR(n)` già in `toolbar.ini` non cambiano. "Elimina" leva solo il
  pulsante, il colore resta in Personalizza. Il vecchio `~/.config/xournalpp/palette.gpl` non è usato.
- La barra si salva con `ToolbarModel::save` (ordine conservato); se è predefinita si passa a una copia.
- Dopo ogni modifica `reloadToolbars()`, anche alla chiusura di Personalizza (i pulsanti trascinati non
  avrebbero il menu). `ToolPageSpinner` ricorda i valori, se no dopo il ridisegno segnava pagina 0.
- I due colori dei segni di Gomma/Sposta PDF non si possono scegliere: diventano quello accanto.

### Provare l'interfaccia della versione modificata da qui

Va provata la versione **installata** (`cmake --build xournalpp/build --target install`): il binario
in `xournalpp/build/` non trova `ui/toolbar.ini` e apre dialoghi d'errore nascosti sotto la finestra
che bloccano ogni clic. Si può: `Xvfb :99` (schermo virtuale), poi `DISPLAY=:99 GDK_BACKEND=x11 XDG_CONFIG_HOME=<copia di
~/.config> ./xournal-personale.sh` (config copiata: non tocca quella dell'utente).
**Non usare `dbus-run-session`**: avvia un secondo `xdg-document-portal` che, chiudendosi, smonta
`/run/user/1000/doc` e poi nessun Flatpak parte più ("bwrap: Can't find source path
/run/user/1000/doc/by-app/…"); si ripara con `systemctl --user restart xdg-document-portal.service`.
Senza D-Bus a parte, controllare prima che l'utente non abbia la versione modificata aperta. Mouse e tastiera con `xdotool`
(trascinamenti a passi: `mousedown`, più `mousemove`, `mouseup`), screenshot con
`import -window root`. Per le coordinate esatte salvare (Ctrl+S; nel dialogo scrivere il percorso
lentamente, `--delay 120`, se no il completamento mangia lettere) e leggere il `.xopp`. Appunti:
un piccolo script Python GTK su `:99` che fa `Gtk.Clipboard.set_text`. Chiudere poi solo i
processi avviati (per PID). Impostare anche `XDG_STATE_HOME` su una cartella di prova (lì stanno i metadati
con l'ultima pagina letta: ne restano solo 20, le prove cancellerebbero quelli dell'utente) e
`XOURNAL_PERSONALE_BIN` per usare un binario installato altrove con `cmake --install --prefix`.

## Stato al 2026-12-22 e cose aperte

- **Fatto** (ramo `personale`, 33 commit da `v1.3.8`, solo locali): a capo automatico; Markdown
  impaginato all'uscita e clic per tornare testo; righe del PDF (carattere, interlinea, linea di
  base); righe fisse con i Bordi (riquadro nuovo, spostato, incollato); righe intere per le formule
  alte. Versione installata in `~/Programmi/Xournal++` come Xournal++ del PC. Coseno e Modulazione nativi con
  anteprima dal vivo; Bordi, Gomma/Sposta PDF nativi (nessun plugin).
- **Menu di GNOME**: la voce sostituita si vede solo dopo essere usciti e rientrati nella sessione
  (Wayland: la shell tiene in memoria la voce del Flatpak, il registro lo mostra avviare ancora il
  Flatpak). Proposta all'utente in alternativa una voce separata "Xournal++ (personale)":
  nessuna risposta ancora.
- **Repo esterno**: chiedere prima di fare commit (non fare push senza richiesta).
- **Proposte all'utente, senza risposta**: righe consecutive del Markdown tenute separate come in
  Obsidian (ora diventano un solo paragrafo all'impaginazione); riquadro spostato verso destra con i
  Bordi che si restringe al margine destro.
- **Migliorie proposte il 2026-12-21 per Gomma/Sposta PDF, senza risposta**: avviso quando si esce con segni
  non applicati (oggi restano: sullo schermo il PDF sembra cancellato ma non lo è, e la prossima
  applicazione li include);
  Gomma agganciata a parole/righe. (L'annullamento a più passi è stato fatto.)
- **Limiti noti**: elenchi e citazioni Markdown hanno l'interlinea interna di LaTeX (il blocco cade
  sulla griglia, le righe dentro no); una formula alta nella prima riga fa scendere la riga, e su un
  PDF può avvicinarsi al testo sotto; l'incolla va al centro della vista (comportamento di Xournal++).
- **Non provato**: penna Wacom; PDF diversi da quella usata per le prove (due colonne, dimensioni miste);
  Bordi −/+ con le righe; Gomma PDF e Sposta PDF su un PDF vero lungo.

