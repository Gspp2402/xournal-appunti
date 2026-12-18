-- Bordi: guide di margine sulla pagina corrente.
--   Bordi (Ctrl+Alt+B)     mostra i bordi su questa pagina (li toglie dalla pagina precedente);
--                          se sono già qui, li nasconde.
--   Bordi − / Bordi +      margini più stretti / più larghi di 0,5 cm (salvato in personale.ini)
--   Esporta senza bordi    esporta il PDF nascondendo le guide (Ctrl+Alt+E)
-- Dentro i margini c'è una quadrettatura leggera, come riferimento per i grafici.
-- Le guide stanno su un livello a parte ("Bordi") in fondo alla pagina, sotto gli appunti.
-- Impostazioni: sezione [bordi] di personale.ini

-- cartella del progetto: il plugin è un collegamento a <progetto>/plugins/<nome>
local function cartellaProgetto()
  local ok, info = pcall(debug.getinfo, 1, "S")
  if ok and info and info.source then
    local f = io.popen("readlink -f '" .. info.source:sub(2):gsub("'", "'\\''") .. "'")
    local vero = f and f:read("l")
    if f then f:close() end
    local c = vero and vero:match("^(.*)/plugins/[^/]+/main%.lua$")
    if c then return c end
  end
  return os.getenv("HOME") .. "/Documenti/vibeCoding/Xournal"
end
local INI = cartellaProgetto() .. "/personale.ini"
local CM = 28.3465          -- punti per centimetro
local FIRMA = 0.0011        -- "firma" nei decimali dello spessore: riconosce le guide create da qui
local PASSO = 0.5           -- cm per ogni clic su Bordi − / +

local paginaBordi = nil     -- pagina che ha i bordi (in questa sessione)

function initUi()
  app.registerUi({menu = "Bordi: mostra/nascondi su questa pagina", callback = "bordi",
                  accelerator = "<Control><Alt>b", toolbarId = "BORDI", iconName = "xpp-bordi-symbolic"})
  app.registerUi({menu = "Bordi: margini più stretti", callback = "bordiMeno",
                  toolbarId = "BORDI_MENO", iconName = "xpp-bordi-meno-symbolic"})
  app.registerUi({menu = "Bordi: margini più larghi", callback = "bordiPiu",
                  toolbarId = "BORDI_PIU", iconName = "xpp-bordi-piu-symbolic"})
  app.registerUi({menu = "Bordi: esporta PDF senza bordi", callback = "esportaSenzaBordi",
                  accelerator = "<Control><Alt>e", toolbarId = "ESPORTA_SENZA_BORDI", iconName = "xpp-esporta-pdf-symbolic"})
end

-- ---------------------------------------------------------------- personale.ini

local function leggiIni(sezione)
  local valori, dentro = {}, false
  local f = io.open(INI, "r")
  if not f then return valori end
  for rigaFile in f:lines() do
    local riga = rigaFile:gsub("%s*;.*$", "")
    local nome = riga:match("^%s*%[(.-)%]%s*$")
    if nome then
      dentro = (nome == sezione)
    elseif dentro then
      local k, v = riga:match("^%s*([%w_]+)%s*=%s*(.-)%s*$")
      if k then valori[k] = v end
    end
  end
  f:close()
  return valori
end

-- cambia "chiave = valore" nella sezione indicata, lasciando intatto il resto del file
local function scriviIni(sezione, chiave, valore)
  local righe, dentro, fatto = {}, false, false
  local f = io.open(INI, "r")
  if f then
    for rigaFile in f:lines() do
      local riga = rigaFile
      local nome = riga:match("^%s*%[(.-)%]%s*$")
      if nome then
        if dentro and not fatto then table.insert(righe, chiave .. " = " .. valore); fatto = true end
        dentro = (nome == sezione)
      elseif dentro and riga:match("^%s*" .. chiave .. "%s*=") then
        riga = chiave .. " = " .. valore
        fatto = true
      end
      table.insert(righe, riga)
    end
    f:close()
  end
  if not fatto then
    if not dentro then table.insert(righe, "[" .. sezione .. "]") end
    table.insert(righe, chiave .. " = " .. valore)
  end
  f = io.open(INI, "w")
  f:write(table.concat(righe, "\n") .. "\n")
  f:close()
end

-- ---------------------------------------------------------------- livello Bordi

local function eLivelloBordi()
  local tratti = app.getStrokes("layer")
  if tratti == nil or #tratti == 0 then return false end
  for _, t in ipairs(tratti) do
    local w = (t.width or 0) * 10
    if math.abs((w - math.floor(w + 0.5)) - FIRMA * 10) > 0.002 then return false end
  end
  return true
end

-- indice del livello Bordi nella pagina p (che diventa la pagina corrente), o nil
local function trovaBordi(p)
  local pagina = app.getDocumentStructure().pages[p]
  if not pagina then return nil end
  app.setCurrentPage(p)
  local corrente = pagina.currentLayer
  local trovato = nil
  for i = #pagina.layers, 1, -1 do
    app.setCurrentLayer(i, false)
    if eLivelloBordi() then trovato = i; break end
  end
  if corrente >= 1 then app.setCurrentLayer(corrente, false) end
  return trovato
end

local function togliBordi(p)
  local pagina = app.getDocumentStructure().pages[p]
  if not pagina then return false end
  local corrente = pagina.currentLayer
  local i = trovaBordi(p)
  if not i then return false end
  app.setCurrentLayer(i, false)
  app.activateAction("layer-delete")
  if corrente > i then corrente = corrente - 1 end
  local n = #pagina.layers - 1
  if n >= 1 then app.setCurrentLayer(math.max(1, math.min(corrente, n)), false) end
  return true
end

local function attivo(v)
  v = (v or "si"):lower()
  return v == "si" or v == "sì" or v == "true" or v == "1" or v == "yes"
end

-- spessore arrotondato al decimo con la "firma" nei decimali, invisibile a occhio
local function firmato(v, predefinito)
  return math.max(0.1, math.floor((tonumber(v) or predefinito) * 10 + 0.5) / 10) + FIRMA
end

local function aggiungiBordi(p)
  local pagina = app.getDocumentStructure().pages[p]
  local c = leggiIni("bordi")
  local s = (tonumber(c.sinistro) or 2) * CM
  local d = (tonumber(c.destro) or 2) * CM
  local a = (tonumber(c.alto) or 2) * CM
  local b = (tonumber(c.basso) or 2) * CM
  local W, H = pagina.pageWidth, pagina.pageHeight
  local x0, x1, y0, y1 = s, W - d, a, H - b
  local colore = tonumber((c.colore or "4A90D9"):gsub("#", ""), 16) or 0x4A90D9
  local stile = c.stile or "dash"
  -- lo spessore porta la "firma" nei decimali, invisibile a occhio
  local spessore = firmato(c.spessore, 0.6)

  app.setCurrentPage(p)
  local corrente = pagina.currentLayer
  -- livello in fondo (sotto gli appunti): così il livello attivo resta quello dei tuoi appunti
  app.setCurrentLayer(1, false)
  app.activateAction("layer-new-below-current")
  app.setCurrentLayer(1, false)   -- il nuovo livello, per sicurezza
  app.setCurrentLayerName("Bordi")
  local function linea(xa, ya, xb, yb, w, col, st)
    return {x = {xa, xb}, y = {ya, yb}, pressure = {1, 1}, tool = "pen",
            width = w or spessore, color = col or colore, fill = -1, lineStyle = st or stile}
  end
  local tratti = {}
  -- quadretti dentro i margini (sotto le guide), a partire dall'angolo in alto a sinistra
  local q = (tonumber(c.lato_quadretto) or 0.5) * CM
  if attivo(c.quadretti) and q >= 0.1 * CM and x1 > x0 and y1 > y0 then
    local colQ = tonumber((c.colore_quadretti or "D3DEEC"):gsub("#", ""), 16) or 0xD3DEEC
    local colG = tonumber((c.colore_quadretti_grossi or "A9BFDB"):gsub("#", ""), 16) or 0xA9BFDB
    local ogni = math.floor(tonumber(c.grossi_ogni) or 2)
    local wQ = firmato(c.spessore_quadretti, 0.2)
    local function righe(da, a, fn)
      local i, v = 1, da + q
      while v < a - 0.01 do
        local grossa = ogni > 0 and i % ogni == 0
        tratti[#tratti + 1] = fn(v, grossa and colG or colQ)
        i, v = i + 1, da + (i + 1) * q
      end
    end
    righe(x0, x1, function(x, col) return linea(x, y0, x, y1, wQ, col, "plain") end)
    righe(y0, y1, function(y, col) return linea(x0, y, x1, y, wQ, col, "plain") end)
  end
  -- guide di margine
  tratti[#tratti + 1] = linea(x0, 0, x0, H)    -- verticali a tutta altezza
  tratti[#tratti + 1] = linea(x1, 0, x1, H)
  tratti[#tratti + 1] = linea(0, y0, W, y0)    -- orizzontali a tutta larghezza
  tratti[#tratti + 1] = linea(0, y1, W, y1)
  app.addStrokes({strokes = tratti, allowUndoRedoAction = "grouped"})
  -- il livello Bordi è il nuovo n. 1: i livelli degli appunti sono scalati di uno
  app.setCurrentLayer(math.max(1, corrente) + 1, false)
end

-- ---------------------------------------------------------------- comandi

function bordi()
  local qui = app.getDocumentStructure().currentPage
  if togliBordi(qui) then
    paginaBordi = nil
  else
    if paginaBordi and paginaBordi ~= qui then togliBordi(paginaBordi) end
    aggiungiBordi(qui)
    paginaBordi = qui
  end
  app.setCurrentPage(qui)
  app.refreshPage()
end

local function cambiaMargini(delta)
  local c = leggiIni("bordi")
  for _, lato in ipairs({"sinistro", "destro", "alto", "basso"}) do
    local v = math.max(0, (tonumber(c[lato]) or 2) + delta)
    scriviIni("bordi", lato, string.format("%g", v))
  end
  -- ridisegna i bordi sulla pagina corrente con le nuove distanze
  local qui = app.getDocumentStructure().currentPage
  togliBordi(qui)
  if paginaBordi and paginaBordi ~= qui then togliBordi(paginaBordi) end
  aggiungiBordi(qui)
  paginaBordi = qui
  app.setCurrentPage(qui)
  app.refreshPage()
end

function bordiMeno() cambiaMargini(-PASSO) end
function bordiPiu() cambiaMargini(PASSO) end

-- ---------------------------------------------------------------- esportazione

function esportaSenzaBordi()
  local xopp = app.getDocumentStructure().xoppFilename
  local nome = "documento.pdf"
  if xopp and xopp ~= "" then nome = xopp:gsub("%.xopp$", "") .. ".pdf" end
  app.fileDialogSave("esportaSenzaBordiSu", nome)
end

function esportaSenzaBordiSu(percorso)
  if percorso == nil or percorso == "" then return end
  local doc = app.getDocumentStructure()
  local qui = doc.currentPage

  -- pagine da controllare: quella nota, altrimenti tutte
  local pagine = {}
  if paginaBordi then
    pagine = {paginaBordi}
  else
    for p = 1, #doc.pages do pagine[#pagine + 1] = p end
  end

  -- nascondi i livelli Bordi
  local nascosti = {}
  for _, p in ipairs(pagine) do
    local i = trovaBordi(p)
    if i then
      local corrente = doc.pages[p].currentLayer
      app.setCurrentLayer(i, false)
      app.setLayerVisibility(false)
      if corrente >= 1 then app.setCurrentLayer(corrente, false) end
      table.insert(nascosti, {p, i, corrente})
    end
  end

  app.export({outputFile = percorso})

  -- rimostra
  for _, v in ipairs(nascosti) do
    local p, i, corrente = v[1], v[2], v[3]
    app.setCurrentPage(p)
    app.setCurrentLayer(i, false)
    app.setLayerVisibility(true)
    if corrente >= 1 then app.setCurrentLayer(corrente, false) end
  end
  app.setCurrentPage(qui)
  app.refreshPage()
  app.openDialog("Esportato senza bordi:\n" .. percorso, {"OK"}, "")
end
