# STAGE 03B — FINAL REMEDIATION REPORT (RUNTIME, HARDWARE & MODEL SELECTION)

**Status:** PASS WITH EXPLICIT EXCEPTIONS  
**Fresh Execution Evidence:** `remediation/scripts/run_model_remediation_v2.py` -> `remediation/results/stage03b_model_remediation_v2.json`  
**Historical Baseline Evidence:** `stage03b/benchmarks/llm_results.json`, `embed_vision_results.json`, `combined_results.json`

## 1. Hardware & Environment Baseline
- **CPU/RAM/OS:** Intel Core i3-6100T (2C/4T, 3.20 GHz), 15.88 GB RAM, Intel HD Graphics 530 (no dGPU), Windows 10 Home 22H2 (Build 19045.7548).
- **Toolchains:** Python 3.14.7, Rust 1.100.0, Tauri v2.13.0 (`tl_tauri_probe.exe`), `llama.cpp b13171`, `whisper.cpp b5907`, `Piper 2023.11.14-2`.

## 2. Fresh v2 Model Selection & Structured Output Results (`stage03b_model_remediation_v2.json`)
Executed via `llama-server.exe` (`--jinja`, `-c 2048`, `-t 3`, `--reasoning-budget 0` for Qwen3):

| Model | Load (s) | RSS (MB) | Post-Load Free RAM (GB) | Unconstrained JSON | Schema-Constrained JSON (`strict: true`) | Tool Calling + No-Tool Resist | Instruction Following (3 bullets <= 8 words) |
|---|---:|---:|---:|---|---|---|---|
| `Qwen3-0.6B-tools-Q4_K_M.gguf` | 2.110 | 933.7 | 3.45 | **PASS** (`0.893s`, `32.51 tok/s`) | **FAIL** (`{"sum": 17, "ok": true}` — valid syntax, wrong math) | **PASS** (`3.241s`) | **FAIL** (3 bullets, >8 words each) |
| `qwen2.5-1.5b-instruct-q4_k_m.gguf` | 13.647 | 1704.5 | 2.38 (< 3.0 GB gate!) | **PASS** (`8.770s`, `4.02 tok/s`) | **PASS** (`2.782s`, `15.70 tok/s`, `sum=42`) | **PASS** (`11.020s`) | **PASS** (`9.627s`, 3/3 bullets <= 8 words) |
| `Qwen3-1.7B-Q4_K_M.gguf` | 46.028 | — | — | **ERROR** (Server failed to become ready in 45s under ~3.8 GB host free RAM) | — | — | — |

## 3. Engineering Conclusions & Reconciled Routing Policy
1. **Why historical `Qwen3-0.6B-tools` failed JSON:** Without `--reasoning-budget 0`, Qwen3 spent `max_tokens` inside `<think>` tags. With `--reasoning-budget 0`, unconstrained JSON passes at `32.51 tok/s`.
2. **Small-model capability limits:** Even with `response_format: json_schema`, `0.6B` makes arithmetic/instruction-length errors (`17` instead of `42`). Use `Qwen3-0.6B-tools` for fast routing/tool-dispatch and `>= 3.0 GB` RAM-safe operation; escalate complex reasoning/strict schema tasks to `qwen2.5-1.5b-instruct` (when free RAM allows >= 3.0 GB post-load or sequential swap) or **Free Online AI** (Gemini/Groq/OpenRouter free tiers).
3. **RAM Safety Gate (`>= 3.0 GB`):** Confirmed mandatory. Under host background load (~3.8 GB free), `1.5B` dipped free RAM to `2.38 GB` and `1.7B` timed out loading.
