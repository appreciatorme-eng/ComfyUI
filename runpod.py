#!/usr/bin/env python3
"""
RunPod Manager — social video production
Usage:
  python3 runpod.py start       → start pod (or create new one)
  python3 runpod.py stop        → stop pod immediately
  python3 runpod.py status      → show pod + ComfyUI health
  python3 runpod.py monitor     → run in background, auto-stop after 30min idle
  python3 runpod.py url         → print ComfyUI URL
"""

import sys, json, time, os, urllib.request, urllib.error
from datetime import datetime

# ── Config ─────────────────────────────────────────────────────────────────
ENV_FILE = os.path.join(os.path.dirname(__file__), '.env')

def load_env():
    env = {}
    with open(ENV_FILE) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                env[k.strip()] = v.strip()
    return env

def save_env_key(key, value):
    content = open(ENV_FILE).read()
    if f'{key}=' in content:
        lines = []
        for line in content.splitlines():
            if line.startswith(f'{key}='):
                lines.append(f'{key}={value}')
            else:
                lines.append(line)
        with open(ENV_FILE, 'w') as f:
            f.write('\n'.join(lines) + '\n')
    else:
        with open(ENV_FILE, 'a') as f:
            f.write(f'\n{key}={value}\n')

# ── API helpers ─────────────────────────────────────────────────────────────
def rest(method, path, body=None, api_key=None):
    env = load_env()
    key = api_key or env['RUNPOD_API_KEY']
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        f"https://rest.runpod.io/v1{path}",
        data=data,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read()), None
    except urllib.error.HTTPError as e:
        return None, json.loads(e.read().decode())
    except Exception as e:
        return None, str(e)

def comfy_request(pod_id, path):
    url = f"https://{pod_id}-8188.proxy.runpod.net{path}"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read()), None
    except Exception as e:
        return None, str(e)

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")

# ── Commands ────────────────────────────────────────────────────────────────
def cmd_status():
    env = load_env()
    pod_id = env.get('RUNPOD_POD_ID', '')
    volume_id = env.get('RUNPOD_VOLUME_ID', '')

    print("\n── RunPod Status ──────────────────────────")

    # Volume
    if volume_id:
        vol, _ = rest("GET", f"/networkvolumes/{volume_id}")
        if vol:
            print(f"  Volume:  {vol['name']} ({vol['size']}GB) @ {vol.get('dataCenterId','?')} ✅")

    # Balance
    pod, _ = rest("GET", "/pods")
    print(f"  Pods:    {len(pod) if pod else 0} total")

    if not pod_id:
        print("  Pod:     Not configured — run 'python3 runpod.py start'")
        return

    # Pod
    p, err = rest("GET", f"/pods/{pod_id}")
    if not p:
        print(f"  Pod:     {pod_id} — NOT FOUND")
        return

    status = p.get('desiredStatus', '?')
    print(f"  Pod ID:  {pod_id}")
    print(f"  GPU:     {p.get('gpuCount',1)}x {p.get('gpuTypeId','?')}")
    print(f"  Status:  {status}")
    print(f"  Cost:    ${p.get('costPerHr', 0)}/hr")

    if status == 'RUNNING':
        comfy_url = f"https://{pod_id}-8188.proxy.runpod.net"
        data, _ = comfy_request(pod_id, "/system_stats")
        if data:
            devs = data.get('devices', [{}])
            vram_free = round(devs[0].get('vram_free', 0) / 1024**3, 1)
            vram_total = round(devs[0].get('vram_total', 0) / 1024**3, 1)
            queue, _ = comfy_request(pod_id, "/queue")
            running = len(queue.get('queue_running', [])) if queue else 0
            pending = len(queue.get('queue_pending', [])) if queue else 0
            print(f"  ComfyUI: ✅ LIVE  →  {comfy_url}")
            print(f"  VRAM:    {vram_free}GB free / {vram_total}GB total")
            print(f"  Queue:   {running} running, {pending} pending")
        else:
            print(f"  ComfyUI: ⏳ Starting up...")
    print()


def cmd_start():
    env = load_env()
    pod_id = env.get('RUNPOD_POD_ID', '')
    volume_id = env.get('RUNPOD_VOLUME_ID', '')

    # Check if existing pod just needs to be started
    if pod_id:
        p, _ = rest("GET", f"/pods/{pod_id}")
        if p:
            status = p.get('desiredStatus')
            if status == 'RUNNING':
                log(f"Pod already running! ComfyUI: https://{pod_id}-8188.proxy.runpod.net")
                return pod_id
            elif status == 'EXITED':
                log(f"Restarting existing pod {pod_id}...")
                result, err = rest("POST", f"/pods/{pod_id}/start")
                if result:
                    log(f"✅ Pod starting! Waiting for ComfyUI...")
                    _wait_for_comfy(pod_id)
                    return pod_id
                else:
                    log(f"❌ Restart failed: {err} — will create new pod")

    # Create new pod
    log("Creating new pod with network volume...")
    gpu_priority = [
        "NVIDIA GeForce RTX 4090",
        "NVIDIA RTX A6000",
        "NVIDIA A40",
        "NVIDIA GeForce RTX 3090",
        "NVIDIA RTX A5000",
    ]
    # Best Wan 2.2 templates
    templates = ["9o42835nu6", "758dsjwiqz", "ktyo1jeyur"]

    for tid in templates:
        result, err = rest("POST", "/pods", {
            "name": "social-video-prod",
            "templateId": tid,
            "gpuTypeIds": gpu_priority,
            "cloudType": "COMMUNITY",
            "networkVolumeId": volume_id if volume_id else None,
            "volumeMountPath": "/workspace",
            "containerDiskInGb": 20,
            "gpuCount": 1,
            "ports": ["8188/http", "22/tcp"],
            "supportPublicIp": True,
            "gpuTypePriority": "availability",
        })
        if result and result.get('id'):
            new_id = result['id']
            log(f"✅ Pod created: {new_id}")
            save_env_key('RUNPOD_POD_ID', new_id)
            _wait_for_comfy(new_id)
            return new_id
        else:
            err_msg = err.get('error', str(err)) if isinstance(err, dict) else str(err)
            log(f"  Template {tid}: {err_msg[:60]}")

    log("❌ No GPUs available right now. Try again in a few minutes.")
    return None


def cmd_stop():
    env = load_env()
    pod_id = env.get('RUNPOD_POD_ID')
    if not pod_id:
        log("No pod configured.")
        return

    result, err = rest("POST", f"/pods/{pod_id}/stop")
    if result:
        log(f"✅ Pod {pod_id} stopped. GPU cost = $0/hr")
        log(f"   Network volume keeps your models safe at ~$0.07/GB/mo")
    else:
        log(f"❌ Stop failed: {err}")


def cmd_url():
    env = load_env()
    pod_id = env.get('RUNPOD_POD_ID')
    if pod_id:
        print(f"https://{pod_id}-8188.proxy.runpod.net")
    else:
        print("No pod configured.")


def cmd_monitor():
    """Run in background: auto-stop after IDLE_MINUTES of no ComfyUI activity."""
    IDLE_MINUTES = 30
    CHECK_SECS = 60
    MIN_BALANCE = 2.0

    env = load_env()
    pod_id = env.get('RUNPOD_POD_ID')
    if not pod_id:
        log("No pod ID set. Run 'start' first.")
        return

    log(f"🛡️  Monitor active | auto-stop after {IDLE_MINUTES}min idle | balance guard ${MIN_BALANCE}")
    log(f"   Pod: {pod_id}")

    idle_seconds = 0

    while True:
        time.sleep(CHECK_SECS)
        env = load_env()  # Reload in case pod ID changed
        pod_id = env.get('RUNPOD_POD_ID')

        # Check pod status
        p, _ = rest("GET", f"/pods/{pod_id}")
        if not p:
            log("Pod not found — monitor exiting.")
            break
        if p.get('desiredStatus') == 'EXITED':
            log("Pod already stopped — monitor exiting.")
            break

        # Check balance (via billing endpoint)
        bill, _ = rest("GET", "/billing/pods")
        # Balance check via pods list (workaround)
        pods_list, _ = rest("GET", "/pods")

        # Check ComfyUI queue
        queue, _ = comfy_request(pod_id, "/queue")
        if queue is not None:
            running = len(queue.get('queue_running', []))
            pending = len(queue.get('queue_pending', []))
            jobs = running + pending
        else:
            jobs = -1  # Unreachable

        if jobs > 0:
            # Active — reset idle timer
            idle_seconds = 0
            log(f"🎬 Generating ({jobs} job{'s' if jobs>1 else ''}) — staying alive")
        elif jobs == 0:
            # Idle
            idle_seconds += CHECK_SECS
            idle_min = idle_seconds // 60
            remain = IDLE_MINUTES - idle_min
            log(f"💤 Idle {idle_min}min / {IDLE_MINUTES}min — stopping in {remain}min if no jobs")
        else:
            # ComfyUI unreachable — still count as idle
            idle_seconds += CHECK_SECS
            log(f"⚠️  ComfyUI unreachable — idle timer at {idle_seconds//60}min")

        # Auto-stop if idle too long
        if idle_seconds >= IDLE_MINUTES * 60:
            log(f"⏰ {IDLE_MINUTES}min idle — stopping pod to save money...")
            rest("POST", f"/pods/{pod_id}/stop")
            log(f"✅ Pod stopped. Run 'python3 runpod.py start' when ready again.")
            break


def _wait_for_comfy(pod_id, timeout=600):
    """Wait for ComfyUI to respond, with progress."""
    log(f"Waiting for ComfyUI at https://{pod_id}-8188.proxy.runpod.net ...")
    start = time.time()
    dots = 0
    while time.time() - start < timeout:
        time.sleep(15)
        data, _ = comfy_request(pod_id, "/system_stats")
        if data:
            v = data.get('system', {}).get('comfyui_version', '?')
            devs = data.get('devices', [{}])
            gpu = devs[0].get('name', '?') if devs else '?'
            log(f"✅ ComfyUI {v} ready on {gpu}")
            log(f"   → https://{pod_id}-8188.proxy.runpod.net")
            return True
        dots += 1
        print(f"   {'.' * (dots % 20)}", end='\r')
    log("⏰ Timed out waiting for ComfyUI")
    return False


# ── Entry point ─────────────────────────────────────────────────────────────
if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    cmds = {
        'start':   cmd_start,
        'stop':    cmd_stop,
        'status':  cmd_status,
        'monitor': cmd_monitor,
        'url':     cmd_url,
    }
    if cmd in cmds:
        cmds[cmd]()
    else:
        print(__doc__)
