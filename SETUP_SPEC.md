# RunPod LTX 2.3 — LOCKED SETUP SPEC

> ⚠️ **HARD RULE — NEVER CHANGE:**
> **Storage type and GPU type are FIXED. We will NEVER change them, period.**
> Because of this, **every deploy is a fresh setup from scratch** (re-download models)
> if the original network volume / datacenter is unavailable.

## Locked Configuration

| Setting | Value | Notes |
|---|---|---|
| **GPU** | RTX 6000 Ada (48GB) | LTX 2.3 official recommended card |
| **Storage** | Network Volume, 120GB | Persistent, holds all models |
| **Datacenter** | US-KS-2 | Volume is locked to this DC |
| **Template** | Alchemist LTX-2.3 Cuda 12.8 (`0rk0cm3wex`) | |
| **Container disk** | 50GB | |
| **Cloud type** | SECURE preferred (reliable) | COMMUNITY = cheaper but flaky |

## Persistent IDs

| Item | ID |
|---|---|
| Network Volume | `g6vze9ctic` (ComfyUI Storage, 120GB @ US-KS-2) |
| RunPod API key | in `.env` as `RUNPOD_API_KEY` |
| User ID | `user_3EdkG2Gb6w9DEWWVPgIroVQjfwG` |

## The 7 Models (workflow: "10s LTX 2.3")

Already on volume `g6vze9ctic` (if volume is reused, NO re-download needed):

| Model | Source repo | Folder |
|---|---|---|
| 10Eros_v1-fp8mixed_learned.safetensors (29GB) | TenStrip/LTX2.3-10Eros | checkpoints |
| gemma_3_12B_it_fp8_e4m3fn.safetensors (13GB) | (template provides) | text_encoders |
| ltx-2.3-22b-distilled-lora-fro90_ceil72.safetensors | TenStrip/LTX2.3_Distilled_Lora_1.1_Experiments | loras |
| ltx-2.3-spatial-upscaler-x2-1.1.safetensors | Lightricks/LTX-2.3 | upscale_models |
| ltx2.3-ic-video-upscale-general-lora.safetensors | joyfox/LTX2.3-ICEdit-Insight (file: ...-general.safetensors, rename) | loras |
| ltx23_edit_anything_global_rank128_v1_9000steps.safetensors | Alissonerdx/LTX-LoRAs (file: ..._9000steps_adamw.safetensors, rename) | loras |
| 1xDeJPG_realplksr_otf.pth | github.com/Phhofm/models | upscale_models |

Full download command: `Desktop/ComfyUI/DOWNLOAD_COMMAND.txt`

## Workflow Fixes Applied

- `RTXVideoSuperResolution` node REMOVED (Windows-only, breaks on Linux).
  Fixed workflow: `Downloads/10s_LTX_2.3_runpod.json` (image passes node 740 → 597 directly)

## Standard Deploy Procedure (every time)

1. `python3 ~/Desktop/ComfyUI/runpod.py start` — tries RTX 6000 Ada + volume in US-KS-2
2. If volume's DC out of stock → fresh deploy elsewhere = **re-download all 7 models** (~10 min via web terminal)
3. Wait for ComfyUI (proxy URL `https://<podid>-8188.proxy.runpod.net`)
4. Models download: paste `DOWNLOAD_COMMAND.txt` into RunPod **web terminal** (SSH doesn't work — template has no sshd)
5. Load fixed workflow, generate

## Known Constraints

- **GraphQL API (api.runpod.io)** blocked by Cloudflare from this machine — use REST (`rest.runpod.io/v1`) only.
- **SSH** doesn't work with Alchemist template (no sshd) — use **web terminal** for shell.
- **48GB GPU stock** is frequently dry at US peak hours (evening). Best availability overnight.
- Auto-stop monitor stops pod after 30min idle to save money.

## Cost

- GPU: ~$0.77/hr (RTX 6000 Ada) — only while RUNNING
- Volume: $8.40/mo (120GB) — always, keeps models safe
- $0/hr when pod stopped
