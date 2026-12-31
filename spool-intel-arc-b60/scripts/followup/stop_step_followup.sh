#!/usr/bin/env bash
set -u
base=$(cd -- "$(dirname -- "$0")/.." && pwd)
f="$1"
if [ -s "$f" ]; then
 p=$(cat "$f")
 case "$p" in
 ''|*[!0-9]*) exit 1;;
 esac
 if [ -r "/proc/$p/cmdline" ]; then
   cmd=$(tr '\0' ' ' < "/proc/$p/cmdline")
   case "$cmd" in
    *"$base/followup/followup_runner.py"*|*"$base/followup/run_step_followup.sh"*)
      if [ "$(ps -o pgid= -p "$p" | tr -d ' ')" = "$p" ]; then
        kill -TERM -- "-$p" 2>/dev/null || true
        sleep 0.5
        kill -KILL -- "-$p" 2>/dev/null || true
      else
        kill -TERM "$p" 2>/dev/null || true
      fi
      ;;
   esac
 fi
 rm -f "$f"
fi
exit 0
