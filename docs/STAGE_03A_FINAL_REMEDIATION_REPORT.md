# STAGE 03A — FINAL REMEDIATION REPORT (INVENTORY, PROVENANCE & DISPOSITION)

**Status:** **PASS WITH EXPLICIT EXCEPTIONS** (`OpenJarvis_x64-setup.exe` unsigned; `flux-2-klein-4b-*` missing companions; transitive dependency licenses of unused reference archives not expanded).  
**Evidence:** Read-only Stage 03A inspection + `STAGE_03_FINAL_MODEL_AND_DEPENDENCY_MANIFEST.csv`.

## 1. Original Issues & Resolutions
- **10 `SparseFile`-flagged GGUFs:** Verified via Win32 `GetCompressedFileSizeW` (`Alloc == Bytes` to the exact byte) and full GGUF v3 tensor offset bounds (`Fits = True`, `UnknownTypes = 0`). **Status: VERIFIED.**
- **`flux-2-klein-4b-q4_0.gguf` / `Q8_0.gguf`:** Confirmed `KV=0` (raw diffusion tensor pack) and missing VAE/text-encoder companions; CPU-only `i3-6100T` impractical. **Disposition: Incomplete / Rejected.**
- **`Qwen3-ASR-0.6B` + `mmproj`:** Structurally valid GGUF (`qwen3vl` + `clip`), but Stage 03B proved `7.3–7.8 GB` RSS and `27–47 s`/clip. **Disposition: Rejected (for local runtime).**
- **3 `.exe` Installers:** `Jan_0.8.8` (Valid EV sig) and `OpenClawCompanion` (Valid timestamped sig) passed; `OpenJarvis_x64-setup.exe` is `NotSigned` (**FAIL / Do Not Execute**).

## 2. Final 19-Model Disposition Summary
- **Primary Candidates (5):** `Qwen3-0.6B-tools-Q4_K_M.gguf`, `qwen2.5-1.5b-instruct-q4_k_m.gguf`, `qwen3-embedding-0.6b-q8_0.gguf`, `Qwen3-1.7B-Q4_K_M.gguf` (with `--reasoning-budget 0`), `Qwen2.5-Coder-1.5B-Instruct-Q3_K_M.gguf`.
- **Specialist Candidates (3):** `Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf` + `mmproj-Qwen2.5-VL-3B-Instruct-Q8_0.gguf` (solo on-demand vision), `phi-4-mini-instruct-q4_k_m.gguf` (heavy batch), `qwen2.5-coder-3b-instruct-q4_k_m (1).gguf` (heavy batch).
- **Experimental (2):** `Qwen2.5-Math-1.5B-Instruct-Q4_K_M.gguf`, `SmolLM2-1.7B-Instruct-Q4_K_M.gguf`.
- **Incomplete / Rejected (9):** `flux-2-klein-4b-q4_0/Q8_0` (Incomplete), `Qwen3-ASR-0.6B` + `mmproj` (Incompatible/Too heavy), `qwen3-0.6b-q4_k_m` (failed JSON even w/ `--reasoning-budget 0`), `Qwen3-1.7B-Q3_K_M`, `Qwen3-4B-Q4_K_M/Q4_K_S` (`4.5–4.6 GB` RSS, `~8 tok/s`).
