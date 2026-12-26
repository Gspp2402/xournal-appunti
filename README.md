# Appunti su PDF con Xournal++

Versione modificata, **non ufficiale**, di [Xournal++](https://github.com/xournalpp/xournalpp) 1.3.8
per prendere appunti su PDF di materie con molte formule. Il sorgente C++ modificato è in
[Gspp2402/xournalpp](https://github.com/Gspp2402/xournalpp) (ramo `personale`); qui ci sono gli script,
le icone, le impostazioni e la guida.

![La finestra con i pulsanti aggiunti](docs/img/panoramica.png)

## Cosa fa di diverso

### Testo con Markdown e LaTeX
| Mentre scrivi | Quando esci dal riquadro |
|---|---|
| ![testo scritto](docs/img/testo-prima.png) | ![testo impaginato](docs/img/testo-dopo.png) |

### Gomma PDF: cancella davvero parti del PDF
| Segni il rettangolo | Applichi |
|---|---|
| ![rettangolo da cancellare](docs/img/gomma-prima.png) | ![riga cancellata](docs/img/gomma-dopo.png) |

### Sposta PDF: sposta un pezzo della pagina
![formula spostata più in basso](docs/img/sposta.png)

### Modulazione: prodotto di un segnale per una finestra
| Segnale e finestra | Prodotto |
|---|---|
| ![coseno e triangolo](docs/img/modulazione-prima.png) | ![coseno modulato](docs/img/modulazione-dopo.png) |

Ci sono anche gli evidenziatori per formule e per righe di testo (si vedono nella prima immagine),
le guide di margine con i quadretti e i colori della barra modificabili. Sotto, i dettagli.

## 1. Testo con LaTeX inline (come Jupyter)
Si scrive con lo strumento **T** normale: uscendo dal riquadro le formule e il Markdown vengono
impaginati, e un clic con la T li riporta a testo. Carattere e dimensione si scelgono dalla barra (**Aa**);
su una pagina PDF, cliccando nella colonna del testo, la T prende da sola carattere, dimensione e righe del PDF.

Personalizzazione:
- `personale.ini` → sezione `[latex]`:
  `carattere = testo` (default) impagina con lo stesso carattere del riquadro, anche le lettere
  delle formule; `carattere = latex` usa il classico Computer Modern
- `latex/preambolo_personale.tex` → aspetto LaTeX: carattere con/senza grazie, interlinea,
  pacchetti, comandi tuoi (già pronti: `\E`, `\R`, `\Var`)

Scrivi con lo strumento **T** normale, con `$ ... $` per le formule in linea e `$$ ... $$` per una formula centrata su una
riga sua, come in Jupyter (anche in mezzo a una frase o su più righe).
Come in Markdown, **Invio da solo non va a capo**: le righe consecutive formano un solo
paragrafo, quindi puoi andare a capo mentre scrivi solo per vedere tutto il testo. Una riga
vuota inizia un nuovo paragrafo (più righe vuote = più spazio); due spazi in fondo alla riga
forzano l'a capo. Nelle formule `*` è il prodotto e diventa `\cdot` (`x^*` resta asterisco).
Il resto si scrive in **Markdown, come in una cella di Jupyter**, anche nei riquadri senza formule:

| Scrivi | Ottieni |
|---|---|
| `**grassetto**` `__grassetto__` | **grassetto** |
| `*corsivo*` `_corsivo_` | *corsivo* (anche con formule dentro: `*dipende da $\mathbf{y}$*`) |
| `***entrambi***` | grassetto corsivo |
| `~~barrato~~` | barrato (non va a capo a metà) |
| `` `codice` `` | carattere a spaziatura fissa su fondo grigio |
| `[testo](url)`, `<http://…>` | testo blu (non cliccabile: è un'immagine) |
| `![descrizione](file)` | solo la descrizione, in corsivo |
| `<b> <i> <u> <s> <sub> <sup> <mark>` | grassetto, corsivo, sottolineato, barrato, pedice, apice, evidenziato |
| `# `…`###### ` oppure riga sotto di `===` / `---` | titoli con le proporzioni di Jupyter |
| `- ` `* ` `+ ` (rientra di 2 spazi per annidare) | elenco puntato |
| `1. ` `1) ` | elenco numerato (il numero resta quello scritto) |
| `- [ ] ` `- [x] ` | caselle da spuntare |
| `> ` | citazione con la barra a sinistra |
| `---` `***` `___` da soli | linea orizzontale |
| ```` ``` ```` … ```` ``` ```` | blocco di codice |
| `\| a \| b \|` + riga `\|---\|:---:\|` | tabella (`:` per allineare) |
| `\*` `\_` `\$` `\#` | il carattere così com'è |

`_` dentro una parola (`file_name`) e dentro le formule resta `_`. I comandi LaTeX fuori dalle
formule (`\textbf{…}`) funzionano ancora. Un `#parola` senza spazio resta testo, e così `<br>`.
Un riquadro di testo semplice, senza formule né Markdown, resta com'è.

**Scrivi di seguito, senza andare a capo:** il testo impaginato va a capo da solo al margine
destro della pagina (lo stesso di Bordi, `[bordi] destro` in `personale.ini`, anche se i bordi
non sono visibili). Per un nuovo paragrafo lascia una riga vuota.

Un riquadro con un errore LaTeX resta testo, senza avviso.

Per impaginare in un colpo solo i testi di un vecchio file (a file chiuso, riscrive il `.xopp`: fanne prima
una copia): `.venv/bin/python testo_latex.py rendi file.xopp`.

In alternativa c'è lo strumento di Xournal++ **Aggiungi/Modifica TeX** (`Maiusc+Ctrl+X`),
che usa il modello `latex/testo_inline.tex`.

## 2. Gomma PDF e 3. Sposta PDF
Due pulsanti nella barra, subito dopo la gomma. Funzionano in due clic:

| Pulsante | 1° clic | 2° clic |
|---|---|---|
| **Gomma PDF** | disegni rettangoli (magenta) sulle parti del PDF da cancellare | cancella davvero dal PDF, torna allo strumento di prima |
| **Sposta PDF** | disegni un rettangolo (arancione) attorno al pezzo, poi trascini il pezzo: segue il puntatore, anche su altre pagine; puoi riprenderlo e spostarlo ancora | sposta davvero il pezzo, torna allo strumento di prima |

Puoi passare da uno all'altro prima del 2° clic: i segni vengono applicati tutti insieme.
Mentre segni, il PDF sotto i rettangoli magenta appare già cancellato e i pezzi spostati si vedono al posto nuovo; Ctrl+Z toglie l'ultimo
segno; scegliere un altro strumento esce senza applicare (i segni restano). La penna torna
esattamente com'era.

- Il PDF originale non viene toccato: si crea `<nome> - modificato.pdf`.
- Prima di ogni applicazione il `.xopp` viene copiato in `<file>.xopp.bak` e il PDF modificato
  in `<nome> - modificato.pdf.bak`. Per annullare l'ultima applicazione rinomina **entrambi**
  (togli `.bak`) a Xournal++ chiuso.
- Per una pagina che non si vede, tieni il pezzo vicino al bordo della finestra: le pagine scorrono.
- Sposta PDF taglia esattamente sul rettangolo: tienilo un po' largo, per non tagliare le lettere. Si spostano
  anche gli appunti tutti dentro il rettangolo; quello che c'è già a destinazione resta sotto.
- Il documento va salvato come `.xopp` almeno una volta.

## 4. Bordi (guide di margine)

| Pulsante | Scorciatoia | Cosa fa |
|---|---|---|
| Bordi | `Ctrl+Alt+B` | mostra o nasconde guide e quadretti |
| Bordi − / + | — | margini più stretti / larghi di 0,5 cm, su tutti i lati |

Le guide si vedono su tutte le pagine, sotto i tuoi appunti, solo sullo schermo: non finiscono mai
nel PDF esportato né in stampa. Il pulsante ricorda se erano accese (`mostra` in `[bordi]`).
I vecchi file con il livello "Bordi" del plugin lo perdono all'apertura.
Dentro i margini c'è una quadrettatura leggera da 0,5 cm (una linea più marcata ogni
centimetro), come riferimento per i grafici.
Distanze, colore, stile e spessore delle guide, e lato, colori e spessore dei quadretti
(`quadretti = no` per toglierli): sezione `[bordi]` di `personale.ini`.

## Colori della barra

Il pallino vuoto con il **+** (`COLORE_PIU`) aggiunge un colore alla barra. Clic destro (o tieni premuto) su un
colore: **Cambia colore…** o **Elimina**. Un colore eliminato si rimette da Modifica → Barre degli strumenti → Personalizza.

### Evidenziatore

L'evidenziatore sta sempre **sotto** a scritte e tratti (ma sopra le immagini incollate). **Evidenzia formula** (evidenziatore
con Σ, `EVIDENZIA_FORMULA`): un clic su una formula la evidenzia tutta, senza il numero a destra; per una
formula dentro una riga di testo, o per prenderne solo un pezzo, trascina un rettangolo: resta
esattamente come lo disegni.

**Evidenzia testo** (evidenziatore con T, `EVIDENZIA_TESTO`): traccia una linea retta, che si raddrizza se è quasi
orizzontale. Lo spessore medio copre una riga di testo.

I tre evidenziatori (normale, formula, testo) ricordano ognuno il proprio colore e spessore, anche dopo aver chiuso il programma.

## 5. Coseno e Modulazione (come in JupyterDraw)

Pulsanti `DRAW_COSINE` e `DRAW_MODULATION`, validi con penna ed evidenziatore. Si vede la forma mentre la
costruisci, come con la spline.

- **Coseno**: clic sul picco, clic sulla valle; il coseno segue il puntatore e il terzo clic
  fissa il periodo. Con il colore, lo spessore e lo stile della penna, anche inclinato.
- **Modulazione**: disegna il segnale e la finestra sullo stesso asse, poi clic sul segnale e
  sulla finestra (si evidenziano in blu); il prodotto segue il puntatore e il terzo clic fissa lo
  zero, che si aggancia all'asse del segnale quando ci passi vicino. Il segnale è portato a picco
  1, così il prodotto resta dentro la finestra e ne tocca i vertici sulle creste; il segnale
  diventa grigio chiaro e la finestra grigio scuro. Una curva fatta di più linee collegate (stesso
  colore e spessore) conta come una sola. Le curve devono stare sul livello attivo.

`Esc` annulla, `Backspace` toglie l'ultimo clic, `Ctrl+Z` toglie la forma con un solo passo.

## Installazione

Provata solo su Ubuntu 26.04. Servono le dipendenze di compilazione di Xournal++
([elenco ufficiale](https://github.com/xournalpp/xournalpp/blob/master/readme/LinuxBuild.md)),
`qpdf` (libqpdf-dev), Ninja, `python3-venv` e TeX Live (`xelatex`, `pdflatex`).

```sh
git clone https://github.com/Gspp2402/xournal-appunti.git
cd xournal-appunti
git clone -b personale https://github.com/Gspp2402/xournalpp.git
cmake -S xournalpp -B xournalpp/build -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo \
      -DCMAKE_INSTALL_PREFIX="$HOME/Programmi/Xournal++" -DENABLE_QPDF=ON -DENABLE_CPPTRACE=OFF
cmake --build xournalpp/build --target install
./installa.sh
./xournal-personale.sh
```

La voce nel menu del desktop e i caratteri in `~/.local/share/xournal-personale/fonts` non sono
inclusi: `installa.sh` avvisa se mancano. Pulsanti da aggiungere alla riga `toolbarTop1` di
`~/.config/xournalpp/toolbar.ini`:

```
BORDI,BORDI_MENO,BORDI_PIU,GOMMA_PDF,SPOSTA_PDF,SELECT_FONT,
DRAW_MODULATION,DRAW_COSINE,EVIDENZIA_TESTO,EVIDENZIA_FORMULA,COLORE_PIU
```

## File
- `xournalpp/` — sorgente della versione modificata (repo git a sé, ramo `personale`)
- `xournal-personale.sh` — avvio (caratteri, icone, cartella del progetto)
- `testo_latex.py` — impaginazione dei riquadri in LaTeX
- `applica.py` — cancellazioni e spostamenti nel PDF
- `personale.ini` — le tue impostazioni; `latex/` — modello e preambolo LaTeX
- `icone/` — icone dei pulsanti

## Licenza

Gli script, le icone e la documentazione di questo repository sono distribuiti con licenza
GNU AGPL-3.0 (vedi `LICENSE`), Copyright (C) 2026 Gspp2402. Il fork di Xournal++ mantiene la sua
licenza, GNU GPL versione 2 o successiva. Le icone degli evidenziatori derivano da quella di
Xournal++ e restano sotto la licenza di Xournal++.
