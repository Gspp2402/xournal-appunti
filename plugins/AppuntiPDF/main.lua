-- AppuntiPDF
--   Gomma PDF (pulsante): 1° clic -> disegna rettangoli sulle parti del PDF da cancellare;
--                         2° clic -> cancella davvero dal PDF e torna allo strumento di prima
--   Spazio PDF (pulsante): 1° clic -> trascina una linea verso il basso dove aprire lo spazio
--                          (lunga quanto lo spazio); 2° clic -> applica
--   (internamente i segni sono tratti magenta #FF00FE e ciano #00FEFF)
--   Testo con $...$ (strumento T) -> Ctrl+Alt+R lo impagina in LaTeX, Ctrl+Alt+M lo riporta a testo
-- Il lavoro vero lo fanno gli script Python, eseguiti fuori dal Flatpak con flatpak-spawn --host.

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
local CARTELLA = cartellaProgetto()
local PYTHON = CARTELLA .. "/.venv/bin/python"

local COL_CANCELLA = 0xff00fe
local COL_SPAZIO = 0x00feff

function initUi()
  app.registerUi({callback = "gommaPdf", toolbarId = "GOMMA_PDF", iconName = "xpp-gomma-pdf-symbolic"})
  app.registerUi({callback = "spazioPdf", toolbarId = "SPAZIO_PDF", iconName = "xpp-spazio-pdf-symbolic"})
  app.registerUi({menu = "Testo LaTeX: T personale", callback = "testoPersonale", accelerator = "<Control><Alt>p",
                  toolbarId = "TESTO_PERSONALE", iconName = "xpp-testo-personale-symbolic"})
  app.registerUi({menu = "Testo LaTeX: impagina i testi con $...$", callback = "rendiLatex", accelerator = "<Control><Alt>r",
                  toolbarId = "IMPAGINA_LATEX", iconName = "xpp-impagina-latex-symbolic"})
  app.registerUi({menu = "Testo LaTeX: torna a testo (pagina corrente)", callback = "modificaLatex", accelerator = "<Control><Alt>m",
                  toolbarId = "MODIFICA_TESTO", iconName = "xpp-modifica-testo-symbolic"})
end

local function penna(colore, forma)
  app.changeActionState("select-tool", app.C.Tool_pen)
  app.changeActionState("tool-color", colore)
  pcall(app.changeActionState, forma, true)
end

-- strumento attivo prima di entrare in Gomma PDF / Spazio PDF, per tornarci dopo
local modo = nil
local strumentoPrima, colorePrima = nil, nil

local function entra(nuovo, colore, forma)
  if modo == nil then
    strumentoPrima = app.getActionState("select-tool")
    local ok, c = pcall(app.getActionState, "tool-color")
    colorePrima = ok and c or nil
  end
  modo = nuovo
  penna(colore, forma)
end

local function esci()
  modo = nil
  if strumentoPrima then
    pcall(app.changeActionState, "select-tool", strumentoPrima)
    if colorePrima then pcall(app.changeActionState, "tool-color", colorePrima) end
  end
end

-- 1° clic: modalità disegno dei segni; 2° clic sullo stesso pulsante: applica.
-- Passando da Gomma a Spazio i segni restano e vengono applicati tutti insieme.
function gommaPdf()
  if modo == "gomma" then applica(); esci() else entra("gomma", COL_CANCELLA, "tool-draw-rectangle") end
end

function spazioPdf()
  if modo == "spazio" then applica(); esci() else entra("spazio", COL_SPAZIO, "tool-draw-line") end
end

local function quota(s)
  return "'" .. s:gsub("'", "'\\''") .. "'"
end

-- data di modifica del file (con frazioni di secondo), per sapere quando il salvataggio è finito
local function mtime(path)
  local f = io.popen("stat -c %.9Y " .. quota(path) .. " 2>/dev/null")
  local s = f:read("a") or ""
  f:close()
  return s
end

-- un livello creato dal plugin Bordi contiene solo linee con la "firma" nello spessore (x.xx11)
local function eLivelloBordi()
  local tratti = app.getStrokes("layer")
  if tratti == nil or #tratti == 0 then return false end
  for _, t in ipairs(tratti) do
    local w = (t.width or 0) * 10
    if math.abs((w - math.floor(w + 0.5)) - 0.011) > 0.002 then return false end
  end
  return true
end

-- dopo la ricarica rende attivo il livello più alto che non sia quello dei Bordi,
-- altrimenti lo strumento T non può modificare il testo
function attivaLivelloAppunti()
  local doc = app.getDocumentStructure()
  local pagina = doc.pages[doc.currentPage]
  if not pagina then return end
  for i = #pagina.layers, 1, -1 do
    app.setCurrentLayer(i, false)
    if not eLivelloBordi() then return end
  end
end

-- salva, esegue lo script sul .xopp, ricarica. `args` sono gli argomenti dopo lo script.
local function esegui(script, prima_del_file, dopo_il_file, niente, mostra_esito, zitto_se_niente)
  local doc = app.getDocumentStructure()
  local xopp = doc.xoppFilename
  if xopp == nil or xopp == "" then
    app.openDialog("Salva prima il documento come file .xopp, poi riprova.", {"OK"}, "", true)
    return
  end

  local prima = mtime(xopp)
  app.activateAction("save")
  -- il salvataggio può avvenire in sottofondo: aspetta che il file cambi (max 5 s)
  for _ = 1, 50 do
    if mtime(xopp) ~= prima then break end
    os.execute("sleep 0.1")
  end
  os.execute("sleep 0.2")

  local cmd = "flatpak-spawn --host " .. quota(PYTHON) .. " " .. quota(CARTELLA .. "/" .. script)
  if prima_del_file ~= "" then cmd = cmd .. " " .. prima_del_file end
  cmd = cmd .. " " .. quota(xopp)
  if dopo_il_file ~= "" then cmd = cmd .. " " .. dopo_il_file end
  cmd = cmd .. " 2>&1"

  local f = io.popen(cmd, "r")
  local out = f:read("a") or ""
  local ok, _, codice = f:close()

  if not ok then
    if out:find("org.freedesktop.Flatpak") or out:find("ServiceUnknown") or out:find("AccessDenied") then
      out = "Xournal++ non ha il permesso di lanciare programmi fuori dal Flatpak.\n" ..
            "Esegui una volta in un terminale:\n\n" ..
            "flatpak override --user --talk-name=org.freedesktop.Flatpak com.github.xournalpp.xournalpp\n\n" ..
            "e riavvia Xournal++.\n\n(dettagli: " .. out .. ")"
    end
    app.openDialog("Errore (" .. tostring(codice) .. "):\n" .. out, {"OK"}, "", true)
    return
  end

  if out:find(niente) then
    if not zitto_se_niente then app.openDialog(out, {"OK"}, "") end
    return
  end

  app.openFile(xopp, doc.currentPage, true)
  attivaLivelloAppunti()
  if mostra_esito or out:find("errori") then
    app.openDialog(out, {"OK"}, "")
  end
end

function applica()
  local doc = app.getDocumentStructure()
  if doc.pdfBackgroundFilename == nil or doc.pdfBackgroundFilename == "" then
    app.openDialog("Questo documento non ha un PDF come sfondo.", {"OK"}, "", true)
    return
  end
  esegui("applica.py", "", "", "niente da fare", false, true)
end

-- legge una sezione di personale.ini (righe "chiave = valore", commenti con ;)
local function leggiIni(sezione)
  local valori, dentro = {}, false
  local f = io.open(CARTELLA .. "/personale.ini", "r")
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

-- cambia "chiave = valore" in una sezione di personale.ini, lasciando intatto il resto
local function scriviIni(sezione, chiave, valore)
  local ini = CARTELLA .. "/personale.ini"
  local righe, dentro, fatto = {}, false, false
  local f = io.open(ini, "r")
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
  f = io.open(ini, "w")
  f:write(table.concat(righe, "\n") .. "\n")
  f:close()
end

local carattereApplicato = false

-- Primo clic della sessione: applica carattere/dimensione di personale.ini.
-- Clic successivi: tiene il carattere scelto dalla barra e lo salva in personale.ini.
function testoPersonale()
  local cfg = leggiIni("testo")
  app.changeActionState("select-tool", app.C.Tool_text)

  if not carattereApplicato then
    local nome = cfg.carattere or "Sans"
    local dim = tonumber(cfg.dimensione) or 12
    local ok = pcall(app.setFont, {name = nome, size = dim})
    if not ok then
      pcall(app.setFont, {size = dim})
      app.openDialog("Il carattere \"" .. nome .. "\" non è installato.\nScegline un altro dalla barra.", {"OK"}, "", true)
    end
    carattereApplicato = true
  else
    local ok, font = pcall(app.getFont)
    if ok and font then
      if font.name and font.name ~= "" then scriviIni("testo", "carattere", font.name) end
      if font.size then scriviIni("testo", "dimensione", string.format("%g", font.size)) end
    end
  end

  local col = tonumber((cfg.colore or "000000"):gsub("#", ""), 16)
  if col then app.changeActionState("tool-color", col) end
end

function rendiLatex()
  esegui("testo_latex.py", "rendi", "", "Nessun testo", false)
end

function modificaLatex()
  local pagina = app.getDocumentStructure().currentPage
  esegui("testo_latex.py", "modifica", tostring(pagina), "Nessun testo", false)
end
