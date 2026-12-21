#!/usr/bin/env bash
# ---
# Diagnoses whether Taskwarrior's bulk "done" command, as invoked by
# run_task.py, actually changes task status, or silently no-ops due to
# the rc.bulk / rc.confirmation interaction, or due to how multiple
# uuids are passed on the command line. Creates temporary throwaway
# tasks, exercises several invocation variants, logs exit codes and
# resulting status for each, then deletes every task it created
# (one at a time, never in bulk, to avoid relying on the very
# mechanism under test for cleanup). This performs real Taskwarrior
# operations, not a dry run.
set -euo pipefail

TASK_BIN="$(command -v task || echo "$HOME/.local/bin/task")"
PROJECT_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
LOG_DIR="$PROJECT_ROOT/log"
LOG_FILE="$LOG_DIR/diagnose_bulk_done.log"
mkdir -p "$LOG_DIR"
: >"$LOG_FILE"

TEST_PROJECT="zzz_tasktree_diag_$$"
ALL_TEST_UUIDS=()
LAST_UUID=""

log() {
  echo "$1" | tee -a "$LOG_FILE"
}

cleanup() {
  log ""
  log "=== Cleanup: deleting ${#ALL_TEST_UUIDS[@]} test task(s), one at a time ==="
  for uuid in "${ALL_TEST_UUIDS[@]}"; do
    "$TASK_BIN" rc.confirmation=no "$uuid" delete >>"$LOG_FILE" 2>&1 || true
  done
}
trap cleanup EXIT

add_test_task() {
  # Creates one task and stores its uuid in LAST_UUID (avoiding command
  # substitution so ALL_TEST_UUIDS updates in the parent shell, and
  # avoiding bash 4.3+ namerefs for macOS compatibility). 
  local description="$1"
  "$TASK_BIN" rc.confirmation=no add project:"$TEST_PROJECT" -- "$description" >>"$LOG_FILE" 2>&1
  local uuid
  uuid="$(PYTHONUTF8=1 "$TASK_BIN" rc.confirmation=no +LATEST export 2>/dev/null \
    | PYTHONUTF8=1 python3 -c "import json,sys; print(json.load(sys.stdin)[0]['uuid'])")"
ALL_TEST_UUIDS+=("$uuid")
  LAST_UUID="$uuid"
}

status_of() {
  local uuid="$1"
  "$TASK_BIN" rc.confirmation=no "$uuid" export 2>/dev/null \
    | PYTHONUTF8=1 python3 -c "import json,sys; print(json.load(sys.stdin)[0]['status'])"
}

run_variant() {
  # $1 = human-readable label, rest = the exact "task" argv to run.
  local label="$1"
  shift
  log ""
  log "--- Variant: $label ---"
  log "Command: $TASK_BIN $*"
  set +e
  "$TASK_BIN" "$@" >>"$LOG_FILE" 2>&1
  local exit_code=$?
  set -e
  log "Exit code: $exit_code"
}

log_statuses() {
  local phase="$1"
  shift
  local i=1
  local uuid
  for uuid in "$@"; do
    log "  [$phase] task#$i ($uuid): $(status_of "$uuid")"
    i=$((i + 1))
  done
}

test_bulk_case() {
  # Isolates each variant with three fresh tasks and logs before/after status.
  local label="$1"
  local mode="$2"
  shift 2
  local u1 u2 u3
  add_test_task "$label #1"
  u1="$LAST_UUID"
  add_test_task "$label #2"
  u2="$LAST_UUID"
  add_test_task "$label #3"
  u3="$LAST_UUID"

  log ""
  log "=== Case: $label ==="
  log_statuses "before" "$u1" "$u2" "$u3"

  case "$mode" in
    space)
      run_variant "$label" "$@" "$u1" "$u2" "$u3" done
      ;;
    or)
      run_variant "$label" "$@" "$u1" or "$u2" or "$u3" done
      ;;
    comma)
      run_variant "$label" "$@" "$u1,$u2,$u3" done
      ;;
    single)
      run_variant "$label" "$@" "$u1" done
      ;;
  esac

  log_statuses "after" "$u1" "$u2" "$u3"
}

test_four_task_exact() {
  # Exceeds Taskwarrior's default bulk=3 threshold with exact app arguments.
  local label="exact app args (4 tasks, space-separated)"
  local u1 u2 u3 u4
  add_test_task "$label #1"
  u1="$LAST_UUID"
  add_test_task "$label #2"
  u2="$LAST_UUID"
  add_test_task "$label #3"
  u3="$LAST_UUID"
  add_test_task "$label #4"
  u4="$LAST_UUID"

  log ""
  log "=== Case: $label ==="
  log_statuses "before" "$u1" "$u2" "$u3" "$u4"
  run_variant "$label" rc.confirmation=no rc.bulk=0 "$u1" "$u2" "$u3" "$u4" done
  log_statuses "after" "$u1" "$u2" "$u3" "$u4"
}

log "Taskwarrior version: $("$TASK_BIN" --version 2>/dev/null || echo unknown)"
log "Test project: $TEST_PROJECT"

test_bulk_case "exact app args (3 tasks, space-separated)" space rc.confirmation=no rc.bulk=0
test_four_task_exact
test_bulk_case "explicit OR filter (3 tasks)" or rc.confirmation=no rc.bulk=0
test_bulk_case "comma-separated UUIDs (3 tasks)" comma rc.confirmation=no rc.bulk=0
test_bulk_case "space-separated, rc.bulk=100 (3 tasks)" space rc.confirmation=no rc.bulk=100
test_bulk_case "space-separated, no rc.bulk override (3 tasks)" space rc.confirmation=no
test_bulk_case "single task baseline (rc.bulk=0)" single rc.confirmation=no rc.bulk=0

log ""
log "Detailed log written to: $LOG_FILE"
