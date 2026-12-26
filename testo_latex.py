#!/usr/bin/env python3
r"""
testo_latex.py — testo "alla Jupyter" in Xournal++.

  rendi  file.xopp           i riquadri di testo (strumento T) con $...$ o Markdown
                             diventano testo LaTeX impaginato, stessa posizione,
                             colore e dimensione.
  modifica file.xopp PAGINA  sulla pagina indicata (da 1) gli oggetti creati da "rendi"
                             tornano riquadri di testo normali da modificare con la T.

Nel testo si scrive Markdown come in Jupyter (vedi "Markdown -> LaTeX" più sotto):
$...$ formula in linea, $$...$$ formula centrata, **grassetto**, *corsivo*, elenchi,
titoli, tabelle, codice... Invio da solo = spazio (righe consecutive = un paragrafo); riga vuota = nuovo paragrafo;
due spazi in fondo alla riga = a capo forzato. Nelle formule * diventa \cdot.
Fuori dalle formule e dai comandi LaTeX i caratteri % & # _ ^ ~ $ si vedono come sono.

LaTeX viene eseguito con il TeX incluso nel Flatpak di Xournal++:
  - carattere = testo (default, in personale.ini [latex]): XeLaTeX con lo stesso carattere
    del riquadro, anche per le lettere delle formule (i simboli restano Latin Modern);
  - carattere = latex: pdfLaTeX con il classico Computer Modern.
"""

import base64
import gzip
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import pymupdf

# caratteri: quelli della versione modificata di Xournal++ (xournal-personale.sh scrive questo
# fonts.conf e lo passa già con FONTCONFIG_FILE; qui serve quando lo script è lanciato a mano)
FONTS_CONF = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"),
                          "xournal-personale", "fonts.conf")
if "FONTCONFIG_FILE" not in os.environ and os.path.exists(FONTS_CONF):
    os.environ["FONTCONFIG_FILE"] = FONTS_CONF
MARCA = "% testo-xpp"          # prima riga del sorgente degli oggetti creati da qui
DIM_BASE = 10.0                # pdflatex compone a 10pt; si scala a size/10
BORDO = 1.0                    # bordo (pt) lasciato da standalone
CM = 28.3465                   # punti per centimetro
INTERLINEA = None              # interlinea (bp, punti del PDF) imposta dalla versione modificata: righe a passo fisso
LARGHEZZA_MIN = 60.0           # larghezza minima (pt) del testo prima di andare a capo

PREAMBOLO_LATEX = r"""\documentclass[crop, border={%gpt %gpt 400pt %gpt}, multi=cella]{standalone}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{xcolor}
\setlength{\parindent}{0pt}
\renewcommand{\arraystretch}{1.25}
\newenvironment{cella}[3]{\color[HTML]{#1}\ignorespaces}{}
""" % (BORDO, BORDO, BORDO)

PREAMBOLO_TESTO = r"""\documentclass[crop, border={%gpt %gpt 400pt %gpt}, multi=cella]{standalone}
\usepackage{amsmath}
\usepackage[mathbf=sym]{unicode-math}
\usepackage{xcolor}
\setmathfont{latinmodern-math.otf}
\setlength{\parindent}{0pt}
\renewcommand{\arraystretch}{1.25}
\newenvironment{cella}[3]{\color[HTML]{#1}#2\ignorespaces}{}
""" % (BORDO, BORDO, BORDO)

INI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "personale.ini")
STILI = {"bold": ":bold", "italic": ":italic", "oblique": ":oblique", "light": ":light",
         "medium": ":medium", "semi-bold": ":semibold", "semibold": ":semibold",
         "heavy": ":heavy", "black": ":black", "thin": ":thin", "condensed": ":condensed",
         "regular": "", "book": "", "normal": ""}


def leggi_ini(sezione):
    valori, dentro = {}, False
    try:
        with open(INI, encoding="utf-8") as f:
            for riga in f:
                riga = riga.split(";")[0].strip()
                if riga.startswith("["):
                    dentro = riga == f"[{sezione}]"
                elif dentro and "=" in riga:
                    k, v = (x.strip() for x in riga.split("=", 1))
                    valori[k] = v
    except OSError:
        pass
    return valori


def modo_carattere():
    """Valore di [latex] carattere in personale.ini: 'testo' (default) o 'latex'."""
    return "latex" if leggi_ini("latex").get("carattere", "").lower() == "latex" else "testo"


def margine_destro():
    """Margine destro (pt) oltre cui il testo va a capo: [bordi] destro in personale.ini."""
    try:
        return float(leggi_ini("bordi").get("destro", "2")) * CM
    except ValueError:
        return 2 * CM


def schema_fontconfig(nome_pango):
    """'Droid Sans Fallback Bold' -> 'Droid Sans Fallback:bold'."""
    parole = nome_pango.split()
    stile = []
    while len(parole) > 1 and parole[-1].lower() in STILI:
        stile.insert(0, STILI[parole.pop().lower()])
    return " ".join(parole) + "".join(stile)


def risolvi_caratteri(nomi):
    """Per ogni nome di carattere di Xournal++ trova (con i caratteri di Xournal++)
    i nomi completi delle varianti normale, corsivo, grassetto e grassetto corsivo, e se
    ha le lettere greche."""
    schemi = [schema_fontconfig(n) for n in nomi]
    script = r"""
for p in "$@"; do
  n=$(fc-match -f '%{fullname[0]}' "$p")
  # carattere senza lettere latine (es. Droid Sans Fallback): usa Sans con lo stesso stile
  if [ -z "$(fc-list ":fullname=$n:charset=61" family | head -n1)" ]; then
    case "$p" in *:*) p="Sans:${p#*:}";; *) p="Sans";; esac
    n=$(fc-match -f '%{fullname[0]}' "$p")
  fi
  i=$(fc-match -f '%{fullname[0]}' "$p:italic")
  g=$(fc-list ":fullname=$n:charset=3b1" family | head -n1)
  b=$(fc-match -f '%{fullname[0]}' "$p:bold")
  bi=$(fc-match -f '%{fullname[0]}' "$p:bold:italic")
  echo "$n|$i|${g:+1}|$b|$bi"
done"""
    r = subprocess.run(["sh", "-c", script, "sh"] + schemi,
                       capture_output=True, text=True, errors="replace")
    righe = [l for l in r.stdout.splitlines() if "|" in l]
    out = {}
    for nome, schema, riga in zip(nomi, schemi, righe):
        normale, corsivo, greco, grassetto, gc = (riga.split("|") + [""] * 5)[:5]
        finto = ":bold" in schema and "bold" not in normale.lower()
        normale = normale or "DejaVu Sans"
        out[nome] = (normale, corsivo or normale, greco == "1", finto, grassetto or normale, gc or normale)
    return out


def sigla(i):
    """0 -> A, 25 -> Z, 26 -> AA ... (nomi di comandi LaTeX senza cifre)."""
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


class Errore(Exception):
    pass


# ---------------------------------------------------------------- Markdown -> LaTeX
#
# Il testo si scrive come in una cella Markdown di Jupyter, con due differenze già
# decise: una riga vuota dà spazio (ogni riga vuota in più ne aggiunge) e nelle formule
# * è il prodotto \cdot. Le righe consecutive formano un paragrafo, come in Markdown.
# Blocchi (riga per riga, qui sotto): titoli # e ===/---, elenchi - * + e 1. 1),
# caselle - [ ] / - [x], citazioni >, linee ---, codice ``` o ~~~, tabelle | a | b |,
# $$...$$ centrate. Dentro la riga (markdown-it, regole CommonMark come Jupyter):
# **grassetto** __grassetto__ *corsivo* _corsivo_ ***entrambi*** ~~barrato~~ `codice`
# [collegamento](url) <url> ![immagine](file) (solo il testo), \* per un asterisco,
# e i tag <b> <i> <u> <s> <sub> <sup> <mark>. Le formule $...$ sono messe da parte
# prima, così _ e * al loro interno restano LaTeX.

from markdown_it import MarkdownIt

MD = MarkdownIt("commonmark").enable("strikethrough").disable("text_join")

FORMULA = re.compile(r"(\$\$.+?\$\$|(?<!\\)\$.+?(?<!\\)\$)", re.S)
FORMULA_RIGA = re.compile(r"(?<!\\)\$.+?(?<!\\)\$", re.S)
MATE = re.compile("(\\d+)")        # segnaposto di una formula in linea

PAROLA_LUNGA = re.compile(r"(?<![\\\w])([^\W_]{25,})")


def spezzabile(m):
    """Parola lunghissima: permette l'a capo fra le lettere, ma solo se non c'è altro modo."""
    return r"\penalty5000\hspace{0pt}".join(m.group(1))


SPECIALI = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "%": r"\%",
            "&": r"\&", "#": r"\#", "_": r"\_", "^": r"\^{}", "~": r"\textasciitilde{}"}


def escape_tutto(s):
    """Ogni carattere speciale di LaTeX diventa il carattere stesso (per il codice)."""
    return "".join(SPECIALI.get(c, c) for c in s)


def escape_testo(s):
    """Testo normale: i caratteri speciali si vedono, ma \\comandi e {gruppi} LaTeX restano."""
    s = PAROLA_LUNGA.sub(spezzabile, s)
    s = re.sub(r"([%&#_$])", r"\\\1", s)
    s = s.replace("^", r"\^{}").replace("~", r"\textasciitilde{}")
    return s


TAG = re.compile(r"^<(/?)([a-zA-Z]+)\s*/?>$")
TAG_LATEX = {"b": r"\textbf{", "strong": r"\textbf{", "i": r"\textit{", "em": r"\textit{",
             "u": r"\underline{", "s": r"\barrato{", "del": r"\barrato{", "strike": r"\barrato{",
             "sub": r"\textsubscript{", "sup": r"\textsuperscript{", "mark": r"\evidenziato{",
             "code": r"\codice{"}
APRI = {"strong_open": r"\textbf{", "em_open": r"\textit{", "s_open": r"\barrato{",
        "link_open": r"\collegamento{"}
CHIUDI = {"strong_close", "em_close", "s_close", "link_close"}


def tag_accoppiati(figli):
    """Indici dei tag HTML in linea che si aprono e chiudono correttamente (gli altri,
    come <br>, restano testo così come sono scritti)."""
    pila, buoni = [], set()
    for i, t in enumerate(figli):
        m = TAG.match(t.content) if t.type == "html_inline" else None
        if not m or m.group(2).lower() not in TAG_LATEX:
            continue
        nome = m.group(2).lower()
        if not m.group(1):
            pila.append((nome, i))
        elif pila and pila[-1][0] == nome:
            buoni.update((pila.pop()[1], i))
    return buoni


def in_linea(riga, formule):
    """Una riga di testo Markdown (con le formule già messe da parte) -> LaTeX."""
    def rimetti_sorgente(s):
        return MATE.sub(lambda m: formule[int(m.group(1))], s)

    figli = MD.parseInline(riga)[0].children or []
    buoni = tag_accoppiati(figli)
    out = []
    for i, t in enumerate(figli):
        if t.type == "text":
            out.append(escape_testo(t.content))
        elif t.type == "text_special":
            # \* \_ \$ ... : il carattere così com'è; \comando di LaTeX: resta comando
            out.append(SPECIALI.get(t.content, t.content) if len(t.content) == 1 else t.content)
        elif t.type in APRI:
            out.append(APRI[t.type])
        elif t.type in CHIUDI:
            out.append("}")
        elif t.type == "code_inline":
            out.append(r"\codice{" + escape_tutto(rimetti_sorgente(t.content)) + "}")
        elif t.type == "image":
            out.append(r"\textit{[" + escape_testo(t.content) + "]}")
        elif t.type == "html_inline" and i in buoni:
            m = TAG.match(t.content)
            out.append("}" if m.group(1) else TAG_LATEX[m.group(2).lower()])
        elif t.type == "html_inline":
            out.append(escape_testo(t.content))
        elif t.type == "softbreak":
            out.append(" ")
        elif t.type == "hardbreak":
            out.append(r"\newline ")
        else:
            out.append(escape_testo(t.content))
    return MATE.sub(lambda m: formule[int(m.group(1))], "".join(out))


PER = re.compile(r"(?<!\^)(?<!\^\{)(?<!\\)\*")


def prodotto(formula):
    """Nelle formule * è il prodotto e diventa \\cdot; x^* e x^{*} restano asterischi."""
    return PER.sub(r"\\cdot ", formula)


def paragrafo(riga, fine=r"\par"):
    formule = []

    def metti(m):
        formule.append(prodotto(m.group(0)))
        return f"{len(formule) - 1}"

    return in_linea(FORMULA_RIGA.sub(metti, riga), formule) + fine


DISPLAY = re.compile(r"(?<!\\)\$\$(.+?)(?<!\\)\$\$", re.S)
SEGNAPOSTO = re.compile(r"\x00(\d+)\x01")
CODICE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})[^\n]*\n?(.*?)(?:\n[ \t]{0,3}\1[`~]*[ \t]*(?=\n|\Z)|\Z)",
                    re.S | re.M)
SEGNO_CODICE = re.compile(r"^\x02(\d+)\x03$")

TITOLO = re.compile(r"^\s{0,3}(#{1,6})(?:\s+(.*?))?\s*(?:\s#+)?\s*$")
SOTTOLINEA = re.compile(r"^\s{0,3}(=+|-+)\s*$")         # titolo "setext": riga di === o ---
LINEA = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
VOCE = re.compile(r"^([ \t]*)([-*+]|\d{1,9}[.)])[ \t]+(.*)$")
CASELLA = re.compile(r"^\[([ xX])\][ \t]+(.*)$")
CITAZIONE = re.compile(r"^\s{0,3}>[ ]?(.*)$")
SEPARATORE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")

# dimensione (rispetto al testo) e spazio sopra dei titoli, come in Jupyter
TITOLI = {1: (1.85, 0.9), 2: (1.525, 0.8), 3: (1.285, 0.7), 4: (1.0, 0.6), 5: (0.9, 0.5), 6: (0.85, 0.5)}
PASSO = 1.6       # em di rientro per ogni livello di elenco
PALLINI = [r"$\bullet$", r"$\circ$", r"\quadratino"]


def titolo(livello, testo, primo):
    scala, sopra = TITOLI[livello]
    dim = DIM_BASE * scala
    spazio = "" if primo else f"\\vspace{{{sopra}em}}"
    return (f"{spazio}{{\\fontsize{{{dim:.2f}pt}}{{{dim * 1.25:.2f}pt}}\\selectfont\\bfseries "
            + paragrafo(testo) + "}\\vspace{0.25em}")


def rientro(s):
    return len(s.expandtabs(4))


def celle_tabella(riga):
    """Divide una riga di tabella sulle | che non stanno in $...$, `...` o dopo \\."""
    riga = riga.strip()
    if riga.startswith("|"):
        riga = riga[1:]
    if riga.endswith("|") and not riga.endswith("\\|"):
        riga = riga[:-1]
    celle, pezzo, i, dentro = [], "", 0, None
    while i < len(riga):
        c = riga[i]
        if c == "\\" and i + 1 < len(riga):
            pezzo += riga[i:i + 2] if riga[i + 1] != "|" else "|"
            i += 2
            continue
        if c in "$`" and dentro in (None, c):
            dentro = None if dentro else c
        if c == "|" and not dentro:
            celle.append(pezzo.strip())
            pezzo = ""
        else:
            pezzo += c
        i += 1
    celle.append(pezzo.strip())
    return celle


def tabella(righe):
    allineamenti = []
    for c in celle_tabella(righe[1]):
        allineamenti.append("c" if c.startswith(":") and c.endswith(":")
                            else "r" if c.endswith(":") else "l")
    n = len(allineamenti)
    out = [r"\par\noindent\begin{tabular}{" + "".join(allineamenti) + r"}\hline"]
    for k, riga in enumerate([righe[0]] + righe[2:]):
        celle = (celle_tabella(riga) + [""] * n)[:n]
        celle = [paragrafo(c, "") for c in celle]
        if k == 0:
            celle = [r"\textbf{" + c + "}" for c in celle]
        out.append(" & ".join(celle) + (r"\\\hline" if k == 0 else r"\\"))
    out.append(r"\hline\end{tabular}\par")
    return "\n".join(out)


def blocco_codice(testo):
    righe = [escape_tutto(r).replace(" ", r"\ ") or r"\mbox{}" for r in testo.split("\n")]
    return r"\bloccocodice{" + r"\\".join(righe) + "}"


def inizia_blocco(riga, dopo):
    """La riga apre un blocco a sé (e quindi chiude il paragrafo che la precede)."""
    if not riga.strip() or SEGNO_CODICE.match(riga.strip()):
        return True
    if "\x00" in riga:
        return False
    return bool(TITOLO.match(riga) or LINEA.match(riga) or CITAZIONE.match(riga) or VOCE.match(riga)
                or e_tabella(riga, dopo))


def e_tabella(riga, dopo):
    return ("|" in riga and dopo is not None and SEPARATORE.match(dopo) is not None
            and "|" in dopo + riga.strip()[1:-1])


def blocchi_latex(testo, formule, codici):
    """Le righe del testo (formule $$ e codice ``` già messi da parte) -> righe LaTeX.

    Come in Markdown: le righe consecutive sono un solo paragrafo (l'a capo è solo uno
    spazio); un paragrafo finisce con una riga vuota o con un blocco (titolo, elenco,
    citazione, tabella, linea, codice). Due spazi in fondo alla riga = a capo forzato.
    """
    righe_in = testo.split("\n")
    out = []
    pila = []          # rientri degli elenchi aperti
    i = 0

    def seguito(prime):
        """Aggiunge a `prime` le righe che continuano lo stesso paragrafo."""
        nonlocal i
        while i < len(righe_in):
            r = righe_in[i]
            dopo = righe_in[i + 1] if i + 1 < len(righe_in) else None
            if inizia_blocco(r, dopo) or SOTTOLINEA.match(r):
                break
            prime.append(r)
            i += 1
        return "\n".join(prime)

    def con_formule(testo_par, prima=""):
        """Paragrafo con eventuali $$...$$ in mezzo, ciascuna centrata su una riga sua."""
        pezzi = SEGNAPOSTO.split(testo_par)
        for k, p in enumerate(pezzi):
            if k % 2:
                out.append(r"{\centering $\displaystyle " + formule[int(p)] + r"$\par}")
            elif p.strip():
                out.append(prima + paragrafo(p.strip()))
                prima = ""

    while i < len(righe_in):
        riga = righe_in[i]
        i += 1
        dopo = righe_in[i] if i < len(righe_in) else None
        if not riga.strip():
            # con l'interlinea fissa una riga vuota vale una riga intera, come nel testo
            out.append(r"\vspace{\rgP}" if INTERLINEA else r"\vspace{0.6\baselineskip}")
            continue
        m = SEGNO_CODICE.match(riga.strip())
        if m:
            out.append(blocco_codice(codici[int(m.group(1))]))
            pila = []
            continue
        if "\x00" not in riga:
            m = TITOLO.match(riga)
            if m:
                out.append(titolo(len(m.group(1)), m.group(2) or "", not out))
                pila = []
                continue
            if LINEA.match(riga):
                out.append(r"\par\noindent{\color{black!30}\rule[0.3em]{\linewidth}{0.6pt}}\par")
                pila = []
                continue
            m = CITAZIONE.match(riga)
            if m:
                dentro = [m.group(1)]
                while i < len(righe_in) and righe_in[i].strip():
                    c = CITAZIONE.match(righe_in[i])
                    if not c and inizia_blocco(righe_in[i], None):
                        break
                    dentro.append(c.group(1) if c else righe_in[i])   # riga "pigra": continua
                    i += 1
                corpo = "\n".join(blocchi_latex("\n".join(dentro), formule, codici))
                out.append(r"\par\noindent\hbox{{\color{black!25}\vrule width 2.5pt}\hspace{0.8em}"
                           r"\begin{minipage}[t]{\dimexpr\linewidth-2.5pt-0.8em\relax}\raggedright" "\n"
                           + corpo + "\n" r"\end{minipage}}\par\vspace{0.2em}")
                pila = []
                continue
            if e_tabella(riga, dopo):
                tab = [riga, dopo]
                i += 1
                while i < len(righe_in) and "|" in righe_in[i] and righe_in[i].strip():
                    tab.append(righe_in[i])
                    i += 1
                out.append(tabella(tab))
                pila = []
                continue
            m = VOCE.match(riga)
            if m:
                ind = rientro(m.group(1))
                while pila and pila[-1] >= ind:
                    pila.pop()
                livello = len(pila)
                pila.append(ind)
                segno, testo_voce = m.group(2), m.group(3)
                c = CASELLA.match(testo_voce) if segno in "-*+" else None
                if c:
                    marca = r"\casellafatta" if c.group(1) in "xX" else r"\casella"
                    testo_voce = c.group(2)
                elif segno in "-*+":
                    marca = PALLINI[min(livello, len(PALLINI) - 1)]
                else:
                    marca = escape_testo(segno)
                largo = PASSO * (livello + 1)
                con_formule(seguito([testo_voce]),
                            f"\\noindent\\hangindent={largo:.2f}em\\hangafter=1"
                            f"\\makebox[{largo:.2f}em][r]{{{marca}\\hspace{{0.5em}}}}")
                continue
            if pila and rientro(re.match(r"[ \t]*", riga).group(0)) > pila[0]:
                # paragrafo rientrato sotto una voce (dopo una riga vuota): allineato al suo testo
                largo = PASSO * len(pila)
                con_formule(seguito([riga.strip()]), f"\\noindent\\hangindent={largo:.2f}em\\hangafter=0")
                continue
        pila = []
        testo_par = seguito([riga])
        if i < len(righe_in) and SOTTOLINEA.match(righe_in[i]) and "\x00" not in testo_par:
            out.append(titolo(1 if "=" in righe_in[i] else 2, " ".join(testo_par.split()), not out))
            i += 1
            continue
        con_formule(testo_par)
    return out


def metti_da_parte(testo):
    """Toglie dal testo i blocchi di codice e le formule $$...$$ (in quest'ordine:
    nel codice i $ non sono formule) e li sostituisce con segnaposto."""
    codici, formule = [], []

    def codice(m):
        codici.append(m.group(2))
        return f"\x02{len(codici) - 1}\x03"

    def formula(m):
        formule.append(prodotto(" ".join(m.group(1).split())))
        return f"\x00{len(formule) - 1}\x01"

    testo = CODICE.sub(codice, testo)
    return DISPLAY.sub(formula, testo), formule, codici


# Interlinea fissa (versione modificata): il testo si impagina in una scatola, poi si riprendono le
# righe dal basso (\lastbox) e si arrotondano altezza e profondità di ognuna a righe intere della
# griglia (passo \rgP: 0,7 sopra la linea di base, 0,3 sotto). Una riga con una formula alta occupa
# due o tre righe intere e il testo dopo resta sulla griglia; conta la formula più alta della riga.
# Gli spazi verticali (riga vuota, titoli) si arrotondano alla riga più vicina.
GRIGLIA = r"""\ifdefined\rgP\else\newdimen\rgP\fi
\rgP=%.4fbp%%
\def\rgarrotonda{%%
\dimen0=\dimexpr\ht4-0.7\rgP-1pt\relax%%
\ifdim\dimen0>0pt \ht4=\dimexpr0.7\rgP+\numexpr(\dimen0+\rgP/2-1)/\rgP\relax\rgP\relax%%
\else \ht4=0.7\rgP \fi%%
\dimen0=\dimexpr\dp4-0.3\rgP-1pt\relax%%
\ifdim\dimen0>0pt \dp4=\dimexpr0.3\rgP+\numexpr(\dimen0+\rgP/2-1)/\rgP\relax\rgP\relax%%
\else \dp4=0.3\rgP \fi}%%
\def\rgscatola{\setbox4=\lastbox \rgarrotonda \global\setbox6=\vbox{\offinterlineskip\box4\unvbox6}}%%
\def\rgcolla{\dimen0=\lastskip \unskip%%
\ifnum\numexpr\dimen0/\rgP\relax>0 \global\setbox6=\vbox{\vskip\numexpr\dimen0/\rgP\relax\rgP\unvbox6}\fi}%%
\def\rgciclo{\let\rgnext\rgciclo%%
\ifnum\lastnodetype=1 \rgscatola \else\ifnum\lastnodetype=2 \rgscatola%%
\else\ifnum\lastnodetype=11 \rgcolla \else\ifnum\lastnodetype=12 \unkern%%
\else\ifnum\lastnodetype=13 \unpenalty \else \let\rgnext\relax \fi\fi\fi\fi\fi%%
\rgnext}%%
\def\rggriglia{\global\setbox6=\vbox{}\setbox0=\vbox{\unvbox0 \rgciclo}\unvbox0 \unvbox6 }%%
"""


def corpo_latex(testo, larghezza):
    """Testo Markdown che va a capo da solo entro `larghezza` punti (unità LaTeX)."""
    testo, formule, codici = metti_da_parte(testo)
    righe = blocchi_latex(testo, formule, codici)
    if INTERLINEA:
        # righe impilate senza spazi (\offinterlineskip), poi messe sulla griglia da \rggriglia
        return (f"\\begin{{minipage}}[t]{{{larghezza:.2f}pt}}\\setbox0=\\vbox{{\\parindent=0pt\\raggedright\\offinterlineskip\n"
                + "\n".join(righe) + "\\par}\\rggriglia\n\\end{minipage}")
    return (f"\\begin{{minipage}}[t]{{{larghezza:.2f}pt}}\\raggedright\n"
            + "\n".join(righe) + "\n\\end{minipage}")


def ha_formule(testo):
    """Il riquadro va impaginato: ha formule $...$ o qualcosa di Markdown (titoli,
    elenchi, citazioni, codice, tabelle, grassetto, corsivo...). Testo semplice: no."""
    if FORMULA.search(testo) or CODICE.search(testo):
        return True
    righe = testo.split("\n")
    for k, riga in enumerate(righe):
        dopo = righe[k + 1] if k + 1 < len(righe) else ""
        if (TITOLO.match(riga) or LINEA.match(riga) or CITAZIONE.match(riga) or VOCE.match(riga)
                or (riga.strip() and SOTTOLINEA.match(dopo))
                or ("|" in riga and SEPARATORE.match(dopo) and "|" in dopo + riga)):
            return True
    # grassetto, corsivo, codice...: anche a cavallo di più righe dello stesso paragrafo
    figli = MD.parseInline(testo)[0].children or []
    return bool(tag_accoppiati(figli)) or any(
        t.type not in ("text", "text_special", "softbreak", "hardbreak", "html_inline") for t in figli)


# comandi usati dal testo Markdown, aggiunti a entrambi i preamboli
COMANDI_MARKDOWN = r"""
\newcommand{\quadratino}{\ensuremath{\scriptscriptstyle\ifdefined\blacksquare\blacksquare\else\mdlgblksquare\fi}}
\newcommand{\casella}{\ensuremath{\ifdefined\square\square\else\mdlgwhtsquare\fi}}
\newcommand{\casellafatta}{\ensuremath{\boxtimes}}
\newcommand{\barrato}[1]{{\setbox0=\hbox{#1}\rlap{\rule[0.25em]{\wd0}{0.05em}}\box0}}
\newcommand{\codice}[1]{{\setlength{\fboxsep}{1pt}\colorbox{black!7}{\ttfamily #1}}}
\newcommand{\evidenziato}[1]{{\setlength{\fboxsep}{0.5pt}\colorbox[HTML]{FFF3A3}{#1}}}
\newcommand{\collegamento}[1]{\textcolor[HTML]{296EAA}{#1}}
\newcommand{\bloccocodice}[1]{\par\vspace{0.2em}\noindent\colorbox{black!5}{%
  \begin{minipage}{\dimexpr\linewidth-2\fboxsep\relax}\ttfamily\small\raggedright #1\end{minipage}}%
  \par\vspace{0.2em}}
"""


PREAMBOLO_PERSONALE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "latex", "preambolo_personale.tex")


def personale():
    if os.path.exists(PREAMBOLO_PERSONALE):
        with open(PREAMBOLO_PERSONALE, encoding="utf-8") as f:
            return f.read()
    return ""


def prepara(celle, modo):
    """Restituisce (preambolo completo, lista di argomenti per ciascuna cella).

    Il testo di ogni riquadro usa il suo carattere; le lettere delle formule usano il
    carattere più usato tra i riquadri (i simboli restano Latin Modern Math).
    """
    if modo == "latex":
        return PREAMBOLO_LATEX + COMANDI_MARKDOWN + personale(), [("", "") for _ in celle]
    conteggio = {}
    for c in celle:
        conteggio[c[2]] = conteggio.get(c[2], 0) + 1
    nomi = sorted(conteggio)
    caratteri = risolvi_caratteri(nomi)
    righe, argomenti = [], {}
    for k, nome in enumerate(nomi):
        normale, corsivo, _, finto, grassetto, gc = caratteri[nome]
        sg = sigla(k)
        opz = ["FakeBold=2"] if finto else []
        # grassetto e corsivo (titoli, **...**, *...*): quelli veri del carattere, o finti
        vero_g, vero_c = grassetto != normale, corsivo != normale
        opz.append(f"BoldFont={{{grassetto}}}" if vero_g else "BoldFeatures={FakeBold=2}")
        opz.append(f"ItalicFont={{{corsivo}}}" if vero_c else "ItalicFeatures={FakeSlant=0.2}")
        if gc not in (normale, grassetto, corsivo):
            opz.append(f"BoldItalicFont={{{gc}}}")
        else:
            finti = ([] if vero_g else ["FakeBold=2"]) + ([] if gc == corsivo and vero_c else ["FakeSlant=0.2"])
            opz.append(f"BoldItalicFont={{{corsivo if gc == corsivo and vero_c else grassetto}}}")
            if finti:
                opz.append("BoldItalicFeatures={" + ",".join(finti) + "}")
        opz = ", ".join(opz)
        righe.append(f"\\newfontfamily\\carattere{sg}{{{normale}}}[{opz}]")
        argomenti[nome] = (f"\\carattere{sg}", "")
    principale = max(nomi, key=lambda n: conteggio[n])
    normale, corsivo, greco, _, grassetto, gc = caratteri[principale]
    alfabeti = "latin,Latin,greek,Greek" if greco else "latin,Latin"
    righe += [
        f"\\setmathfont{{{normale}}}[range={{up/{{{alfabeti},num}}}}]",
        f"\\setmathfont{{{corsivo}}}[range={{it/{{{alfabeti}}}->up}}]",
    ]
    # \mathbf e \boldsymbol: lettere in grassetto dello stesso carattere (se esiste)
    if grassetto != normale:
        righe.append(f"\\setmathfont{{{grassetto}}}[range={{bfup/{{{alfabeti},num}}->up}}]")
    if gc not in (normale, grassetto, corsivo):
        righe.append(f"\\setmathfont{{{gc}}}[range={{bfit/{{{alfabeti}}}->up}}]")
    return (PREAMBOLO_TESTO + "\n".join(righe) + "\n" + COMANDI_MARKDOWN + personale(),
            [argomenti[c[2]] for c in celle])


def compila(celle, cartella, modo=None):
    """celle: lista di (testo, colore_hex, carattere). Restituisce ([(pdf, rect)], None) o (None, errore)."""
    modo = modo or modo_carattere()
    pre, args = prepara(celle, modo)
    # interlinea fissa: ogni riga sul suo passo, anche quelle con formule alte
    fisso = (f"\\linespread{{1}}\\fontsize{{{DIM_BASE:g}pt}}{{{INTERLINEA:.4f}bp}}\\selectfont\n"
             + GRIGLIA % INTERLINEA if INTERLINEA else "")
    tex = pre + "\n\\begin{document}\n" + "".join(
        f"\\begin{{cella}}{{{col}}}{{{a[0]}}}{{{a[1]}}}\n{fisso}{corpo_latex(t, w)}\n\\end{{cella}}\n"
        for (t, col, _, w), a in zip(celle, args)
    ) + "\\end{document}\n"
    with open(os.path.join(cartella, "celle.tex"), "w", encoding="utf-8") as f:
        f.write(tex)
    motore = "xelatex" if modo == "testo" else "pdflatex"
    cmd = [motore, "-interaction=nonstopmode", "-halt-on-error", "celle.tex"]
    r = subprocess.run(cmd, cwd=cartella, capture_output=True, text=True, errors="replace")
    pdf = os.path.join(cartella, "celle.pdf")
    if r.returncode != 0 or not os.path.exists(pdf):
        err = re.findall(r"^! .*", r.stdout, re.M)
        return None, (err[0] if err else r.stdout[-300:])
    doc = pymupdf.open(pdf)
    if len(doc) != len(celle):
        return None, "numero di pagine inatteso"
    out = []
    for i in range(len(doc)):
        one = pymupdf.open()
        one.insert_pdf(doc, from_page=i, to_page=i)
        pg = one[0]
        # ritaglia a destra fin dove arriva davvero l'inchiostro (righe corte = riquadro stretto)
        destra = max((pymupdf.Rect(r).x1 for _, r in pg.get_bboxlog() if not pymupdf.Rect(r).is_empty),
                     default=pg.rect.width)
        w = min(pg.rect.width, destra + BORDO)
        if w < pg.rect.width:
            pg.set_mediabox(pymupdf.Rect(0, 0, w, pg.rect.height))
        out.append((one.tobytes(garbage=3, deflate=True), pg.rect))
    doc.close()
    os.remove(pdf)
    return out, None


# ---------------------------------------------------------------- XML

def leggi(path):
    with gzip.open(path, "rb") as f:
        return ET.fromstring(f.read())


def scrivi(root, path):
    shutil.copy2(path, path + ".bak")
    fd, tmp = tempfile.mkstemp(suffix=".xopp", dir=os.path.dirname(os.path.abspath(path)))
    os.close(fd)
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        f.write('<?xml version="1.0" standalone="no"?>\n')
        f.write(ET.tostring(root, encoding="unicode"))
    shutil.copymode(path, tmp)
    os.replace(tmp, path)


def colore_hex(c):
    c = (c or "#000000ff").lstrip("#")
    return c[:6].upper() if len(c) >= 6 else "000000"


def intestazione(el):
    return (f'{MARCA} font="{el.get("font", "Sans")}" size={el.get("size", "12")} '
            f'color={el.get("color", "#000000ff")}\n')


def leggi_intestazione(testo):
    if not testo.startswith(MARCA):
        return None
    prima, _, resto = testo.partition("\n")
    font = re.search(r'font="([^"]*)"', prima)
    size = re.search(r"size=([\d.]+)", prima)
    col = re.search(r"color=(#[0-9a-fA-F]+)", prima)
    return {"font": font.group(1) if font else "Sans",
            "size": size.group(1) if size else "12",
            "color": col.group(1) if col else "#000000ff"}, resto


# ---------------------------------------------------------------- comandi

SPAZIO_TRA = 3.0   # pt lasciati tra un riquadro e quello spostato sotto


def _rett(el):
    return [float(el.get(k)) for k in ("left", "top", "right", "bottom")]


def _sovrapposti(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def evita_sovrapposizioni(page, nuovi):
    """Un riquadro appena impaginato che si sovrappone a un altro testo impaginato
    viene spostato subito sotto (dall'alto verso il basso). Restituisce quanti ne ha spostati."""
    fermi = [_rett(el) for el in page.iter("teximage") if el not in nuovi]
    spostati = 0
    for tex in sorted(nuovi, key=lambda e: (float(e.get("top")), float(e.get("left")))):
        r = _rett(tex)
        mosso = False
        while True:
            sopra = [f for f in fermi if _sovrapposti(r, f) and f[1] <= r[1] + 0.5]
            if not sopra:
                break
            dy = max(f[3] for f in sopra) + SPAZIO_TRA - r[1]
            r[1] += dy
            r[3] += dy
            mosso = True
        if mosso:
            tex.set("top", f"{r[1]:.4f}")
            tex.set("bottom", f"{r[3]:.4f}")
            spostati += 1
        fermi.append(r)
    return spostati


def rendi(path):
    root = leggi(path)
    trovati = []  # (layer, elemento, larghezza disponibile in pt LaTeX)
    destro = margine_destro()
    for page in root.findall("page"):
        W = float(page.get("width"))
        for layer in page.findall("layer"):
            for el in layer:
                if el.tag == "text" and el.text and ha_formule(el.text):
                    k = float(el.get("size", "12")) / DIM_BASE
                    disponibile = max(LARGHEZZA_MIN, W - destro - float(el.get("x")))
                    trovati.append((layer, el, disponibile / k, page))
    if not trovati:
        print("Nessun testo con $...$ o Markdown da impaginare.")
        return 0

    celle = [(el.text, colore_hex(el.get("color")), el.get("font", "Sans"), w) for _, el, w, _ in trovati]
    os.makedirs(os.path.expanduser("~/.cache"), exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.path.expanduser("~/.cache")) as tmp:
        pdfs, err = compila(celle, tmp)
        falliti = []
        if pdfs is None:
            # trova le celle con errori compilandole una per una
            pdfs = []
            for c in celle:
                r, e = compila([c], tmp)
                pdfs.append(r[0] if r else None)
                if not r:
                    falliti.append((c[0], e))

    fatti = 0
    nuovi = {}  # pagina -> [teximage appena creati]
    for (layer, el, _, page), res in zip(trovati, pdfs):
        if res is None:
            continue
        dati, rect = res
        k = float(el.get("size", "12")) / DIM_BASE
        x = float(el.get("x")) - BORDO * k
        y = float(el.get("y")) - BORDO * k
        tex = ET.Element("teximage", {
            "text": intestazione(el) + el.text,
            "left": f"{x:.4f}", "top": f"{y:.4f}",
            "right": f"{x + rect.width * k:.4f}", "bottom": f"{y + rect.height * k:.4f}",
        })
        tex.text = base64.b64encode(dati).decode("ascii")
        i = list(layer).index(el)
        layer.remove(el)
        layer.insert(i, tex)
        nuovi.setdefault(page, []).append(tex)
        fatti += 1

    spostati = sum(evita_sovrapposizioni(pg, lista) for pg, lista in nuovi.items())

    if fatti:
        scrivi(root, path)
    msg = f"Impaginati {fatti} riquadri."
    if spostati:
        msg += f" {spostati} spostati più in basso perché si sovrapponevano."
    if falliti:
        msg += "\n\nCon errori LaTeX (lasciati come testo):"
        for t, e in falliti:
            msg += f"\n• {t.strip()[:40]!r}: {e}"
    print(msg)
    return 0


def modifica(path, pagina):
    root = leggi(path)
    pagine = root.findall("page")
    if not 1 <= pagina <= len(pagine):
        raise Errore(f"Pagina {pagina} inesistente.")
    fatti = 0
    for layer in pagine[pagina - 1].findall("layer"):
        for i, el in enumerate(list(layer)):
            if el.tag != "teximage":
                continue
            info = leggi_intestazione(el.get("text", ""))
            if not info:
                continue
            meta, testo = info
            k = float(meta["size"]) / DIM_BASE
            t = ET.Element("text", {
                "font": meta["font"], "size": meta["size"],
                "x": f"{float(el.get('left')) + BORDO * k:.4f}",
                "y": f"{float(el.get('top')) + BORDO * k:.4f}",
                "color": meta["color"],
            })
            t.text = testo
            layer.remove(el)
            layer.insert(i, t)
            fatti += 1
    if not fatti:
        print("Nessun testo LaTeX da riportare a testo in questa pagina.")
        return 0
    scrivi(root, path)
    print(f"{fatti} riquadri riportati a testo: modificali con la T.")
    return 0


def riquadro(font, size, colore, larghezza, uscita, passo=None):
    """Impagina un solo riquadro (testo da stdin) per la versione modificata di Xournal++.

    Scrive il PDF in `uscita` e stampa "SCOSTAMENTO LARGHEZZA ALTEZZA" in punti di Xournal++
    (il riquadro va messo in x - SCOSTAMENTO, y - SCOSTAMENTO). Se il testo non ha né formule
    né Markdown stampa "NIENTE"; in caso di errore LaTeX esce con 1 e stampa l'errore.
    """
    testo = sys.stdin.read()
    if not ha_formule(testo):
        print("NIENTE")
        return 0
    global INTERLINEA
    k = float(size) / DIM_BASE
    if passo is not None:
        INTERLINEA = float(passo) / k
    cella = (testo, colore_hex(colore), font, max(LARGHEZZA_MIN, float(larghezza)) / k)
    os.makedirs(os.path.expanduser("~/.cache"), exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.path.expanduser("~/.cache")) as tmp:
        pdfs, err = compila([cella], tmp)
    if pdfs is None:
        print(err)
        return 1
    dati, rect = pdfs[0]
    with open(uscita, "wb") as f:
        f.write(dati)
    risposta = f"{BORDO * k:.4f} {rect.width * k:.4f} {rect.height * k:.4f}"
    if INTERLINEA:
        # righe sulla griglia: la prima linea di base è a 0,7 righe dal bordo in alto (se la prima
        # riga ha una formula alta, la riga scende di righe intere e il riquadro non sale)
        risposta += f" {(BORDO + 0.7 * INTERLINEA) * k:.4f}"
    print(risposta)
    return 0


def main():
    a = sys.argv[1:]
    try:
        if len(a) in (6, 7) and a[0] == "riquadro":
            return riquadro(*a[1:])
        if len(a) == 2 and a[0] == "rendi":
            return rendi(a[1])
        if len(a) == 3 and a[0] == "modifica":
            return modifica(a[1], int(a[2]))
    except Errore as e:
        print(f"Errore: {e}", file=sys.stderr)
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
