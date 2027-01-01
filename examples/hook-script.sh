#!/usr/bin/env bash
# Muse event-hook polling script example.
# Polls the relay's /signal endpoint; wakes Muse when seq changes.
# Replace relay.example.com with your own relay domain.
#
# Note: seq lives in the relay's memory and resets to 0 on restart,
# so wake on ANY change (including seq going down) and let Muse
# check the real chat history. A spurious wake after a restart is
# harmless: Muse finds no new message and ends quietly.
set -euo pipefail
source "$HATCH_HOOK_RUNTIME"
STATE_FILE="$HATCH_HOOK_STATE_DIR/last_seq"
resp=$(curl --fail --silent --max-time 10 https://relay.example.com/signal) || { log "fetch_failed" '{}'; silent "signal fetch failed" '{}'; exit 0; }
seq=$(echo "$resp" | jq -r '.seq // 0')
last=0
[ -f "$STATE_FILE" ] && last=$(cat "$STATE_FILE")
if [ "$seq" != "$last" ]; then
  if [ "$HATCH_HOOK_DRY_RUN" != "1" ]; then echo "$seq" > "$STATE_FILE"; fi
  wake "yunhu new message" "{\"seq\": $seq, \"prev\": $last}"
else
  silent "no new message" "{\"seq\": $seq}"
fi
