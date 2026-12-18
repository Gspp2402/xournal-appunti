-- Forme: Coseno e Modulazione, disegnati come in JupyterDraw.
--   Un plugin non riceve i clic sul foglio, quindi i clic diventano tocchi di penna:
--   1° clic sul pulsante -> penna; tocca il foglio tre volte (restano dei puntini);
--   2° clic sul pulsante -> la forma viene disegnata e i puntini spariscono.
--
--   Coseno:      tocco 1 e 2 = estremi opposti dell'ampiezza (picco e valle),
--                tocco 3 = un punto sulla perpendicolare che fissa la lunghezza del periodo.
--                Viene disegnato un periodo, con colore e spessore della penna.
--                Più terne di tocchi = più coseni.
--   Modulazione: tocco 1 = sul segnale, tocco 2 = sulla finestra, tocco 3 = altezza dello zero.
--                Compare il prodotto (segnale portato a picco 1, quindi dentro la finestra);
--                il segnale diventa grigio chiaro e la finestra grigio scuro.

local TOLLERANZA = 8      -- pt: quanto lontano dalla curva può cadere il tocco
local UNIONE = 6          -- pt: estremi più vicini di così appartengono alla stessa curva
local MAX_PONTE = 8       -- pt: buchi più stretti tra due tratti vengono colmati
local GRIGIO_SEGNALE = 0xd6d6d6
local GRIGIO_FINESTRA = 0x9e9e9e

function initUi()
  app.registerUi({callback = "coseno", toolbarId = "COSENO", iconName = "xpp-coseno-symbolic"})
  app.registerUi({callback = "modulazione", toolbarId = "MODULAZIONE", iconName = "xpp-modulazione-symbolic"})
end

-- ---------------------------------------------------------------- geometria

local function cosenoPunti(a, b, p)
  local ax, ay = b.x - a.x, b.y - a.y
  local ampiezza = math.sqrt(ax * ax + ay * ay)
  if ampiezza < 1e-6 then return nil end
  local cx, cy = (a.x + b.x) / 2, (a.y + b.y) / 2
  local px, py = -ay / ampiezza, ax / ampiezza
  local periodo = (p.x - cx) * px + (p.y - cy) * py
  if math.abs(periodo) < 1e-6 then return nil end
  local hx, hy = (a.x - b.x) / 2, (a.y - b.y) / 2
  local xs, ys = {}, {}
  for i = 0, 64 do
    local t = i / 64
    local f = math.cos(t * math.pi * 2)
    xs[#xs + 1] = cx + px * periodo * t + hx * f
    ys[#ys + 1] = cy + py * periodo * t + hy * f
  end
  return xs, ys
end

-- tratti di retta da sinistra a destra; un punto "salto" non è collegato al precedente
local function segmenti(punti)
  local out = {}
  for i = 2, #punti do
    local p, q = punti[i - 1], punti[i]
    if not q.salto then
      if p.x <= q.x then out[#out + 1] = {p, q} else out[#out + 1] = {q, p} end
    end
  end
  return out
end

local function ponte(segs, x, zero)
  local prima, dopo
  for _, s in ipairs(segs) do
    for _, p in ipairs(s) do
      if p.x <= x and (not prima or p.x > prima.x) then prima = p end
      if p.x >= x and (not dopo or p.x < dopo.x) then dopo = p end
    end
  end
  if not prima or not dopo or dopo.x - prima.x > MAX_PONTE then return nil end
  if dopo.x == prima.x then return zero - prima.y end
  return zero - (prima.y + (dopo.y - prima.y) * (x - prima.x) / (dopo.x - prima.x))
end

-- valore della curva in x, misurato dallo zero verso l'alto; se la curva passa più volte
-- da x vale il bordo superiore (quello inferiore solo se sta tutta sotto l'asse)
local function valore(segs, x, zero)
  local alto, basso = -math.huge, math.huge
  local function considera(y)
    alto = math.max(alto, zero - y)
    basso = math.min(basso, zero - y)
  end
  for _, s in ipairs(segs) do
    local l, r = s[1], s[2]
    if x >= l.x and x <= r.x then
      if r.x == l.x then
        considera(l.y); considera(r.y)
      else
        considera(l.y + (r.y - l.y) * (x - l.x) / (r.x - l.x))
      end
    end
  end
  if alto == -math.huge then return ponte(segs, x, zero) end
  if alto > 1e-6 then return alto end
  return basso
end

-- prodotto di due curve rispetto allo zero; restituisce una lista di tratti {xs, ys}
local function modula(puntiSegnale, puntiFinestra, zero)
  local seg, fin = segmenti(puntiSegnale), segmenti(puntiFinestra)
  local function sinistra(s) local m = math.huge; for _, v in ipairs(s) do m = math.min(m, v[1].x) end; return m end
  local function destra(s) local m = -math.huge; for _, v in ipairs(s) do m = math.max(m, v[2].x) end; return m end
  local da, a = math.max(sinistra(seg), sinistra(fin)), math.min(destra(seg), destra(fin))
  local nessuna = "Le due curve non si sovrappongono in orizzontale."
  if not (a > da) then return nil, nessuna end
  local passi = math.ceil(a - da)
  local campioni, picco, definiti = {}, 0, 0
  for i = 0, passi do
    local x = (i == passi) and a or (da + (a - da) * i / passi)
    local s, w = valore(seg, x, zero), valore(fin, x, zero)
    campioni[#campioni + 1] = {x = x, s = s, w = w}
    if s and w then
      definiti = definiti + 1
      picco = math.max(picco, math.abs(s))
    end
  end
  if definiti == 0 then return nil, nessuna end
  local nullo = true
  for _, c in ipairs(campioni) do
    if c.s and c.w and math.abs(c.s * c.w) >= 1e-6 then nullo = false end
  end
  if picco < 1e-6 or nullo then return nil, "Il prodotto è zero ovunque: controlla l'altezza dello zero." end
  local tratti, xs, ys = {}, {}, {}
  for _, c in ipairs(campioni) do
    if c.s and c.w then
      xs[#xs + 1] = c.x
      ys[#ys + 1] = zero - c.s / picco * c.w
    elseif #xs > 0 then
      tratti[#tratti + 1] = {xs, ys}
      xs, ys = {}, {}
    end
  end
  if #xs > 0 then tratti[#tratti + 1] = {xs, ys} end
  return tratti
end

-- ---------------------------------------------------------------- tratti di Xournal

local function distanzaSegmento(px, py, ax, ay, bx, by)
  local dx, dy = bx - ax, by - ay
  local l2 = dx * dx + dy * dy
  local t = 0
  if l2 > 0 then t = math.max(0, math.min(1, ((px - ax) * dx + (py - ay) * dy) / l2)) end
  local qx, qy = ax + t * dx - px, ay + t * dy - py
  return math.sqrt(qx * qx + qy * qy)
end

local function distanza(s, p)
  if #s.x == 1 then return distanzaSegmento(p.x, p.y, s.x[1], s.y[1], s.x[1], s.y[1]) end
  local d = math.huge
  for i = 2, #s.x do
    d = math.min(d, distanzaSegmento(p.x, p.y, s.x[i - 1], s.y[i - 1], s.x[i], s.y[i]))
  end
  return d
end

-- tratto più vicino al tocco, se abbastanza vicino
local function trattoSotto(tratti, p)
  local meglio, dmin = nil, math.huge
  for i, s in ipairs(tratti) do
    local d = distanza(s, p) - (s.width or 1) / 2
    if d <= TOLLERANZA and d < dmin then meglio, dmin = i, d end
  end
  return meglio
end

-- una curva fatta con più linee: tutti i tratti collegati per un estremo, stesso colore e spessore
local function collegati(tratti, inizio)
  local function estremi(s) return {{x = s.x[1], y = s.y[1]}, {x = s.x[#s.x], y = s.y[#s.y]}} end
  local trovati, presi = {inizio}, {[inizio] = true}
  local k = 1
  while k <= #trovati do
    local cur = tratti[trovati[k]]
    for i, altro in ipairs(tratti) do
      if not presi[i] and altro.color == cur.color and altro.width == cur.width then
        local tocca = false
        for _, e1 in ipairs(estremi(cur)) do
          for _, e2 in ipairs(estremi(altro)) do
            if math.sqrt((e1.x - e2.x) ^ 2 + (e1.y - e2.y) ^ 2) <= UNIONE then tocca = true end
          end
        end
        if tocca then trovati[#trovati + 1] = i; presi[i] = true end
      end
    end
    k = k + 1
  end
  return trovati
end

local function uniscipunti(tratti, indici)
  local punti = {}
  for _, i in ipairs(indici) do
    local s = tratti[i]
    for j = 1, #s.x do punti[#punti + 1] = {x = s.x[j], y = s.y[j], salto = (j == 1)} end
  end
  return punti
end

local function nuovoTratto(xs, ys, colore, spessore, stile)
  return {x = xs, y = ys, tool = "pen", color = colore, width = spessore, fill = -1, lineStyle = stile or "plain"}
end

local function copiaColorata(s, colore)
  local t = {x = s.x, y = s.y, tool = (s.tool == "highlighter") and "highlighter" or "pen",
             color = colore, width = s.width, fill = s.fill or -1, lineStyle = s.lineStyle or "plain"}
  if s.pressure and #s.pressure == #s.x then t.pressure = s.pressure end
  return t
end

local function sostituisci(daTogliere, daAggiungere)
  app.clearSelection()
  app.addToSelection(daTogliere)
  app.activateAction("delete")
  if #daAggiungere > 0 then app.addStrokes({strokes = daAggiungere, allowUndoRedoAction = "grouped"}) end
  app.refreshPage()
end

-- ---------------------------------------------------------------- pulsanti

local modo, trattiPrima, strumentoPrima, formaPrima = nil, 0, nil, nil
local FORME_PENNA = {"tool-draw-rectangle", "tool-draw-ellipse", "tool-draw-arrow", "tool-draw-double-arrow",
                     "tool-draw-line", "tool-draw-coordinate-system", "tool-draw-spline", "tool-draw-shape-recognizer"}

local function formaAttiva()
  for _, a in ipairs(FORME_PENNA) do
    local ok, v = pcall(app.getActionState, a)
    if ok and v == true then return a end
  end
  return nil
end

local function entra(nome)
  if modo == nil then
    strumentoPrima = app.getActionState("select-tool")
    formaPrima = formaAttiva()
  end
  modo = nome
  local s = app.getStrokes("layer")
  trattiPrima = s and #s or 0
  app.changeActionState("select-tool", app.C.Tool_pen)
  local f = formaAttiva()
  if f then pcall(app.changeActionState, f, false) end   -- penna libera: un tocco = un puntino
end

local function esci()
  modo = nil
  if strumentoPrima then pcall(app.changeActionState, "select-tool", strumentoPrima) end
  if formaPrima then pcall(app.changeActionState, formaPrima, true) end
end

local function avviso(testo) app.openDialog(testo, {"OK"}, "") end

-- i tocchi fatti dopo il 1° clic: posizione (primo punto), colore, spessore, ref
local function tocchi()
  local tutti = app.getStrokes("layer") or {}
  local vecchi, nuovi = {}, {}
  for i, s in ipairs(tutti) do
    if i <= trattiPrima then
      vecchi[#vecchi + 1] = s
    else
      nuovi[#nuovi + 1] = {x = s.x[1], y = s.y[1], color = s.color, width = s.width, ref = s.ref}
    end
  end
  return vecchi, nuovi
end

local function disegnaCoseno()
  local _, t = tocchi()
  if #t < 3 or #t % 3 ~= 0 then
    avviso("Coseno: servono tre tocchi (picco, valle, punto del periodo); ne ho trovati " .. #t .. ".")
    return false
  end
  local refs, nuove = {}, {}
  for i = 1, #t, 3 do
    local xs, ys = cosenoPunti(t[i], t[i + 1], t[i + 2])
    if not xs then
      avviso("Coseno: i tre tocchi non definiscono un'ampiezza e un periodo (sono troppo vicini o allineati).")
      return false
    end
    nuove[#nuove + 1] = nuovoTratto(xs, ys, t[i].color, t[i].width)
  end
  for _, p in ipairs(t) do refs[#refs + 1] = p.ref end
  sostituisci(refs, nuove)
  return true
end

local function disegnaModulazione()
  local tratti, t = tocchi()
  if #t ~= 3 then
    avviso("Modulazione: servono tre tocchi (sul segnale, sulla finestra, all'altezza dello zero); ne ho trovati " .. #t .. ".")
    return false
  end
  local is = trattoSotto(tratti, t[1])
  if not is then avviso("Modulazione: il primo tocco non è su una curva (il segnale)."); return false end
  local segnale = collegati(tratti, is)
  local esclusi = {}
  for _, i in ipairs(segnale) do esclusi[i] = true end
  local candidati = {}
  for i, s in ipairs(tratti) do if not esclusi[i] then candidati[#candidati + 1] = i end end
  local sub = {}
  for _, i in ipairs(candidati) do sub[#sub + 1] = tratti[i] end
  local jf = trattoSotto(sub, t[2])
  if not jf then avviso("Modulazione: il secondo tocco non è su un'altra curva (la finestra)."); return false end
  local finestraSub = collegati(sub, jf)
  local finestra = {}
  for _, j in ipairs(finestraSub) do finestra[#finestra + 1] = candidati[j] end

  local risultato, errore = modula(uniscipunti(tratti, segnale), uniscipunti(tratti, finestra), t[3].y)
  if not risultato then avviso("Modulazione: " .. errore .. "\nRiprova: premi il pulsante e tocca di nuovo."); return false end

  local refs, nuove = {}, {}
  for _, p in ipairs(t) do refs[#refs + 1] = p.ref end
  for _, i in ipairs(segnale) do
    refs[#refs + 1] = tratti[i].ref
    nuove[#nuove + 1] = copiaColorata(tratti[i], GRIGIO_SEGNALE)
  end
  for _, i in ipairs(finestra) do
    refs[#refs + 1] = tratti[i].ref
    nuove[#nuove + 1] = copiaColorata(tratti[i], GRIGIO_FINESTRA)
  end
  for _, r in ipairs(risultato) do nuove[#nuove + 1] = nuovoTratto(r[1], r[2], t[1].color, t[1].width) end
  sostituisci(refs, nuove)
  return true
end

local function pulsante(nome, disegna)
  if modo == nome then
    if not disegna() then
      -- tocchi sbagliati: li toglie, così si riparte puliti
      local _, t = tocchi()
      local refs = {}
      for _, p in ipairs(t) do refs[#refs + 1] = p.ref end
      if #refs > 0 then sostituisci(refs, {}) end
    end
    esci()
  else
    entra(nome)
  end
end

function coseno() pulsante("coseno", disegnaCoseno) end
function modulazione() pulsante("modulazione", disegnaModulazione) end

-- per i test fuori da Xournal++
_FORME = {cosenoPunti = cosenoPunti, modula = modula}
