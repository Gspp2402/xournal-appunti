#!/usr/bin/env python3
"""
applica.py — applica a un file Xournal++ (.xopp) i "segnali" disegnati sopra il PDF.

  MAGENTA  (#FF00FE, "CANCELLA PDF" nella tavolozza)  qualsiasi tratto o rettangolo:
           cancella DAVVERO dal PDF testo, immagini e grafica dentro il suo riquadro
           (redazione: il testo sparisce anche da ricerca e selezione).

  CIANO    (#00FEFF, "SPAZIO PDF" nella tavolozza)  una linea (di solito verticale):
           apre uno spazio vuoto nel PDF. Il punto più in alto della linea è dove
           si apre lo spazio, la sua altezza è quanto spazio aggiungere.
           Tutto ciò che sta sotto (PDF e tuoi appunti) scende.

Il PDF originale non viene mai toccato: si crea "<nome> - modificato.pdf" accanto
all'originale (le volte successive si aggiorna quello). Prima di riscrivere, il
.xopp viene copiato in "<file>.xopp.bak" e il PDF modificato (se esiste già)
in "<nome> - modificato.pdf.bak": per tornare indietro rinomina ENTRAMBI.

Uso:  applica.py documento.xopp
"""

import gzip
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

import pymupdf

COL_CANCELLA = "ff00fe"
COL_SPAZIO = "00feff"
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


def top_elemento(el):
    """Coordinata y più alta (minima) di un elemento del layer."""
    if el.tag == "stroke":
        p = punti(el)
        return min(b for _, b in p) if p else None
    if el.tag == "text":
        return float(el.get("y"))
    if el.get("top") is not None:
        return float(el.get("top"))
    return None


def sposta_elemento(el, dy):
    if el.tag == "stroke":
        p = punti(el)
        el.text = " ".join(f"{x:.6g} {y + dy:.6g}" for x, y in p)
    elif el.tag == "text":
        el.set("y", f"{float(el.get('y')) + dy:.6g}")
    else:
        for k in ("top", "bottom"):
            if el.get(k) is not None:
                el.set(k, f"{float(el.get(k)) + dy:.6g}")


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


def spazi_su(doc, idx, spazi):
    """Apre spazi vuoti nella pagina, sul posto (spazi in punti PDF, y dall'alto).

    Il contenuto originale diventa un Form XObject (scritto una sola volta) che
    viene disegnato più volte, ritagliato a fasce e spostato verso il basso.
    """
    p = doc[idx]
    if p.rotation:
        raise Errore(f"Pagina {idx + 1} ruotata: inserimento spazio non supportato.")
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
    H = by1 - by0

    form = doc.get_new_xref()
    doc.update_object(form, (f"<< /Type /XObject /Subtype /Form "
                             f"/BBox [{bx0:g} {by0:g} {bx1:g} {by1:g}] "
                             f"/Resources {_risorse(doc, xref)} >>"))
    doc.update_stream(form, p.read_contents())

    tagli = sorted((max(0.0, min(H, y)), h) for y, h in spazi)
    cmd, inizio, scarto = [], 0.0, 0.0
    for y, h in tagli + [(H, 0.0)]:
        if y > inizio:
            # fascia [inizio, y] (dall'alto) -> spostata in basso di `scarto`
            cmd.append(f"q 1 0 0 1 0 {-scarto:g} cm "
                       f"{bx0:g} {by1 - y:g} {bx1 - bx0:g} {y - inizio:g} re W n "
                       f"/Fx Do Q")
        inizio, scarto = y, scarto + h
    contenuto = doc.get_new_xref()
    doc.update_object(contenuto, "<<>>")
    doc.update_stream(contenuto, "\n".join(cmd).encode())

    nuovo_box = f"[{bx0:g} {by0 - scarto:g} {bx1:g} {by1:g}]"
    doc.xref_set_key(xref, "MediaBox", nuovo_box)
    doc.xref_set_key(xref, "CropBox", nuovo_box)
    for k in ("TrimBox", "BleedBox", "ArtBox"):
        doc.xref_set_key(xref, k, "null")
    doc.xref_set_key(xref, "Resources", f"<< /XObject << /Fx {form} 0 R >> >>")
    doc.xref_set_key(xref, "Contents", f"{contenuto} 0 R")


# ---------------------------------------------------------------- principale

def applica(xopp_path):
    with gzip.open(xopp_path, "rb") as f:
        dati = f.read()
    root = ET.fromstring(dati)
    pdf_path = trova_pdf(root, xopp_path)

    if pdf_path.endswith(SUFFISSO):
        out_path = pdf_path
    else:
        out_path = pdf_path[:-4] + SUFFISSO if pdf_path.lower().endswith(".pdf") \
            else pdf_path + SUFFISSO

    doc = pymupdf.open(pdf_path)
    ordine, toccate = [], set()
    n_canc = n_spazi = 0
    primo_bg = True

    for page in root.findall("page"):
        bg = page.find("background")
        xw, xh = float(page.get("width")), float(page.get("height"))
        layers = page.findall("layer")

        cancella, spazi = [], []
        for layer in layers:
            for el in list(layer):
                if el.tag != "stroke":
                    continue
                c = colore(el)
                if c not in (COL_CANCELLA, COL_SPAZIO):
                    continue
                bb = bbox_stroke(el)
                layer.remove(el)
                if bb is None:
                    continue
                if c == COL_CANCELLA:
                    cancella.append(bb)
                else:
                    # spessore del tratto escluso: conta la geometria della linea
                    p = punti(el)
                    y0, y1 = min(b for _, b in p), max(b for _, b in p)
                    if y1 - y0 >= 2:
                        spazi.append((y0, y1 - y0))

        if bg is None or bg.get("type") != "pdf":
            if cancella or spazi:
                print(f"Attenzione: segnali su una pagina senza PDF ignorati.", file=sys.stderr)
            continue

        idx = numero_pagina(bg) - 1
        if not 0 <= idx < len(doc):
            raise Errore(f"Pagina PDF {idx + 1} inesistente.")
        if (cancella or spazi) and idx in toccate:
            raise Errore(f"La pagina PDF {idx + 1} compare due volte nel documento: "
                         "metti i segnali su una sola delle due.")
        r = doc[idx].rect
        sx, sy = r.width / xw, r.height / xh
        if cancella:
            cancella_su(doc, idx, cancella, sx, sy)
            toccate.add(idx)
        if spazi:
            spazi_su(doc, idx, [(y * sy, h * sy) for y, h in spazi])
            toccate.add(idx)
        nh = xh + sum(h for _, h in spazi)
        ordine.append(idx)
        n_canc += len(cancella)
        n_spazi += len(spazi)

        # sposta in basso gli appunti sotto ciascuno spazio
        if spazi:
            for layer in layers:
                for el in layer:
                    t = top_elemento(el)
                    if t is None:
                        continue
                    dy = sum(h for y, h in spazi if t >= y)
                    if dy:
                        sposta_elemento(el, dy)
            page.set("height", f"{nh:.6g}")

        # punta al nuovo PDF, pagina per pagina in ordine
        for k in list(bg.attrib):
            if k in ("domain", "filename"):
                del bg.attrib[k]
        bg.set("pageno", f"{len(ordine)}ll")
        if primo_bg:
            bg.set("domain", "absolute")
            bg.set("filename", os.path.abspath(out_path))
            primo_bg = False

    if n_canc == 0 and n_spazi == 0:
        print("Nessun segnale magenta o ciano trovato: niente da fare.")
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
    xml = ET.tostring(root, encoding="unicode")
    fd, tmp_x = tempfile.mkstemp(suffix=".xopp", dir=os.path.dirname(os.path.abspath(xopp_path)))
    os.close(fd)
    with gzip.open(tmp_x, "wt", encoding="utf-8") as f:
        f.write('<?xml version="1.0" standalone="no"?>\n')
        f.write(xml)
    shutil.copymode(xopp_path, tmp_x)
    os.replace(tmp_x, xopp_path)

    print(f"Fatto: {n_canc} cancellazioni, {n_spazi} spazi. PDF: {out_path}")
    return 0


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    try:
        return applica(sys.argv[1])
    except Errore as e:
        print(f"Errore: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
