#!/bin/bash
# Downloads all models for the "10s LTX 2.3" workflow
# Run this ON THE RUNPOD POD (via web terminal or SSH)
# Models go to the network volume at /workspace/ComfyUI/models/

set -e
cd /workspace/ComfyUI/models 2>/dev/null || cd /ComfyUI/models 2>/dev/null || { echo "ComfyUI models dir not found"; exit 1; }

echo "📁 Models dir: $(pwd)"
mkdir -p checkpoints loras upscale_models text_encoders

# Install hf cli if missing
pip install -q huggingface_hub[hf_transfer] 2>/dev/null || true
export HF_HUB_ENABLE_HF_TRANSFER=1

dl() {  # dl <repo> <file_in_repo> <dest_dir> <final_name>
  local repo="$1" file="$2" dest="$3" name="$4"
  if [ -f "$dest/$name" ]; then
    echo "✅ Already have: $name"
    return
  fi
  echo "⬇️  $name  ($repo)"
  hf download "$repo" "$file" --local-dir /tmp/hf_dl
  mv "/tmp/hf_dl/$file" "$dest/$name"
  echo "✅ Done: $name"
}

echo ""
echo "=== 1/7  Main checkpoint (29GB) ==="
dl "TenStrip/LTX2.3-10Eros" "10Eros_v1-fp8mixed_learned.safetensors" "checkpoints" "10Eros_v1-fp8mixed_learned.safetensors"

echo ""
echo "=== 2/7  Gemma text encoder (13GB) ==="
dl "Kijai/LTX2.3_comfy" "gemma_3_12B_it_fp8_e4m3fn.safetensors" "text_encoders" "gemma_3_12B_it_fp8_e4m3fn.safetensors" \
  || dl "Lightricks/LTX-2.3" "gemma_3_12B_it_fp8_e4m3fn.safetensors" "text_encoders" "gemma_3_12B_it_fp8_e4m3fn.safetensors"

echo ""
echo "=== 3/7  Distilled LoRA (1.4GB) ==="
dl "TenStrip/LTX2.3_Distilled_Lora_1.1_Experiments" "ltx-2.3-22b-distilled-lora-fro90_ceil72.safetensors" "loras" "ltx-2.3-22b-distilled-lora-fro90_ceil72.safetensors"

echo ""
echo "=== 4/7  Spatial upscaler (1GB) ==="
dl "Lightricks/LTX-2.3" "ltx-2.3-spatial-upscaler-x2-1.1.safetensors" "upscale_models" "ltx-2.3-spatial-upscaler-x2-1.1.safetensors"

echo ""
echo "=== 5/7  IC video upscale LoRA ==="
dl "joyfox/LTX2.3-ICEdit-Insight" "ltx2.3-ic-video-upscale-general.safetensors" "loras" "ltx2.3-ic-video-upscale-general-lora.safetensors"

echo ""
echo "=== 6/7  Edit-anything IC LoRA ==="
dl "Alissonerdx/LTX-LoRAs" "ltx23_edit_anything_global_rank128_v1_9000steps_adamw.safetensors" "loras" "ltx23_edit_anything_global_rank128_v1_9000steps.safetensors"

echo ""
echo "=== 7/7  JPEG de-artifact upscaler ==="
if [ ! -f "upscale_models/1xDeJPG_realplksr_otf.pth" ]; then
  wget -q "https://github.com/Phhofm/models/releases/download/1xDeJPG_realplksr_otf/1xDeJPG_realplksr_otf.pth" \
    -O "upscale_models/1xDeJPG_realplksr_otf.pth" 2>/dev/null \
    || hf download "Phips/1xDeJPG_realplksr_otf" "1xDeJPG_realplksr_otf.pth" --local-dir /tmp/dejpg && mv /tmp/dejpg/*.pth upscale_models/1xDeJPG_realplksr_otf.pth
  echo "✅ Done: 1xDeJPG"
else
  echo "✅ Already have: 1xDeJPG"
fi

echo ""
echo "🎉 ALL MODELS DOWNLOADED!"
echo "Restart ComfyUI to load them."
du -sh checkpoints loras upscale_models text_encoders 2>/dev/null
