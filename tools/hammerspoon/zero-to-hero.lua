-- Zero to Hero local capture logger.
--
-- This module is intentionally visible and local-only. It writes JSONL logs under
-- ~/Movies/zero-to-hero/day-YYYY-MM-DD and shows a menubar indicator while active.

local M = {}

local HOME = os.getenv("HOME")
local BASE_DIR = os.getenv("Z2H_BASE_DIR") or (HOME .. "/Movies/zero-to-hero")
local MODULE_PATH = (debug.getinfo(1, "S").source or ""):gsub("^@", "")
local REPO_DIR = MODULE_PATH:match("^(.*)/tools/hammerspoon/zero%-to%-hero%.lua$") or (HOME .. "/code/zero-to-hero")
local active = false
local dayDir = nil
local inputTap = nil
local activityTimer = nil
local menu = nil
local refreshMenu = nil

local eventTypes = hs.eventtap.event.types

local function mkdir(path)
  if not hs.fs.attributes(path) then
    hs.fs.mkdir(path)
  end
end

local function ensureDayDir()
  mkdir(BASE_DIR)
  dayDir = BASE_DIR .. "/day-" .. os.date("%Y-%m-%d")
  mkdir(dayDir)
  mkdir(dayDir .. "/raw")
  mkdir(dayDir .. "/terminal")
  mkdir(dayDir .. "/transcript")
  mkdir(dayDir .. "/exports")
  mkdir(dayDir .. "/browser")
  mkdir(dayDir .. "/reports")
  return dayDir
end

local function showAlert(message, seconds)
  hs.alert.show(message, nil, nil, seconds or 5)
end

local function shellQuote(value)
  return "'" .. tostring(value or ""):gsub("'", "'\\''") .. "'"
end

local function applescriptQuote(value)
  return '"' .. tostring(value or ""):gsub("\\", "\\\\"):gsub('"', '\\"'):gsub("\n", " ") .. '"'
end

local function runInTerminal(command)
  local script = table.concat({
    'tell application "Terminal"',
    "activate",
    "do script " .. applescriptQuote(command),
    "end tell",
  }, "\n")
  hs.osascript.applescript(script)
end

local function appendJson(path, payload)
  local now = hs.timer.secondsSinceEpoch()
  local seconds = math.floor(now)
  local millis = math.floor(((now - seconds) * 1000) + 0.5)
  if millis >= 1000 then
    seconds = seconds + 1
    millis = 0
  end

  payload.ts_unix_ms = payload.ts_unix_ms or ((seconds * 1000) + millis)
  payload.ts = payload.ts or (os.date("!%Y-%m-%dT%H:%M:%S", seconds) .. string.format(".%03dZ", millis))
  local ok, encoded = pcall(hs.json.encode, payload)
  if not ok then
    print("z2h json encode failed: " .. tostring(encoded))
    return
  end

  local file = io.open(path, "a")
  if not file then
    print("z2h could not open log file: " .. path)
    return
  end
  file:write(encoded .. "\n")
  file:close()
end

local function context()
  local app = hs.application.frontmostApplication()
  local win = hs.window.frontmostWindow()
  return {
    app = app and app:name() or nil,
    bundle_id = app and app:bundleID() or nil,
    window = win and win:title() or nil,
  }
end

local function flagsList(event)
  local flags = event:getFlags() or {}
  local out = {}
  for _, name in ipairs({ "cmd", "alt", "shift", "ctrl", "fn", "capslock" }) do
    if flags[name] then
      table.insert(out, name)
    end
  end
  return out
end

local function eventCharacters(event)
  local ok, chars = pcall(function()
    return event:getCharacters(true)
  end)
  if ok then
    return chars
  end
  return nil
end

local function recordInput(event)
  if not active or not dayDir then
    return false
  end
  ensureDayDir()

  local eventType = event:getType()
  local payload = context()
  payload.kind = "input"
  payload.event_type = eventType
  local secureInput = hs.eventtap.isSecureInputEnabled()
  payload.secure_input = secureInput

  if eventType == eventTypes.keyDown or eventType == eventTypes.flagsChanged then
    payload.input_type = eventType == eventTypes.keyDown and "key_down" or "flags_changed"
    payload.key_code = event:getKeyCode()
    payload.characters = secureInput and nil or eventCharacters(event)
    payload.flags = flagsList(event)
  elseif eventType == eventTypes.leftMouseDown or eventType == eventTypes.rightMouseDown or eventType == eventTypes.otherMouseDown then
    local point = hs.mouse.absolutePosition()
    payload.input_type = "mouse_down"
    payload.button = eventType == eventTypes.leftMouseDown and "left" or (eventType == eventTypes.rightMouseDown and "right" or "other")
    payload.x = point.x
    payload.y = point.y
  elseif eventType == eventTypes.scrollWheel then
    payload.input_type = "scroll"
  else
    payload.input_type = "unknown"
  end

  appendJson(dayDir .. "/inputs.jsonl", payload)
  return false
end

local function recordActivity(reason)
  if not active or not dayDir then
    return
  end
  ensureDayDir()
  local payload = context()
  payload.kind = "activity"
  payload.reason = reason or "tick"
  payload.secure_input = hs.eventtap.isSecureInputEnabled()
  appendJson(dayDir .. "/activity.jsonl", payload)
end

refreshMenu = function()
  if not menu then
    menu = hs.menubar.new()
  end
  if not menu then
    return
  end

  local title = "Z2H"
  if active then
    title = "Z2H REC"
  end

  local tooltip = active and "Zero to Hero capture logger is recording local input/activity" or "Zero to Hero capture logger is stopped"

  menu:setTitle(title)
  menu:setTooltip(tooltip)
  menu:setMenu({
    {
      title = active and "Stop local logger" or "Start local logger",
      fn = function()
        if active then
          M.stop()
        else
          M.start()
        end
      end,
    },
    {
      title = "Run doctor in Terminal",
      fn = function()
        runInTerminal("cd " .. shellQuote(REPO_DIR) .. " && ./bin/z2h doctor")
      end,
    },
    {
      title = "Mark interesting moment",
      fn = function()
        M.mark("interesting")
      end,
    },
    {
      title = "Open today folder",
      fn = function()
        local dir = ensureDayDir()
        hs.execute("/usr/bin/open " .. string.format("%q", dir), false)
      end,
    },
  })
end

function M.mark(label)
  ensureDayDir()
  appendJson(dayDir .. "/markers.jsonl", {
    kind = "marker",
    label = label or "manual",
    context = context(),
  })
  hs.alert.show("Z2H marker: " .. (label or "manual"))
end

function M.start()
  if active then
    refreshMenu()
    return
  end

  ensureDayDir()
  active = true

  inputTap = hs.eventtap.new({
    eventTypes.keyDown,
    eventTypes.flagsChanged,
    eventTypes.leftMouseDown,
    eventTypes.rightMouseDown,
    eventTypes.otherMouseDown,
    eventTypes.scrollWheel,
  }, recordInput)
  inputTap:start()

  activityTimer = hs.timer.doEvery(5, function()
    recordActivity("tick")
  end)

  appendJson(dayDir .. "/activity.jsonl", {
    kind = "session",
    event = "start",
  })
  recordActivity("start")
  refreshMenu()
end

function M.stop()
  if inputTap then
    inputTap:stop()
    inputTap = nil
  end
  if activityTimer then
    activityTimer:stop()
    activityTimer = nil
  end
  if active and dayDir then
    appendJson(dayDir .. "/activity.jsonl", {
      kind = "session",
      event = "stop",
    })
  end
  active = false
  refreshMenu()
  showAlert("Z2H local logger off", 4)
end

hs.hotkey.bind({ "cmd", "ctrl", "alt", "shift" }, "R", function()
  if active then
    M.stop()
  else
    M.start()
  end
end)

hs.hotkey.bind({ "cmd", "ctrl", "alt", "shift" }, "M", function()
  M.mark("interesting")
end)

hs.timer.doAfter(1, function()
  M.start()
end)

return M
