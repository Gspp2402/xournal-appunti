#!/usr/bin/env python3
"""
applica.py — applica a un file Xournal++ (.xopp) i "segnali" disegnati sopra il PDF.

  MAGENTA  (#FF00FE, "CANCELLA PDF" nella tavolozza)  qualsiasi tratto o rettangolo:
           cancella DAVVERO dal PDF testo, immagini e grafica dentro il suo riquadro
           (redazione: il testo sparisce anche da ricerca e selezione).

  ARANCIONE  (#FF7F01, pulsante "Sposta PDF")  un rettangolo e poi una linea che
           comincia dentro il rettangolo: quello che c'è nel PDF dentro il rettangolo
           (e gli appunti tutti contenuti lì) si sposta di quanto è lunga la linea,
           anche su un'altra pagina: una linea che esce dal bordo basso continua in
           quella dopo, dal bordo alto in quella prima, come se fossero attaccate.
           Il pezzo resta dentro la pagina di arrivo e ciò che c'era lì resta sotto.

Il PDF originale non viene mai toccato: si crea "<nome> - modificato.pdf" accanto
all'originale (le volte successive si aggiorna quello). Prima di riscrivere, il
.xopp viene copiato in "<file>.xopp.bak" e il PDF modificato (se esiste già)
in "<nome> - modificato.pdf.bak": per tornare indietro rinomina ENTRAMBI.

Uso:  applica.py documento.xopp [copia.xopp]
      copia.xopp: ci scrive il documento com'era prima, ma senza i segnali
      (la usa Xournal++ per annullare con Ctrl+Z).
"""

import gzip
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter

import pymupdf

COL_CANCELLA = "ff00fe"
COL_SPOSTA = "ff7f01"
SEGNALI = (COL_CANCELLA, COL_SPOSTA)
TOLLERANZA = 15  # punti: con la griglia attiva la linea può cominciare appena fuori dal rettangolo
SUFFISSO = " - modificato.pdf"


class Errore(Exception):
    pass


# ---------------------------------------------------------------- utilità XML

def colore(el):
    c = (el.get("color") or "").lstrip("#").lower()
    return c[:6]


def punti(stroke):
    v = [float(t) for t in (stroke.text or "").split()]
    return list(zip(v[0::2], v[1::2]))


def bbox_stroke(stroke):
    p = punti(stroke)
    if not p:
        return None
    xs = [a for a, _ in p]
    ys = [b for _, b in p]
    w = float(stroke.get("width", "1").split()[0]) / 2
    return (min(xs) - w, min(ys) - w, max(xs) + w, max(ys) + w)


def sposta_elemento(el, dy, dx=0.0):
    if el.tag == "stroke":
        p = punti(el)
        el.text = " ".join(f"{x + dx:.6g} {y + dy:.6g}" for x, y in p)
    else:
        for k, d in (("y", dy), ("top", dy), ("bottom", dy), ("x", dx), ("left", dx), ("right", dx)):
            if d and el.get(k) is not None:
                el.set(k, f"{float(el.get(k)) + d:.6g}")


def riquadro_elemento(el):
    """Riquadro di un appunto; di un testo si conosce solo il punto in alto a sinistra."""
    if el.tag == "stroke":
        p = punti(el)
        return (min(a for a, _ in p), min(b for _, b in p),
                max(a for a, _ in p), max(b for _, b in p)) if p else None
    if el.tag == "text":
        x, y = float(el.get("x")), float(el.get("y"))
        return x, y, x, y
    if el.get("left") is not None:
        return tuple(float(el.get(k)) for k in ("left", "top", "right", "bottom"))
    return None


def al_centro(r, x, y):
    return abs(x - (r[0] + r[2]) / 2) < 0.05 and abs(y - (r[1] + r[3]) / 2) < 0.05


def abbina_spostamenti(tratti, i, misure):
    """Rettangoli e linee arancioni della pagina i -> [(rettangolo, pagina di arrivo, dx, dy)].

    misure = [(larghezza, altezza)] di tutte le pagine; dx, dy portano dalle coordinate della
    pagina i a quelle della pagina di arrivo.

    Stessa regola di SegniPdf::spostamenti (C++), che fa l'anteprima: tenerle uguali.
    """
    xw, xh = misure[i]
    liberi, out = [], []
    for p in tratti:
        if len(p) > 2:
            r = (max(0.0, min(a for a, _ in p)), max(0.0, min(b for _, b in p)),
                 min(xw, max(a for a, _ in p)), min(xh, max(b for _, b in p)))
            if r[2] - r[0] >= 3 and r[3] - r[1] >= 3:
                liberi.append(r)
        elif len(p) == 2:
            (x, y), (x2, y2) = p
            centrati = [m[0] for m in out if al_centro(m[0], x, y)]  # pezzo ripreso: vale l'ultima linea
            for r in [r for r in reversed(liberi) if al_centro(r, x, y)] + centrati[-1:] + liberi[::-1]:
                if r[0] - TOLLERANZA <= x <= r[2] + TOLLERANZA and r[1] - TOLLERANZA <= y <= r[3] + TOLLERANZA:
                    if r in liberi:
                        liberi.remove(r)
                    out = [m for m in out if m[0] is not r]
                    j = i
                    while y2 < 0 and j > 0:
                        j -= 1
                        y2 += misure[j][1]
                    while y2 > misure[j][1] and j + 1 < len(misure):
                        y2 -= misure[j][1]
                        j += 1
                    aw, ah = misure[j]
                    out.append((r, j, max(-r[0], min(aw - r[2], x2 - x)), max(-r[1], min(ah - r[3], y2 - y))))
                    break
            else:
                raise Errore("Sposta PDF: c'è una linea che non comincia dentro un rettangolo. "
                             "Toglila con Ctrl+Z o con la gomma e riprova.")
    if liberi:
        raise Errore("Sposta PDF: c'è un rettangolo non ancora spostato. Premi di nuovo Sposta PDF e trascina "
                     "il pezzo dove deve andare (oppure toglilo con Ctrl+Z).")
    return out


def numero_pagina(bg):
    m = re.match(r"\d+", bg.get("pageno", ""))
    if not m:
        raise Errore("Sfondo PDF senza numero di pagina.")
    return int(m.group())


# ---------------------------------------------------------------- PDF

def trova_pdf(root, xopp_path):
    for bg in root.iter("background"):
        if bg.get("type") == "pdf" and bg.get("filename"):
            nome = bg.get("filename")
            dominio = bg.get("domain", "absolute")
            cartella = os.path.dirname(os.path.abspath(xopp_path))
            candidati = [nome] if os.path.isabs(nome) else []
            candidati += [os.path.join(cartella, nome),
                          os.path.join(cartella, os.path.basename(nome))]
            if dominio == "attach":
                candidati.insert(0, os.path.abspath(xopp_path) + "." + nome)
            for c in candidati:
                if os.path.isfile(c):
                    return c
            raise Errore(f"PDF di sfondo non trovato: {nome}")
    raise Errore("Il documento non ha un PDF come sfondo.")


def rect_pdf(r, sx, sy, pagina):
    x0, y0, x1, y1 = r
    rr = pymupdf.Rect(x0 * sx, y0 * sy, x1 * sx, y1 * sy) & pagina.rect
    # coordinate Xournal = pagina visualizzata; la redazione vuole quelle non ruotate
    return rr * pagina.derotation_matrix


def copia_pagina(doc, idx):
    """Copia indipendente della pagina, in fondo al documento; restituisce il suo indice."""
    doc.fullcopy_page(idx)
    return len(doc) - 1


def cancella_su(doc, idx, riquadri, sx, sy):
    """Redazione vera: rimuove testo, immagini e grafica nei riquadri (coord. Xournal)."""
    p = doc[idx]
    for r in riquadri:
        p.add_redact_annot(rect_pdf(r, sx, sy, p), fill=(1, 1, 1))
    p.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS,
                       graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED)


def _numeri(s):
    return [float(v) for v in re.findall(r"-?[\d.]+", s)]


def _risorse(doc, xref):
    """Dizionario /Resources della pagina, anche se ereditato dal nodo padre."""
    while xref:
        tipo, val = doc.xref_get_key(xref, "Resources")
        if tipo != "null":
            return val
        tipo, par = doc.xref_get_key(xref, "Parent")
        xref = int(par.split()[0]) if tipo == "xref" else 0
    return "<<>>"


def _box(doc, idx):
    """Riquadro visibile della pagina in coordinate PDF (y verso l'alto)."""
    p = doc[idx]
    if p.rotation:
        raise Errore(f"Pagina {idx + 1} ruotata: Sposta PDF non è supportato.")
    xref = p.xref
    tipo, box = doc.xref_get_key(xref, "CropBox")
    if tipo == "null":
        box = p.mediabox  # Rect in coordinate PDF non capovolte
        bx0, by0, bx1, by1 = box.x0, box.y0, box.x1, box.y1
        tipo, mb = doc.xref_get_key(xref, "MediaBox")
        if tipo != "null":
            bx0, by0, bx1, by1 = _numeri(mb)[:4]
    else:
        bx0, by0, bx1, by1 = _numeri(box)[:4]
    return bx0, by0, bx1, by1


def _come_form(doc, idx):
    """Il contenuto della pagina come Form XObject; restituisce il suo xref."""
    bx0, by0, bx1, by1 = _box(doc, idx)
    form = doc.get_new_xref()
    doc.update_object(form, (f"<< /Type /XObject /Subtype /Form "
                             f"/BBox [{bx0:g} {by0:g} {bx1:g} {by1:g}] "
                             f"/Resources {_risorse(doc, doc.page_xref(idx))} >>"))
    doc.update_stream(form, doc[idx].read_contents())
    return form


def _togli_testo(doc, idx, da_togliere):
    """Toglie dal PDF le parole per cui da_togliere(rettangolo) è vero, senza toccare il resto.

    Il ritaglio basta per non vederle, ma la ricerca e la selezione le troverebbero ancora.
    La striscia sottile a metà parola non tocca le righe vicine.
    """
    p = doc[idx]
    trovate = False
    for w in p.get_text("words", clip=p.rect):
        r = pymupdf.Rect(w[:4])
        # il riquadro è più alto delle lettere (interlinea): conta la parte centrale
        if da_togliere(pymupdf.Rect(r.x0, r.y0 + r.height * 0.3, r.x1, r.y1 - r.height * 0.25)):
            m, s = (r.y0 + r.y1) / 2, r.height * 0.05
            p.add_redact_annot(pymupdf.Rect(r.x0, m - s, r.x1, m + s), fill=False)
            trovate = True
    if trovate:
        p.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)


def sposta_tra(doc, mosse, scala):
    """Sposta pezzi di pagina, nella stessa o in un'altra, sul posto.

    mosse = [(da, rettangolo, a, dx, dy)]: indici delle pagine nel PDF, il resto in coordinate
    Xournal; scala[indice] = (sx, sy), punti PDF per unità Xournal.
    """
    pagine = {da for da, *_ in mosse} | {a for _, _, a, _, _ in mosse}
    box = {i: _box(doc, i) for i in pagine}
    rett = [pymupdf.Rect(r[0] * scala[da][0], r[1] * scala[da][1], r[2] * scala[da][0], r[3] * scala[da][1])
            for da, r, *_ in mosse]

    def re_pdf(r, i):
        bx0, _, _, by1 = box[i]
        return f"{bx0 + r.x0:g} {by1 - r.y1:g} {r.width:g} {r.height:g} re"

    # prima si estrae tutto dalle pagine com'erano: una copia per ogni pezzo, con dentro solo il testo
    # di quel pezzo (le copie spariscono con select)
    pezzi = []
    for (da, *_), r in zip(mosse, rett):
        i = copia_pagina(doc, da)
        _togli_testo(doc, i, lambda w, r=r: not w.intersects(r))
        pezzi.append(_come_form(doc, i))

    for i in pagine:
        via = [r for (da, *_), r in zip(mosse, rett) if da == i]
        if via:
            _togli_testo(doc, i, lambda w: any(r.contains(w) for r in via))
        voci = [f"/Fondo {_come_form(doc, i)} 0 R"]
        # fondo senza i pezzi: un ritaglio per rettangolo, così vale anche se si sovrappongono
        bx0, by0, bx1, by1 = box[i]
        pagina = f"{bx0:g} {by0:g} {bx1 - bx0:g} {by1 - by0:g} re"
        cmd = ["q " + " ".join(f"{pagina} {re_pdf(r, i)} W* n" for r in via) + " /Fondo Do Q"]
        for n, ((da, _, a, dx, dy), r) in enumerate(zip(mosse, rett)):
            if a != i:
                continue
            (dx0, _, _, dy1), (sx, sy), (tx, ty) = box[da], scala[da], scala[i]
            kx, ky = tx / sx, ty / sy
            cmd.append(f"q {kx:.6f} 0 0 {ky:.6f} {bx0 + dx * tx - dx0 * kx:.4f} {by1 - dy * ty - dy1 * ky:.4f} cm "
                       f"{re_pdf(r, da)} W n /Pezzo{n} Do Q")
            voci.append(f"/Pezzo{n} {pezzi[n]} 0 R")
        contenuto = doc.get_new_xref()
        doc.update_object(contenuto, "<<>>")
        doc.update_stream(contenuto, "\n".join(cmd).encode())
        xref = doc.page_xref(i)
        doc.xref_set_key(xref, "Resources", f"<< /XObject << {' '.join(voci)} >> >>")
        doc.xref_set_key(xref, "Contents", f"{contenuto} 0 R")


def sposta_appunti(pagine, mosse):
    """Gli appunti tutti dentro un rettangolo seguono il pezzo; mosse = [(da, rettangolo, a, dx, dy)]."""
    arrivi = []
    for da, page in enumerate(pagine):
        for nl, layer in enumerate(page.findall("layer")):
            for el in list(layer):
                b = riquadro_elemento(el)
                for d, r, a, dx, dy in mosse:
                    if d == da and b and r[0] <= b[0] and r[1] <= b[1] and b[2] <= r[2] and b[3] <= r[3]:
                        sposta_elemento(el, dy, dx)
                        if a != da:
                            layer.remove(el)
                            arrivi.append((a, nl, el))
                        break
    for a, nl, el in arrivi:
        livelli = pagine[a].findall("layer") or [ET.SubElement(pagine[a], "layer")]
        livelli[min(nl, len(livelli) - 1)].append(el)


# ---------------------------------------------------------------- principale

def su_pdf(page):
    bg = page.find("background")
    return bg is not None and bg.get("type") == "pdf"


def pagina_bianca(doc, page, i):
    """Un pezzo arriva su una pagina bianca di Xournal++: diventa una pagina PDF bianca, grande uguale."""
    bg = page.find("background")
    if bg is None or bg.get("type") != "solid" or bg.get("style") != "plain" \
            or not (bg.get("color") or "").lower().startswith(("#ffffff", "white")):
        raise Errore(f"Sposta PDF: la pagina {i + 1} non è del PDF e ha uno sfondo a righe, a quadretti o "
                     "colorato, che andrebbe perso. Sposta su una pagina del PDF o su una bianca.")
    bg.attrib.clear()
    bg.set("type", "pdf")
    doc.new_page(-1, float(page.get("width")), float(page.get("height")))
    return len(doc) - 1


def scrivi_xopp(root, xopp_path, permessi_da):
    """Scrive il .xopp in modo atomico."""
    fd, tmp_x = tempfile.mkstemp(suffix=".xopp", dir=os.path.dirname(os.path.abspath(xopp_path)))
    os.close(fd)
    with gzip.open(tmp_x, "wt", encoding="utf-8") as f:
        f.write('<?xml version="1.0" standalone="no"?>\n')
        f.write(ET.tostring(root, encoding="unicode"))
    shutil.copymode(permessi_da, tmp_x)
    os.replace(tmp_x, xopp_path)


def copia_senza_segnali(dati, copia, permessi_da):
    root = ET.fromstring(dati)
    for layer in root.iter("layer"):
        for el in list(layer):
            if el.tag == "stroke" and colore(el) in SEGNALI:
                layer.remove(el)
    scrivi_xopp(root, copia, permessi_da)


def applica(xopp_path, copia=None):
    with gzip.open(xopp_path, "rb") as f:
        dati = f.read()
    if copia:
        copia_senza_segnali(dati, copia, xopp_path)
    root = ET.fromstring(dati)
    pdf_path = trova_pdf(root, xopp_path)

    if pdf_path.endswith(SUFFISSO):
        out_path = pdf_path
    else:
        out_path = pdf_path[:-4] + SUFFISSO if pdf_path.lower().endswith(".pdf") \
            else pdf_path + SUFFISSO

    doc = pymupdf.open(pdf_path)
    ordine, n_pagine = [], len(doc)
    # Una pagina duplicata in Xournal++ usa la stessa pagina del PDF (anche se nel PDF compare con due
    # numeri: doc.select ripete l'oggetto): si conta l'oggetto, non il numero
    usi = Counter()
    for bg in root.iterfind("page/background"):
        if bg.get("type") == "pdf" and 0 < numero_pagina(bg) <= n_pagine:
            usi[doc.page_xref(numero_pagina(bg) - 1)] += 1
    pagine = root.findall("page")
    misure = [(float(p.get("width")), float(p.get("height"))) for p in pagine]
    cancella, mosse = {}, []
    for i, page in enumerate(pagine):
        magenta, arancioni = [], []
        for layer in page.findall("layer"):
            for el in list(layer):
                if el.tag != "stroke" or colore(el) not in SEGNALI:
                    continue
                layer.remove(el)
                if not punti(el):
                    continue
                if colore(el) == COL_CANCELLA:
                    magenta.append(bbox_stroke(el))
                else:
                    arancioni.append(punti(el))
        if (magenta or arancioni) and not su_pdf(page):
            print("Attenzione: segnali su una pagina senza PDF ignorati.", file=sys.stderr)
            continue
        if magenta:
            cancella[i] = magenta
        mosse += [(i, r, a, dx, dy) for r, a, dx, dy in abbina_spostamenti(arancioni, i, misure)]
    n_canc, n_mosse = sum(map(len, cancella.values())), len(mosse)
    toccate = set(cancella) | {m[0] for m in mosse} | {m[2] for m in mosse}

    indice, scala = {}, {}  # pagina di Xournal -> pagina del PDF; pagina del PDF -> punti per unità
    for i, page in enumerate(pagine):
        if su_pdf(page):
            idx = numero_pagina(page.find("background")) - 1
            if not 0 <= idx < n_pagine:
                raise Errore(f"Pagina PDF {idx + 1} inesistente.")
            if i in toccate and usi[doc.page_xref(idx)] > 1:
                idx = copia_pagina(doc, idx)  # le altre pagine uguali devono restare com'erano
        elif i in toccate:
            idx = pagina_bianca(doc, page, i)
        else:
            continue
        indice[i] = idx
        r = doc[idx].rect
        scala[idx] = (r.width / misure[i][0], r.height / misure[i][1])
    for i, riquadri in cancella.items():
        cancella_su(doc, indice[i], riquadri, *scala[indice[i]])
    if mosse:
        sposta_tra(doc, [(indice[da], r, indice[a], dx, dy) for da, r, a, dx, dy in mosse], scala)
        sposta_appunti(pagine, mosse)

    primo_bg = True
    for i, page in enumerate(pagine):
        if i not in indice:
            continue
        bg = page.find("background")
        ordine.append(indice[i])

        # punta al nuovo PDF, pagina per pagina in ordine
        for k in list(bg.attrib):
            if k in ("domain", "filename"):
                del bg.attrib[k]
        bg.set("pageno", f"{len(ordine)}ll")
        if primo_bg:
            bg.set("domain", "absolute")
            bg.set("filename", os.path.abspath(out_path))
            primo_bg = False

    if n_canc == n_mosse == 0:
        print("Nessun segnale trovato: niente da fare.")
        return 0

    # scrivi PDF (via file temporaneo: il sorgente può essere lo stesso file)
    fd, tmp_pdf = tempfile.mkstemp(suffix=".pdf", dir=os.path.dirname(out_path))
    os.close(fd)
    doc.select(ordine)
    doc.save(tmp_pdf, garbage=3, deflate=True)
    doc.close()
    if os.path.exists(out_path):
        shutil.copy2(out_path, out_path + ".bak")  # stato precedente, coppia di <file>.xopp.bak
        shutil.copymode(out_path, tmp_pdf)
    else:
        os.chmod(tmp_pdf, 0o644)
    os.replace(tmp_pdf, out_path)

    # scrivi .xopp con copia di sicurezza
    shutil.copy2(xopp_path, xopp_path + ".bak")
    scrivi_xopp(root, xopp_path, xopp_path)

    print(f"Fatto: {n_canc} cancellazioni, {n_mosse} spostamenti. PDF: {out_path}")
    return 0


def main():
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        return 2
    try:
        return applica(*sys.argv[1:])
    except Errore as e:
        print(f"Errore: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
