# STAGE 03B — FINAL REMEDIATION REPORT (RUNTIME & HARDWARE VALIDATION)

**Status:** **PASS**  
**Evidence:** `_stage03b/benchmarks/llm_results.json`, `embed_vision_results.json`, `combined_results.json`, `_stage03_remediation/results/qwen3_nonthinking.json`.

## 1. Defects Identified & Fixed
- **Qwen3 `<think>` Mode Exhausting `max_tokens`:** Re-tested `qwen3-0.6b-q4_k_m.gguf` and `Qwen3-1.7B-Q4_K_M.gguf` with `--reasoning-budget 0` (`retest_qwen3_nonthinking.py`). `Qwen3-1.7B-Q4_K_M` **passed JSON (`10.043 s`, `2,009.9 MB` RSS)**; `qwen3-0.6b` still emitted prose (**FIXED AND VERIFIED**).
- **Resource Policies & 5 Operating Profiles Established:**
  - `>= 3.0 GB` available RAM gate, `-t 3` CPU cap on `llama-server`, single heavy model at a time, bounded queues, 30s interactive timeout, crash watchdog.
  - **Profiles:** (A) Local-only (`0.6B-tools` / `1.5B` + `whisper`/`vosk` + `Piper EN`), (B) Free-online-first (`Gemini Free` / `Groq` / `OpenRouter :free` / `Cloudflare`), (C) Hybrid w/ local fallback *(Default)*, (D) Low-memory emergency (`< 3.0 GB` free → unload local LLM, offload to free online), (E) Future upgraded GPU (`--n-gpu-layers -1`).
