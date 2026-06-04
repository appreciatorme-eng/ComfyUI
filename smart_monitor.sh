#!/bin/bash
# Smart monitor: only stops pod when API confirms idle for 30 min straight.
# Distinguishes "ComfyUI unreachable from Mac" (could be proxy hiccup) from "pod actually idle".
source /Users/justforfun/Desktop/ComfyUI/.env

COMFY_URL="https://${RUNPOD_POD_ID}-8188.proxy.runpod.net"
MAX_IDLE=1800       # 30 min of confirmed idle
PROXY_GRACE=600     # 10 min of "unreachable" before we count it
CHECK=60
MIN_BAL=2

idle=0
unreach=0
echo "🛡️ Smart monitor: pod=$RUNPOD_POD_ID | stop after 30min confirmed-idle | tolerates 10min proxy hiccups"
while true; do
  sleep $CHECK

  # Balance hard-stop
  BAL=$(curl -s -A "Mozilla/5.0" -X POST "https://api.runpod.io/graphql?api_key=$RUNPOD_API_KEY" \
    -H "Content-Type: application/json" \
    -d '{"query":"{ myself { clientBalance } }"}' 2>/dev/null | \
    python3 -c "import sys,json; d=json.load(sys.stdin); print(d['data']['myself']['clientBalance'])" 2>/dev/null)
  if python3 -c "exit(0 if float('${BAL:-99}') < $MIN_BAL else 1)" 2>/dev/null; then
    echo "💸 Balance \$$BAL — stopping"
    curl -s -X POST -H "Authorization: Bearer $RUNPOD_API_KEY" \
      "https://rest.runpod.io/v1/pods/$RUNPOD_POD_ID/stop" > /dev/null
    exit 0
  fi

  # Check ComfyUI queue
  QUEUE=$(curl -s -A "Mozilla/5.0" --max-time 15 "$COMFY_URL/queue" 2>/dev/null)
  RUNNING=$(echo "$QUEUE" | python3 -c "
import sys,json
try:
    d=json.load(sys.stdin)
    print(len(d.get('queue_running',[]))+len(d.get('queue_pending',[])))
except: print('UNREACH')
" 2>/dev/null)

  if [ "$RUNNING" = "UNREACH" ]; then
    unreach=$((unreach + CHECK))
    # Only count toward idle if proxy unreachable for >10min straight
    if [ "$unreach" -ge "$PROXY_GRACE" ]; then
      idle=$((idle + CHECK))
      echo "[$(date '+%H:%M')] ⚠️  Proxy unreachable ${unreach}s (>${PROXY_GRACE}s threshold) → counting as idle: ${idle}s"
    else
      echo "[$(date '+%H:%M')] ⚠️  Proxy hiccup ${unreach}s (grace ${PROXY_GRACE}s — not counting)"
    fi
  elif [ "${RUNNING:-0}" -gt "0" ] 2>/dev/null; then
    idle=0; unreach=0
    echo "[$(date '+%H:%M')] 🎬 Generating ($RUNNING jobs) | balance: \$$BAL"
  else
    unreach=0
    idle=$((idle + CHECK))
    rem=$(( (MAX_IDLE - idle) / 60 ))
    echo "[$(date '+%H:%M')] 💤 Idle $((idle/60))min/30min — stops in ${rem}min | balance: \$$BAL"
  fi

  if [ "$idle" -ge "$MAX_IDLE" ]; then
    echo "⏰ 30min confirmed idle — stopping"
    curl -s -X POST -H "Authorization: Bearer $RUNPOD_API_KEY" \
      "https://rest.runpod.io/v1/pods/$RUNPOD_POD_ID/stop" > /dev/null
    echo "✅ Stopped"
    exit 0
  fi
done
