# /// script
# requires-python = ">=3.11"
# ///
"""Record DOM-level actions from normal Google Chrome tabs."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DELIMITER = "\x1f"
CHROME_NOT_RUNNING = "__Z2H_CHROME_NOT_RUNNING__"
NO_WINDOWS = "__Z2H_NO_WINDOWS__"
SCRIPT_ERROR = "__Z2H_ERROR__"

RECORDER_JS = r"""
(function () {
  var VERSION = 1;

  function nowFields() {
    var ms = Date.now();
    return {
      ts_unix_ms: ms,
      ts: new Date(ms).toISOString()
    };
  }

  function cssEscape(value) {
    value = String(value || "");
    if (window.CSS && typeof window.CSS.escape === "function") {
      return window.CSS.escape(value);
    }
    return value.replace(/[^a-zA-Z0-9_-]/g, function (char) {
      return "\\" + char;
    });
  }

  function trimText(value, maxLength) {
    value = String(value || "").replace(/\s+/g, " ").trim();
    if (value.length > maxLength) {
      return value.slice(0, maxLength - 3) + "...";
    }
    return value;
  }

  function selectorFor(element) {
    if (!element || element.nodeType !== 1) {
      return null;
    }
    if (element.id) {
      return "#" + cssEscape(element.id);
    }

    var parts = [];
    var current = element;
    while (current && current.nodeType === 1 && current !== document.documentElement && parts.length < 6) {
      var part = current.tagName.toLowerCase();
      var testId = current.getAttribute("data-testid") || current.getAttribute("data-test") || current.getAttribute("data-qa");
      var aria = current.getAttribute("aria-label");
      var name = current.getAttribute("name");
      if (testId) {
        part += "[data-testid=\"" + testId.replace(/"/g, "\\\"") + "\"]";
      } else if (name && ["input", "textarea", "select", "button"].indexOf(part) !== -1) {
        part += "[name=\"" + name.replace(/"/g, "\\\"") + "\"]";
      } else if (aria && ["button", "a"].indexOf(part) !== -1) {
        part += "[aria-label=\"" + aria.replace(/"/g, "\\\"") + "\"]";
      } else if (current.parentElement) {
        var index = 1;
        var sibling = current;
        while ((sibling = sibling.previousElementSibling)) {
          if (sibling.tagName === current.tagName) {
            index += 1;
          }
        }
        part += ":nth-of-type(" + index + ")";
      }
      parts.unshift(part);
      var candidate = parts.join(" > ");
      try {
        if (document.querySelectorAll(candidate).length === 1) {
          return candidate;
        }
      } catch (error) {
      }
      current = current.parentElement;
    }
    return parts.join(" > ");
  }

  function sensitiveElement(element) {
    if (!element) {
      return false;
    }
    var fields = [
      element.type,
      element.name,
      element.id,
      element.autocomplete,
      element.getAttribute && element.getAttribute("aria-label"),
      element.getAttribute && element.getAttribute("placeholder")
    ].join(" ");
    return /password|passcode|secret|token|credit|card|cc-|cvv|cvc|ssn/i.test(fields);
  }

  function valueInfo(element) {
    if (!element) {
      return {};
    }
    var tag = (element.tagName || "").toLowerCase();
    if (!("value" in element) && tag !== "select") {
      return {};
    }
    if (sensitiveElement(element)) {
      return {
        redacted: true,
        value_length: String(element.value || "").length
      };
    }
    if (element.type === "checkbox" || element.type === "radio") {
      return { checked: !!element.checked, value: String(element.value || "") };
    }
    if (tag === "select" && element.multiple) {
      return {
        value: Array.prototype.slice.call(element.selectedOptions).map(function (option) {
          return option.value;
        })
      };
    }
    return { value: trimText(element.value, 500) };
  }

  function elementInfo(element) {
    if (!element || element.nodeType !== 1) {
      return {};
    }
    var rect = element.getBoundingClientRect();
    return {
      selector: selectorFor(element),
      tag: (element.tagName || "").toLowerCase(),
      id: element.id || null,
      name: element.getAttribute("name"),
      role: element.getAttribute("role"),
      type: element.getAttribute("type"),
      href: element.href || null,
      aria_label: element.getAttribute("aria-label"),
      text: trimText(element.innerText || element.textContent || element.value || "", 160),
      x: Math.round(rect.left),
      y: Math.round(rect.top),
      width: Math.round(rect.width),
      height: Math.round(rect.height)
    };
  }

  function modifiers(event) {
    return {
      alt: !!event.altKey,
      ctrl: !!event.ctrlKey,
      meta: !!event.metaKey,
      shift: !!event.shiftKey
    };
  }

  function baseRow(eventType, event) {
    var row = nowFields();
    row.kind = "browser_action";
    row.schema_version = 1;
    row.event_type = eventType;
    row.page_url = location.href;
    row.page_title = document.title;
    if (event) {
      row.target = elementInfo(event.target);
      row.modifiers = modifiers(event);
    }
    return row;
  }

  function installRecorder() {
    var recorder = {
      version: VERSION,
      buffer: [],
      installed_at: new Date().toISOString(),
      push: function (row) {
        this.buffer.push(row);
      },
      pushInput: function (row) {
        var key = row.target && row.target.selector;
        for (var index = this.buffer.length - 1; index >= 0; index -= 1) {
          var existing = this.buffer[index];
          if (
            existing.event_type === "input" &&
            existing.target &&
            existing.target.selector === key &&
            row.ts_unix_ms - existing.ts_unix_ms < 2500
          ) {
            this.buffer[index] = row;
            return;
          }
        }
        this.buffer.push(row);
      },
      drain: function () {
        var rows = this.buffer.slice();
        this.buffer.length = 0;
        return rows;
      }
    };

    window.__z2hRecorder = recorder;
    recorder.push(baseRow("page_view"));

    document.addEventListener("click", function (event) {
      var row = baseRow("click", event);
      row.button = event.button;
      row.client_x = Math.round(event.clientX);
      row.client_y = Math.round(event.clientY);
      recorder.push(row);
    }, true);

    document.addEventListener("dblclick", function (event) {
      var row = baseRow("double_click", event);
      row.client_x = Math.round(event.clientX);
      row.client_y = Math.round(event.clientY);
      recorder.push(row);
    }, true);

    document.addEventListener("input", function (event) {
      var row = baseRow("input", event);
      row.value = valueInfo(event.target);
      recorder.pushInput(row);
    }, true);

    document.addEventListener("change", function (event) {
      var row = baseRow("change", event);
      row.value = valueInfo(event.target);
      recorder.push(row);
    }, true);

    document.addEventListener("submit", function (event) {
      var row = baseRow("submit", event);
      recorder.push(row);
    }, true);

    document.addEventListener("keydown", function (event) {
      if (
        event.key === "Enter" ||
        event.key === "Escape" ||
        event.key === "Tab" ||
        event.metaKey ||
        event.ctrlKey ||
        event.altKey
      ) {
        var row = baseRow("keydown", event);
        row.key = event.key;
        row.code = event.code;
        recorder.push(row);
      }
    }, true);

    var lastScrollAt = 0;
    window.addEventListener("scroll", function (event) {
      var now = Date.now();
      if (now - lastScrollAt < 500) {
        return;
      }
      lastScrollAt = now;
      var row = baseRow("scroll", event);
      row.scroll_x = Math.round(window.scrollX || 0);
      row.scroll_y = Math.round(window.scrollY || 0);
      recorder.push(row);
    }, true);
  }

  if (!window.__z2hRecorder || window.__z2hRecorder.version !== VERSION) {
    installRecorder();
  }

  return JSON.stringify(window.__z2hRecorder.drain());
}());
"""


def applescript_quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def run_osascript(script: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["osascript", "-e", script],
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def chrome_script() -> str:
    js = " ".join(line.strip() for line in RECORDER_JS.splitlines() if line.strip())
    return f'''
tell application "Google Chrome"
  if not running then return "{CHROME_NOT_RUNNING}"
  if (count of windows) = 0 then return "{NO_WINDOWS}"
  set d to ASCII character 31
  set out to ""
  set windowNumber to 0
  repeat with w in windows
    set windowNumber to windowNumber + 1
    set activeIndex to active tab index of w
    set tabNumber to 0
    repeat with t in tabs of w
      set tabNumber to tabNumber + 1
      set activeFlag to (tabNumber is activeIndex)
      set tabUrl to URL of t
      set tabTitle to title of t
      try
        set rowsJson to execute t javascript {applescript_quote(js)}
      on error errText
        set rowsJson to "{SCRIPT_ERROR}" & errText
      end try
      set out to out & (windowNumber as string) & d & (tabNumber as string) & d & (activeFlag as string) & d & tabUrl & d & tabTitle & d & rowsJson & linefeed
    end repeat
  end repeat
  return out
end tell
'''


def parse_bool(value: str) -> bool:
    return value.strip().lower() == "true"


def clean(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").strip()


def snapshot() -> tuple[list[dict[str, Any]], list[str], bool]:
    code, stdout, stderr = run_osascript(chrome_script())
    if code != 0:
        return [], [stderr or stdout or f"osascript exited {code}"], False
    if stdout == CHROME_NOT_RUNNING:
        return [], ["Google Chrome is not running."], False
    if stdout == NO_WINDOWS:
        return [], ["Google Chrome has no open windows."], True

    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    for line in stdout.splitlines():
        parts = line.split(DELIMITER, 5)
        if len(parts) < 6:
            continue
        window_index, tab_index, active, tab_url, tab_title, rows_json = parts
        if rows_json.startswith(SCRIPT_ERROR):
            message = rows_json.removeprefix(SCRIPT_ERROR).strip()
            if message:
                errors.append(message)
            continue
        try:
            tab_rows = json.loads(rows_json)
        except json.JSONDecodeError:
            errors.append(f"Chrome returned unreadable action data for {clean(tab_url)}")
            continue
        if not isinstance(tab_rows, list):
            continue
        for row in tab_rows:
            if not isinstance(row, dict):
                continue
            row.setdefault("kind", "browser_action")
            row["browser"] = "Google Chrome"
            row["window_index"] = int(window_index)
            row["tab_index"] = int(tab_index)
            row["active"] = parse_bool(active)
            row["tab_url"] = clean(tab_url)
            row["tab_title"] = clean(tab_title)
            rows.append(row)
    return rows, errors, True


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=True, sort_keys=True) + "\n")


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def run_once(output: Path) -> int:
    rows, errors, saw_chrome = snapshot()
    if rows:
        write_jsonl(output, rows)
        print(f"Wrote {len(rows)} Chrome website action rows to {output}")
        return 0

    if errors:
        for error in sorted(set(errors)):
            print(error, file=sys.stderr)
        return 4 if saw_chrome else 3

    print("No Chrome website action rows were available.", file=sys.stderr)
    return 3


def run_watch(output: Path, interval: float, heartbeat_seconds: float) -> None:
    print(f"Recording Chrome website actions to: {output}", flush=True)
    print("Stop with Ctrl-C. Full rows are written as JSONL.", flush=True)
    last_error = ""
    last_heartbeat = 0.0
    while True:
        rows, errors, _ = snapshot()
        if rows:
            write_jsonl(output, rows)
        if errors:
            message = "; ".join(sorted(set(errors)))[:500]
            if message != last_error:
                print(f"WARN Chrome website action capture: {message}", file=sys.stderr, flush=True)
                last_error = message
        elif last_error and time.time() - last_heartbeat >= heartbeat_seconds:
            print(f"INFO Chrome website action capture is running at {iso_now()}", flush=True)
            last_error = ""
            last_heartbeat = time.time()
        time.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", "-o", required=True, help="Path to Chrome action JSONL output")
    parser.add_argument("--interval", type=float, default=1.0, help="Polling interval in seconds")
    parser.add_argument("--heartbeat-seconds", type=float, default=60.0)
    parser.add_argument("--once", action="store_true", help="Inject once, write available rows, and exit")
    parser.add_argument("--watch", action="store_true", help="Poll until interrupted")
    args = parser.parse_args()

    if not shutil.which("osascript"):
        raise SystemExit("osascript is required on macOS")

    output = Path(args.output).expanduser()
    if args.once or not args.watch:
        raise SystemExit(run_once(output))

    try:
        run_watch(output, args.interval, args.heartbeat_seconds)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
