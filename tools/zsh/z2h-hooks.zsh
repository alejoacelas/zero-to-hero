# Zero to Hero zsh command capture hooks.
#
# Source this from ~/.zshrc:
#   source /path/to/zero-to-hero/tools/zsh/z2h-hooks.zsh

if [[ -n "${Z2H_ZSH_HOOKS_LOADED:-}" ]]; then
  return 0
fi
export Z2H_ZSH_HOOKS_LOADED=1

autoload -Uz add-zsh-hook

_z2h_now_ms() {
  if command -v perl >/dev/null 2>&1; then
    perl -MTime::HiRes=time -e 'printf "%d\n", time() * 1000'
  else
    printf '%s000\n' "$(date +%s)"
  fi
}

_z2h_iso_from_ms() {
  local ms="$1"
  local seconds=$((ms / 1000))
  local millis=$((ms % 1000))
  printf '%s.%03dZ\n' "$(date -u -r "$seconds" +%Y-%m-%dT%H:%M:%S)" "$millis"
}

_z2h_day_dir() {
  local base="${Z2H_BASE_DIR:-$HOME/Movies/zero-to-hero}"
  printf '%s\n' "${Z2H_DAY_DIR:-$base/day-$(date +%Y-%m-%d)}"
}

_z2h_session_id() {
  if [[ -z "${Z2H_TERMINAL_SESSION_ID:-}" ]]; then
    export Z2H_TERMINAL_SESSION_ID="terminal-$(date +%Y%m%d-%H%M%S)-$$"
  fi
  printf '%s\n' "$Z2H_TERMINAL_SESSION_ID"
}

_z2h_log_command() {
  local event="$1"
  local command_id="$2"
  local command_text="$3"
  local exit_status="$4"
  local ms ts day_dir out

  ms="$(_z2h_now_ms)"
  ts="$(_z2h_iso_from_ms "$ms")"
  day_dir="$(_z2h_day_dir)"
  out="$day_dir/terminal/commands.jsonl"
  mkdir -p "$day_dir/terminal"

  jq -cn \
    --arg kind "terminal_command" \
    --arg event "$event" \
    --arg ts "$ts" \
    --arg ts_unix_ms "$ms" \
    --arg session_id "$(_z2h_session_id)" \
    --arg command_id "$command_id" \
    --arg cwd "$PWD" \
    --arg shell "${SHELL:-zsh}" \
    --arg terminal "${TERM_PROGRAM:-}" \
    --arg command "$command_text" \
    --arg status_value "$exit_status" \
    '{
      kind: $kind,
      event: $event,
      ts: $ts,
      ts_unix_ms: ($ts_unix_ms | tonumber),
      session_id: $session_id,
      command_id: $command_id,
      cwd: $cwd,
      shell: $shell,
      terminal: $terminal,
      command: $command,
      status: (if $status_value == "" then null else ($status_value | tonumber) end)
    }' >> "$out" 2>/dev/null
}

_z2h_preexec() {
  Z2H_ACTIVE_COMMAND_ID="$(_z2h_session_id)-$(_z2h_now_ms)"
  Z2H_ACTIVE_COMMAND_TEXT="$1"
  _z2h_log_command "start" "$Z2H_ACTIVE_COMMAND_ID" "$Z2H_ACTIVE_COMMAND_TEXT" ""
}

_z2h_precmd() {
  local exit_status="$?"
  if [[ -n "${Z2H_ACTIVE_COMMAND_ID:-}" ]]; then
    _z2h_log_command "end" "$Z2H_ACTIVE_COMMAND_ID" "${Z2H_ACTIVE_COMMAND_TEXT:-}" "$exit_status"
    unset Z2H_ACTIVE_COMMAND_ID
    unset Z2H_ACTIVE_COMMAND_TEXT
  fi
}

if command -v jq >/dev/null 2>&1; then
  add-zsh-hook preexec _z2h_preexec
  add-zsh-hook precmd _z2h_precmd
fi
