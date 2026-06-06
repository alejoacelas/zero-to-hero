-- Zero to Hero local capture logger.
--
-- This module is intentionally visible and local-only. It writes JSONL logs under
-- ~/Movies/zero-to-hero/day-YYYY-MM-DD and shows a menubar indicator while active.

local M = {}

local HOME = os.getenv("HOME")
local BASE_DIR = os.getenv("Z2H_BASE_DIR") or (HOME .. "/Movies/zero-to-hero")
local MODULE_PATH = (debug.getinfo(1, "S").source or ""):gsub("^@", "")
local REPO_DIR = MODULE_PATH:match("^(.*)/tools/hammerspoon/zero%-to%-hero%.lua$") or (HOME .. "/code/zero-to-hero")
local DOCTOR_TIMEOUT_SECONDS = 45
local active = false
local dayDir = nil
local inputTap = nil
local activityTimer = nil
local menu = nil
local doctorTask = nil
local doctorTimeoutTimer = nil
local doctorStatus = nil
local doctorSummary = nil
local doctorWindow = nil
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

local function escapeHtml(value)
  local text = tostring(value or "")
  local replacements = {
    ["&"] = "&amp;",
    ["<"] = "&lt;",
    [">"] = "&gt;",
    ['"'] = "&quot;",
    ["'"] = "&#39;",
  }
  return (text:gsub("[&<>'\"]", replacements))
end

local function doctorWindowIsOpen()
  if not doctorWindow then
    return false
  end

  local ok = pcall(function()
    doctorWindow:frame()
  end)
  if not ok then
    doctorWindow = nil
    return false
  end
  return true
end

local function closeDoctorWindow()
  if not doctorWindowIsOpen() then
    return
  end

  local window = doctorWindow
  doctorWindow = nil
  pcall(function()
    window:delete()
  end)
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

local function recordDoctorStatus(event, extra)
  ensureDayDir()
  local payload = extra or {}
  payload.kind = "doctor_status"
  payload.event = event
  appendJson(dayDir .. "/reports/doctor-status.jsonl", payload)
end

local function truncate(value, maxLength)
  value = tostring(value or "")
  if #value <= maxLength then
    return value
  end
  return value:sub(1, maxLength - 3) .. "..."
end

local function alertLineLimit()
  local screen = hs.screen.mainScreen()
  local frame = screen and screen:frame() or nil
  if frame and frame.w < 1400 then
    return 54
  end
  return 68
end

local function wrapLine(line, maxLength)
  line = tostring(line or "")
  if #line <= maxLength then
    return { line }
  end

  local wrapped = {}
  local remaining = line
  while #remaining > maxLength do
    local prefix = remaining:sub(1, maxLength)
    local cut = prefix:match("^.*()%s+") or maxLength
    if cut < math.floor(maxLength * 0.55) then
      cut = maxLength
    end
    local part = remaining:sub(1, cut):gsub("%s+$", "")
    table.insert(wrapped, part)
    remaining = remaining:sub(cut + 1):gsub("^%s+", "")
  end
  if #remaining > 0 then
    table.insert(wrapped, remaining)
  end
  return wrapped
end

local function wrappedAlertText(lines)
  local maxLength = alertLineLimit()
  local wrapped = {}
  for _, line in ipairs(lines) do
    for _, part in ipairs(wrapLine(line, maxLength)) do
      table.insert(wrapped, part)
    end
  end
  return table.concat(wrapped, "\n")
end

local function doctorWindowFrame()
  local screen = hs.screen.mainScreen()
  local screenFrame = screen and screen:frame() or { x = 0, y = 0, w = 1280, h = 800 }
  local width = math.min(620, math.max(360, screenFrame.w - 64))
  local height = math.min(520, math.max(280, screenFrame.h - 110))
  local x = screenFrame.x + screenFrame.w - width - 24
  local y = screenFrame.y + 44

  if x < screenFrame.x + 16 then
    x = screenFrame.x + 16
  end
  if y + height > screenFrame.y + screenFrame.h - 16 then
    y = math.max(screenFrame.y + 16, screenFrame.y + screenFrame.h - height - 16)
  end

  return { x = x, y = y, w = width, h = height }
end

local function doctorWindowHtml(summary, refreshing)
  local status = summary and summary.status or "CHECK"
  local text = summary and summary.text or "Z2H doctor checking..."
  local statusClass = ({
    PASS = "pass",
    WARN = "warn",
    FAIL = "fail",
    CHECK = "check",
  })[status] or "check"
  local refreshText = refreshing and "Refreshing doctor status..." or "Latest doctor status"

  return table.concat({
    "<!doctype html>",
    "<html>",
    "<head>",
    '<meta charset="utf-8">',
    "<style>",
    ":root { color-scheme: light dark; font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Text', sans-serif; }",
    "body { margin: 0; background: #f6f7f8; color: #202124; }",
    ".wrap { box-sizing: border-box; height: 100vh; padding: 18px 20px; }",
    ".head { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }",
    ".title { font-size: 17px; font-weight: 650; }",
    ".badge { border-radius: 999px; color: #fff; font-size: 12px; font-weight: 750; letter-spacing: 0; padding: 4px 9px; }",
    ".pass { background: #16833a; } .warn { background: #a35b00; } .fail { background: #b42318; } .check { background: #3451b2; }",
    ".sub { color: #5f6368; font-size: 12px; margin: -4px 0 12px; }",
    "pre { box-sizing: border-box; white-space: pre-wrap; word-break: break-word; margin: 0; max-height: calc(100vh - 88px); overflow: auto; padding: 13px 14px; border: 1px solid #d7dce2; border-radius: 8px; background: #fff; color: #202124; font: 13px/1.45 ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }",
    "@media (prefers-color-scheme: dark) { body { background: #1e2024; color: #f1f3f4; } .sub { color: #bdc1c6; } pre { background: #15171a; color: #f1f3f4; border-color: #3c4043; } }",
    "</style>",
    "</head>",
    "<body>",
    '<div class="wrap">',
    '<div class="head"><div class="title">Z2H Doctor</div><div class="badge ' .. statusClass .. '">' .. escapeHtml(status) .. "</div></div>",
    '<div class="sub">' .. escapeHtml(refreshText) .. "</div>",
    "<pre>" .. escapeHtml(text) .. "</pre>",
    "</div>",
    "</body>",
    "</html>",
  }, "\n")
end

local function showDoctorWindow(summary, refreshing)
  summary = summary or {
    status = "CHECK",
    text = "Z2H doctor checking...",
    tooltip = "Doctor check is running",
  }

  if not doctorWindowIsOpen() then
    local ok, window = pcall(function()
      local newWindow = hs.webview.new(doctorWindowFrame())
      if newWindow then
        newWindow:windowStyle({ "titled", "closable", "utility", "resizable" })
        newWindow:deleteOnClose(true)
        newWindow:closeOnEscape(true)
        newWindow:level(hs.drawing.windowLevels.floating)
        newWindow:windowCallback(function(action)
          if action == "closing" then
            doctorWindow = nil
          end
        end)
      end
      return newWindow
    end)
    doctorWindow = ok and window or nil
  end

  if not doctorWindow then
    recordDoctorStatus("window_create_failed", {
      status = summary.status,
    })
    showAlert(summary.text or "Z2H doctor status unavailable", 5)
    return
  end

  local ok = pcall(function()
    doctorWindow:frame(doctorWindowFrame())
    doctorWindow:windowTitle("Z2H doctor " .. (summary.status or "CHECK"))
    doctorWindow:html(doctorWindowHtml(summary, refreshing))
    doctorWindow:show()
  end)
  if ok then
    recordDoctorStatus("window_shown", {
      status = summary.status,
      refreshing = refreshing,
    })
  else
    doctorWindow = nil
    recordDoctorStatus("window_failed", {
      status = summary.status,
    })
    showAlert(summary.text or "Z2H doctor status unavailable", 5)
  end
end

local function buildDoctorSummary(status, failures, warnings)
  local lines = { "Z2H doctor " .. status }
  table.insert(lines, string.format("%d fail, %d warn", #failures, #warnings))

  for index = 1, math.min(#failures, 3) do
    table.insert(lines, "FAIL " .. failures[index])
  end
  for index = 1, math.min(#warnings, 2) do
    table.insert(lines, "WARN " .. warnings[index])
  end

  if #failures == 0 and #warnings == 0 then
    table.insert(lines, "Capture checks look ready.")
  end

  return {
    status = status,
    text = wrappedAlertText(lines),
    tooltip = string.format("Doctor %s: %d fail, %d warn", status, #failures, #warnings),
  }
end

local function statusFromChecks(exitCode, failures, warnings)
  if #failures > 0 or exitCode ~= 0 then
    return "FAIL"
  end
  if #warnings > 0 then
    return "WARN"
  end
  return "PASS"
end

local function setDoctorSummary(summary)
  doctorSummary = summary
  doctorStatus = summary and summary.status or nil
end

local function parseDoctorOutput(exitCode, stdout, stderr)
  local text = table.concat({ stderr or "", stdout or "" }, "\n")
  local failures = {}
  local warnings = {}

  for line in text:gmatch("[^\r\n]+") do
    local status, check, detail = line:match("^(%u+)%s+([^:]+):%s*(.*)$")
    if status == "FAIL" then
      table.insert(failures, truncate(check .. ": " .. detail, 120))
    elseif status == "WARN" then
      table.insert(warnings, truncate(check .. ": " .. detail, 120))
    end
  end

  return buildDoctorSummary(statusFromChecks(exitCode, failures, warnings), failures, warnings)
end

local function parseDoctorReport()
  ensureDayDir()
  local path = dayDir .. "/reports/doctor-report.md"
  local file = io.open(path, "r")
  if not file then
    return nil
  end

  local failures = {}
  local warnings = {}
  for line in file:lines() do
    local status, check, detail = line:match("^|%s*(%u+)%s*|%s*([^|]-)%s*|%s*(.-)%s*|%s*$")
    if status == "FAIL" then
      table.insert(failures, truncate(check .. ": " .. detail, 120))
    elseif status == "WARN" then
      table.insert(warnings, truncate(check .. ": " .. detail, 120))
    end
  end
  file:close()

  return buildDoctorSummary(statusFromChecks(0, failures, warnings), failures, warnings)
end

local function stopDoctorTimeout()
  if doctorTimeoutTimer then
    doctorTimeoutTimer:stop()
    doctorTimeoutTimer = nil
  end
end

local function doctorTimeoutSummary()
  if doctorSummary then
    return {
      status = doctorSummary.status,
      text = doctorSummary.text .. "\nRefresh timed out after 45s.",
      tooltip = doctorSummary.tooltip .. " (refresh timed out)",
    }
  end
  return {
    status = "FAIL",
    text = "Z2H doctor FAIL\nRefresh timed out after 45s.",
    tooltip = "Doctor FAIL: refresh timed out",
  }
end

local function runDoctorStatus()
  ensureDayDir()
  recordDoctorStatus("requested", {
    has_task = doctorTask ~= nil,
    cached_status = doctorSummary and doctorSummary.status or nil,
  })

  if doctorTask then
    recordDoctorStatus("already_running")
    if doctorSummary then
      showDoctorWindow(doctorSummary, true)
    else
      showDoctorWindow({
        status = "CHECK",
        text = "Z2H doctor already running",
        tooltip = "Doctor check is already running",
      }, true)
    end
    return
  end

  local cached = doctorSummary or parseDoctorReport()
  if cached then
    setDoctorSummary(cached)
    recordDoctorStatus("cached", {
      status = cached.status,
    })
    showDoctorWindow(cached, true)
  else
    doctorStatus = "CHECK"
    doctorSummary = {
      status = "CHECK",
      text = "Z2H doctor checking...",
      tooltip = "Doctor check is running",
    }
    recordDoctorStatus("no_cache")
    showDoctorWindow(doctorSummary, true)
  end
  refreshMenu()

  local args = {
    "PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
    "Z2H_BASE_DIR=" .. BASE_DIR,
    REPO_DIR .. "/bin/z2h",
    "doctor",
    "--skip-smoke-recording",
  }

  doctorTask = hs.task.new("/usr/bin/env", function(exitCode, stdout, stderr)
    stopDoctorTimeout()
    doctorTask = nil
    setDoctorSummary(parseDoctorOutput(exitCode, stdout, stderr))
    recordDoctorStatus("finished", {
      exit_code = exitCode,
      status = doctorSummary.status,
      stdout_bytes = #(stdout or ""),
      stderr_bytes = #(stderr or ""),
    })
    refreshMenu()
    showDoctorWindow(doctorSummary, false)
  end, args)

  if doctorTask then
    local started = doctorTask:start()
    recordDoctorStatus("task_start", {
      started = tostring(started),
    })
    if started == false or started == nil then
      doctorTask = nil
      setDoctorSummary({
        status = "FAIL",
        text = "Z2H doctor FAIL\nCould not start doctor process.",
        tooltip = "Doctor FAIL: process start failed",
      })
      recordDoctorStatus("task_start_failed")
      refreshMenu()
      showDoctorWindow(doctorSummary, false)
      return
    end
    doctorTimeoutTimer = hs.timer.doAfter(DOCTOR_TIMEOUT_SECONDS, function()
      if not doctorTask then
        return
      end
      doctorTask:terminate()
      doctorTask = nil
      setDoctorSummary(doctorTimeoutSummary())
      recordDoctorStatus("timeout", {
        status = doctorSummary.status,
      })
      refreshMenu()
      showDoctorWindow(doctorSummary, false)
    end)
  else
    setDoctorSummary({
      status = "FAIL",
      text = "Z2H doctor FAIL\nCould not start doctor task.",
      tooltip = "Doctor FAIL: could not start task",
    })
    recordDoctorStatus("task_create_failed")
    refreshMenu()
    showDoctorWindow(doctorSummary, false)
  end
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
    if doctorTask and (not doctorStatus or doctorStatus == "CHECK") then
      title = "Z2H CHECK"
    elseif doctorStatus == "FAIL" then
      title = "Z2H FAIL"
    elseif doctorStatus == "WARN" then
      title = "Z2H WARN"
    else
      title = "Z2H REC"
    end
  end

  local tooltip = active and "Zero to Hero capture logger is recording local input/activity" or "Zero to Hero capture logger is stopped"
  if doctorSummary and doctorSummary.tooltip then
    tooltip = tooltip .. "\n" .. doctorSummary.tooltip
  end
  if doctorTask then
    tooltip = tooltip .. "\nRefreshing doctor status..."
  end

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
      title = doctorTask and "Show last doctor status" or "Show and refresh doctor status",
      fn = function()
        runDoctorStatus()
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
  runDoctorStatus()
end

function M.stop()
  stopDoctorTimeout()
  closeDoctorWindow()
  if doctorTask then
    doctorTask:terminate()
    doctorTask = nil
  end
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
  doctorStatus = nil
  doctorSummary = nil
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
