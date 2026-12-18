# xournal-appunti

Strumenti personali per prendere appunti su PDF con **Xournal++ 1.3.8 installato come Flatpak**
(`com.github.xournalpp.xournalpp`). L'utente scrive in italiano: rispondi in italiano, codice,
commenti e messaggi all'utente in italiano. Repo pubblico: https://github.com/Gspp2402/xournal-appunti
Dettagli tecnici, decisioni già prese e come testare: `docs/NOTE-TECNICHE.md` (leggilo prima di
modificare qualcosa di non banale).

## Cosa c'è

| Parte | File | Pulsanti (toolbarId) |
|---|---|---|
| Testo con LaTeX inline | `testo_latex.py` + `plugins/AppuntiPDF` | `TESTO_PERSONALE` (Ctrl+Alt+P), `IMPAGINA_LATEX` (Ctrl+Alt+R), `MODIFICA_TESTO` (Ctrl+Alt+M) |
| Gomma PDF / Spazio PDF | `applica.py` + `plugins/AppuntiPDF` | `GOMMA_PDF`, `SPAZIO_PDF` |
| Guide di margine + quadretti | `plugins/Bordi` | `BORDI` (Ctrl+Alt+B), `BORDI_MENO`, `BORDI_PIU`, `ESPORTA_SENZA_BORDI` (Ctrl+Alt+E) |
| Coseno e Modulazione (come JupyterDraw) | `plugins/Forme` | `COSENO`, `MODULAZIONE` |

- `personale.ini`: impostazioni dell'utente, sezioni `[testo]`, `[bordi]`, `[latex]`; letto a ogni clic.
- `latex/preambolo_personale.tex`: comandi e pacchetti dell'utente aggiunti al preambolo.
  `latex/testo_inline.tex`: modello per il dialogo LaTeX nativo (impostato in `settings.xml`).
- `icone/`: SVG `xpp-*-symbolic.svg`.
- `installa.sh`: crea `.venv` (PyMuPDF), collega plugin e icone, `flatpak override` per `flatpak-spawn`.

## Come è collegato a Xournal++

- `~/.var/app/com.github.xournalpp.xournalpp/config/xournalpp/plugins/{AppuntiPDF,Bordi,Forme}`
  sono **symlink** a `plugins/` del repo; le icone in `.../data/icons/hicolor/scalable/actions/`
  sono symlink a `icone/`. Modificare il repo = modificare ciò che usa Xournal++.
- I plugin trovano la cartella del progetto seguendo il symlink (`cartellaProgetto()`).
- I pulsanti sono nella riga `toolbarTop1` di `.../config/xournalpp/toolbar.ini` (l'utente la
  riordina a mano: aggiungi voci, non riscriverla). Backup prima di toccarla.
- I plugin Lua eseguono gli script Python **fuori** dal Flatpak con
  `flatpak-spawn --host <repo>/.venv/bin/python <script>` (serve il permesso
  `--talk-name=org.freedesktop.Flatpak`, già dato). Flusso: salva il `.xopp`, aspetta che
  cambi l'mtime, lancia lo script sul file, ricarica con `app.openFile`.
- Plugin e toolbar nuovi si vedono solo **riavviando Xournal++**.

## Regole pratiche

- I plugin Lua **non ricevono eventi di mouse né di cambio pagina**: solo clic su pulsanti/menu.
  Per gesti sul foglio si usa lo schema "1° clic sul pulsante → l'utente disegna → 2° clic".
  Un'anteprima dal vivo (come la spline) richiederebbe modificare e compilare Xournal++ in C++
  (proposto all'utente, non deciso).
- Il Flatpak non può scrivere in `/tmp` (è privato): per prove con Xournal++ usa cartelle sotto
  `~/.cache/` e cancellale dopo.
- Il codice Lua deve girare in Lua 5.4 **e** 5.5: niente assegnamenti alle variabili di ciclo,
  niente identificatori con accenti.
- Non lasciare file di prova nel progetto (`.gitignore` esclude `.xopp`, PDF, `.bak`, `.venv`).
- Commit con autore `Gspp2402 <38716991+Gspp2402@users.noreply.github.com>` (già nel config locale).
- Verifiche dentro l'interfaccia di Xournal++ non sono possibili da qui: di' all'utente cosa
  provare e cosa non è stato provato.
