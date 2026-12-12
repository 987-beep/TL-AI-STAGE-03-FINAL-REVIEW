# STAGE 03A — FINAL REMEDIATION REPORT (INVENTORY, PROVENANCE & COMPATIBILITY)

**Status:** PASS WITH EXPLICIT EXCEPTIONS  
**Verification Basis:** Read-only audit of `A:\KAATYA TL BROS\Models` (19 GGUF files, 25.79 GiB) and `A:\KAATYA TL BROS\DOWNLOD NEED SOFWARE SELCTED` (9 software assets, 1.31 GiB), preserved intact.

## 1. Software Assets Audit (`DOWNLOD NEED SOFWARE SELCTED`)
- **Verified Source Archives (6):** `dify-main.zip`, `Hermes-Studio-main.zip`, `jan-main.zip`, `mission-control-main.zip`, `openclaw-main.zip`, `OpenJarvis-main.zip` — read-only inspected, licenses documented.
- **Verified Signed Installers (2):** `Jan_0.8.8_x64-setup.exe`, `OpenClawCompanion-Setup-x64.exe` — valid Authenticode signatures (not executed).
- **Blocked/Rejected Asset (1):** `OpenJarvis_x64-setup.exe` — **EXCLUDED** (failed Authenticode signature verification; must not be executed).

## 2. GGUF Model Inventory & Runtime Eligibility (19 Files)
- **Eligible for CPU-Only 16 GB RAM Host (i3-6100T):**
  - `Qwen3-0.6B-tools-Q4_K_M.gguf` — Primary low-RAM tool/router candidate (`~934 MB` RSS, `--reasoning-budget 0` required).
  - `qwen2.5-1.5b-instruct-q4_k_m.gguf` — High-accuracy structured JSON & instruction fallback (`~1,705 MB` RSS; requires `>= 3.0 GB` pre-load free RAM gate).
  - `qwen3-0.6b-q4_k_m.gguf`, `Qwen3-1.7B-Q4_K_M.gguf` (note: `1.7B` timed out at `46.028s` under `~3.8 GB` host free RAM in v2 retest; gated by `>= 3.0 GB` RAM check).
  - `Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf` + `mmproj` — On-demand vision-language (`~4.1 GB` RSS, `~13s` latency; mutually exclusive with other LLMs).
  - `nomic-embed-text-v1.5.Q4_K_M.gguf` — Local embeddings.
- **Incomplete / Excluded Assets:**
  - `flux-2-klein-4b-*` — **BLOCKED / INCOMPLETE** (missing companion diffusion/text-encoder/VAE components; excluded from runtime).
  - Larger `7B+` / `8B+` GGUFs — **OFFLOADED / INELIGIBLE FOR REALTIME CPU** on 2C/4T i3-6100T with 15.88 GB RAM.
