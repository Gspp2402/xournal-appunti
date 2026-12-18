# Appunti su PDF con Xournal++

## 1. Testo con LaTeX inline (come Jupyter)
Nella barra, accanto alla T, ci sono tre pulsanti:

| Pulsante | Scorciatoia | Cosa fa |
|---|---|---|
| **TΣ** T personale | `Ctrl+Alt+P` | strumento Testo con carattere, dimensione e colore di `personale.ini` |
| **Σ** Impagina | `Ctrl+Alt+R` | impagina in LaTeX i testi con `$` |
| **✎** Modifica | `Ctrl+Alt+M` | riporta a testo quelli della pagina corrente |
| **Aa** Carattere | — | selettore del carattere e della dimensione del testo (di Xournal++) |

Il carattere: scegli dalla barra (**Aa**). La T personale lo ricorda: dal secondo clic
in poi salva in `personale.ini` il carattere scelto, che ritroverai alla prossima apertura.

Personalizzazione:
- `personale.ini` → carattere, dimensione, colore della T personale; sezione `[latex]`:
  `carattere = testo` (default) impagina con lo stesso carattere del riquadro, anche le lettere
  delle formule; `carattere = latex` usa il classico Computer Modern
- `latex/preambolo_personale.tex` → aspetto LaTeX: carattere con/senza grazie, interlinea,
  pacchetti, comandi tuoi (già pronti: `\E`, `\R`, `\Var`)

Scrivi con lo strumento **T** normale, con `$ ... $` per le formule in linea e `$$ ... $$` per una formula centrata su una
riga sua, come in Jupyter (anche in mezzo a una frase o su più righe).
Per aggiungere spazio vuoto lascia una riga vuota.
Titoli come in Markdown: una riga che inizia con `# `, `## `, `### ` o `#### ` (con lo spazio
dopo i cancelletti) diventa un titolo in grassetto, più grande quanti meno `#` ha, con le stesse
proporzioni di Jupyter. Vale anche nei riquadri senza formule. `#parola` senza spazio resta testo.

**Scrivi di seguito, senza andare a capo:** il testo impaginato va a capo da solo al margine
destro della pagina (lo stesso di Bordi, `[bordi] destro` in `personale.ini`, anche se i bordi
non sono visibili). Premi Invio solo per un nuovo paragrafo.

| Scorciatoia | Cosa fa |
|---|---|
| `Ctrl+Alt+R` | impagina in LaTeX tutti i riquadri di testo che contengono `$` (stessa posizione, colore, dimensione) |
| `Ctrl+Alt+M` | riporta a testo normale quelli della pagina corrente, per modificarli con la T |

Un riquadro con un errore LaTeX resta testo e viene segnalato.

In alternativa c'è lo strumento di Xournal++ **Aggiungi/Modifica TeX** (`Maiusc+Ctrl+X`),
che usa il modello `latex/testo_inline.tex`.

## 2. Gomma PDF e 3. Spazio PDF
Due pulsanti nella barra, subito dopo la gomma. Funzionano in due clic:

| Pulsante | 1° clic | 2° clic |
|---|---|---|
| **Gomma PDF** | disegni rettangoli (magenta) sulle parti del PDF da cancellare | cancella davvero dal PDF, torna allo strumento di prima |
| **Spazio PDF** | trascini una linea verso il basso (ciano): parte dove apri lo spazio, lunga quanto lo spazio | apre gli spazi, torna allo strumento di prima |

Puoi passare da uno all'altro prima del 2° clic: i segni vengono applicati tutti insieme.

- Il PDF originale non viene toccato: si crea `<nome> - modificato.pdf`.
- Prima di ogni applicazione il `.xopp` viene copiato in `<file>.xopp.bak` e il PDF modificato
  in `<nome> - modificato.pdf.bak`. Per annullare l'ultima applicazione rinomina **entrambi**
  (togli `.bak`) a Xournal++ chiuso.
- La linea SPAZIO taglia la pagina esattamente lì: mettila tra due righe, non sopra il testo.
- Il documento va salvato come `.xopp` almeno una volta.

Permesso necessario (una volta sola), poi riavvia Xournal++:

    flatpak override --user --talk-name=org.freedesktop.Flatpak com.github.xournalpp.xournalpp

## 4. Bordi (guide di margine)

| Pulsante | Scorciatoia | Cosa fa |
|---|---|---|
| Bordi | `Ctrl+Alt+B` | mostra le guide sulla pagina corrente (le toglie da quella precedente); se ci sono già, le nasconde |
| Bordi − / + | — | margini più stretti / larghi di 0,5 cm, su tutti i lati |
| Esporta senza bordi | `Ctrl+Alt+E` | esporta il PDF nascondendo le guide |

Le guide stanno su un livello a parte ("Bordi"), sotto i tuoi appunti, e su una sola pagina alla volta.
Dentro i margini c'è una quadrettatura leggera da 0,5 cm (una linea più marcata ogni
centimetro), come riferimento per i grafici; anche lei sparisce con Esporta senza bordi.
Distanze, colore, stile e spessore delle guide, e lato, colori e spessore dei quadretti
(`quadretti = no` per toglierli): sezione `[bordi]` di `personale.ini`.
Esporta con **Esporta senza bordi**: con File → Esporta le guide visibili verrebbero stampate.

## 5. Coseno e Modulazione (come in JupyterDraw)

Un plugin non riceve i clic sul foglio, quindi i clic di JupyterDraw diventano **tocchi di penna**:
premi il pulsante, tocca il foglio tre volte (restano dei puntini), premi di nuovo il pulsante.

- **Coseno**: tocca un estremo dell'ampiezza (dove parte la curva), poi l'estremo opposto,
  poi un punto sulla perpendicolare che fissa il periodo. Viene disegnato un periodo, con il
  colore e lo spessore della penna, anche inclinato. Più terne di tocchi = più coseni.
- **Modulazione**: disegna il segnale e la finestra sullo stesso asse, poi tocca il segnale,
  la finestra e un punto all'altezza dello zero. Compare il prodotto (il segnale è portato a
  picco 1, così resta dentro la finestra); il segnale diventa grigio chiaro e la finestra
  grigio scuro. Una curva fatta di più linee collegate (stesso colore e spessore) conta come
  una sola.

Se i tocchi non bastano o non cadono su una curva compare un avviso e i puntini spariscono.
`Ctrl+Z` una volta toglie il risultato, una seconda volta rimette tutto com'era.
Le curve devono stare sul livello attivo.

## Installazione

```sh
./installa.sh
```

Crea `.venv` con PyMuPDF, collega `plugins/` e `icone/` alla configurazione di Xournal++
(Flatpak) e gli dà il permesso di lanciare gli script. Poi riavvia Xournal++ e aggiungi i
pulsanti alla riga `toolbarTop1` di `~/.var/app/com.github.xournalpp.xournalpp/config/xournalpp/toolbar.ini`:

```
Plugin::ESPORTA_SENZA_BORDI,Plugin::BORDI,Plugin::BORDI_MENO,Plugin::BORDI_PIU,
Plugin::GOMMA_PDF,Plugin::SPAZIO_PDF,Plugin::COSENO,Plugin::MODULAZIONE,
Plugin::TESTO_PERSONALE,Plugin::IMPAGINA_LATEX,Plugin::MODIFICA_TESTO,SELECT_FONT
```

Se sposti la cartella, rilancia `./installa.sh`.

## File
- `testo_latex.py` — conversione testo ↔ LaTeX
- `applica.py` — cancellazioni e spazi nel PDF
- `personale.ini` — le tue impostazioni; `latex/` — modello e preambolo LaTeX
- `plugins/` — AppuntiPDF (Gomma, Spazio, T personale, Impagina), Bordi, Forme (Coseno, Modulazione)
- `icone/` — icone dei pulsanti
