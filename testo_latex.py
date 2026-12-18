#!/usr/bin/env python3
"""
testo_latex.py — testo "alla Jupyter" in Xournal++.

  rendi  file.xopp           i riquadri di testo (strumento T) che contengono $...$
                             diventano testo LaTeX impaginato, stessa posizione,
                             colore e dimensione.
  modifica file.xopp PAGINA  sulla pagina indicata (da 1) gli oggetti creati da "rendi"
                             tornano riquadri di testo normali da modificare con la T.

Nel testo:  $...$ formula in linea,  $$...$$ formula centrata,  ogni riga resta una riga.
Fuori dalle formule i caratteri % & # _ ^ sono scritti così come sono.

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

FLATPAK_ID = "com.github.xournalpp.xournalpp"
MARCA = "% testo-xpp"          # prima riga del sorgente degli oggetti creati da qui
DIM_BASE = 10.0                # pdflatex compone a 10pt; si scala a size/10
BORDO = 1.0                    # bordo (pt) lasciato da standalone
CM = 28.3465                   # punti per centimetro
LARGHEZZA_MIN = 60.0           # larghezza minima (pt) del testo prima di andare a capo

PREAMBOLO_LATEX = r"""\documentclass[crop, border={%gpt %gpt 400pt %gpt}, multi=cella]{standalone}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{xcolor}
\setlength{\parindent}{0pt}
\renewcommand{\arraystretch}{1.25}
\newenvironment{cella}[3]{\color[HTML]{#1}}{}
""" % (BORDO, BORDO, BORDO)

PREAMBOLO_TESTO = r"""\documentclass[crop, border={%gpt %gpt 400pt %gpt}, multi=cella]{standalone}
\usepackage{amsmath}
\usepackage{unicode-math}
\usepackage{xcolor}
\setmathfont{latinmodern-math.otf}
\setlength{\parindent}{0pt}
\renewcommand{\arraystretch}{1.25}
\newenvironment{cella}[3]{\color[HTML]{#1}#2}{}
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
    """Per ogni nome di carattere di Xournal++ trova (dentro il Flatpak, dove gira Xournal++)
    il nome completo del carattere normale e di quello corsivo, e se ha le lettere greche."""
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
  echo "$n|$i|${g:+1}|$b"
done"""
    r = subprocess.run(["flatpak", "run", "--command=sh", FLATPAK_ID, "-c", script, "sh"] + schemi,
                       capture_output=True, text=True, errors="replace")
    righe = [l for l in r.stdout.splitlines() if "|" in l]
    out = {}
    for nome, schema, riga in zip(nomi, schemi, righe):
        normale, corsivo, greco, grassetto = (riga.split("|") + ["", "", "", ""])[:4]
        finto = ":bold" in schema and "bold" not in normale.lower()
        normale = normale or "DejaVu Sans"
        out[nome] = (normale, corsivo or normale, greco == "1", finto, grassetto or normale)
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


# ---------------------------------------------------------------- testo -> LaTeX

FORMULA = re.compile(r"(\$\$.+?\$\$|(?<!\\)\$.+?(?<!\\)\$)", re.S)


PAROLA_LUNGA = re.compile(r"(?<![\\\w])([^\W_]{25,})")


def spezzabile(m):
    """Parola lunghissima: permette l'a capo fra le lettere, ma solo se non c'è altro modo."""
    return r"\penalty5000\hspace{0pt}".join(m.group(1))


def escape_testo(s):
    s = PAROLA_LUNGA.sub(spezzabile, s)
    s = re.sub(r"(?<!\\)([%&#_])", r"\\\1", s)
    s = re.sub(r"(?<!\\)\^", r"\\^{}", s)
    return s


DISPLAY = re.compile(r"(?<!\\)\$\$(.+?)(?<!\\)\$\$", re.S)
SEGNAPOSTO = re.compile(r"\x00(\d+)\x01")


TITOLO = re.compile(r"^\s*(#{1,6})\s+(.*?)\s*#*\s*$")
# dimensione (rispetto al testo) e spazio sopra dei titoli, come in Jupyter
TITOLI = {1: (1.85, 0.9), 2: (1.525, 0.8), 3: (1.285, 0.7), 4: (1.0, 0.6), 5: (0.9, 0.5), 6: (0.85, 0.5)}


def titolo(livello, testo, primo):
    scala, sopra = TITOLI[livello]
    dim = DIM_BASE * scala
    spazio = "" if primo else f"\\vspace{{{sopra}em}}"
    return (f"{spazio}{{\\fontsize{{{dim:.2f}pt}}{{{dim * 1.25:.2f}pt}}\\selectfont\\bfseries "
            + paragrafo(testo) + "}\\vspace{0.25em}")


def paragrafo(riga):
    pezzi = FORMULA.split(riga)
    out = []
    for i, p in enumerate(pezzi):
        out.append(escape_testo(p) if i % 2 == 0 else p)
    return "".join(out) + r"\par"


def corpo_latex(testo, larghezza):
    """Testo che va a capo da solo entro `larghezza` punti (unità LaTeX).

    Ogni riga scritta è un paragrafo (Invio = nuovo paragrafo); ogni $$...$$ è una
    formula centrata su una riga sua, come in Jupyter (anche se sta in mezzo a una
    riga o occupa più righe); le righe vuote danno spazio verticale.
    """
    blocchi = []

    def metti(m):
        blocchi.append(" ".join(m.group(1).split()))
        return f"\x00{len(blocchi) - 1}\x01"

    testo = DISPLAY.sub(metti, testo)
    righe = []
    for riga in testo.split("\n"):
        if not riga.strip():
            righe.append(r"\vspace{0.6\baselineskip}")
            continue
        m = TITOLO.match(riga)
        if m and "\x00" not in riga:
            righe.append(titolo(len(m.group(1)), m.group(2), not righe))
            continue
        pezzi = SEGNAPOSTO.split(riga)
        for i, p in enumerate(pezzi):
            if i % 2:
                righe.append(r"{\centering $\displaystyle " + blocchi[int(p)] + r"$\par}")
            elif p.strip():
                righe.append(paragrafo(p.strip() if len(pezzi) > 1 else p))
    return (f"\\begin{{minipage}}[t]{{{larghezza:.2f}pt}}\\raggedright\n"
            + "\n".join(righe) + "\n\\end{minipage}")


def ha_formule(testo):
    """Il riquadro va impaginato: ha formule $...$ oppure titoli # in stile Markdown."""
    return FORMULA.search(testo) is not None or any(TITOLO.match(r) for r in testo.split("\n"))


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
        return PREAMBOLO_LATEX + personale(), [("", "") for _ in celle]
    conteggio = {}
    for c in celle:
        conteggio[c[2]] = conteggio.get(c[2], 0) + 1
    nomi = sorted(conteggio)
    caratteri = risolvi_caratteri(nomi)
    righe, argomenti = [], {}
    for k, nome in enumerate(nomi):
        normale, _, _, finto, grassetto = caratteri[nome]
        sg = sigla(k)
        opz = ["FakeBold=2"] if finto else []
        # grassetto per i titoli #: quello vero del carattere, o finto se non esiste
        opz.append(f"BoldFont={{{grassetto}}}" if grassetto != normale else "BoldFeatures={FakeBold=2}")
        opz = ", ".join(opz)
        righe.append(f"\\newfontfamily\\carattere{sg}{{{normale}}}[{opz}]")
        argomenti[nome] = (f"\\carattere{sg}", "")
    principale = max(nomi, key=lambda n: conteggio[n])
    normale, corsivo, greco, _, _ = caratteri[principale]
    alfabeti = "latin,Latin,greek,Greek" if greco else "latin,Latin"
    righe += [
        f"\\setmathfont{{{normale}}}[range={{up/{{{alfabeti},num}}}}]",
        f"\\setmathfont{{{corsivo}}}[range={{it/{{{alfabeti}}}->up}}]",
    ]
    return PREAMBOLO_TESTO + "\n".join(righe) + "\n" + personale(), [argomenti[c[2]] for c in celle]


def compila(celle, cartella, modo=None):
    """celle: lista di (testo, colore_hex, carattere). Restituisce ([(pdf, rect)], None) o (None, errore)."""
    modo = modo or modo_carattere()
    pre, args = prepara(celle, modo)
    tex = pre + "\n\\begin{document}\n" + "".join(
        f"\\begin{{cella}}{{{col}}}{{{a[0]}}}{{{a[1]}}}\n{corpo_latex(t, w)}\n\\end{{cella}}\n"
        for (t, col, _, w), a in zip(celle, args)
    ) + "\\end{document}\n"
    with open(os.path.join(cartella, "celle.tex"), "w", encoding="utf-8") as f:
        f.write(tex)
    motore = "xelatex" if modo == "testo" else "pdflatex"
    cmd = ["flatpak", "run", "--command=" + motore, FLATPAK_ID,
           "-interaction=nonstopmode", "-halt-on-error", "celle.tex"]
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
        print("Nessun testo con $...$ da impaginare.")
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
    print(f"{fatti} riquadri riportati a testo: modificali con la T, poi Ctrl+Alt+R.")
    return 0


def main():
    a = sys.argv[1:]
    try:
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
