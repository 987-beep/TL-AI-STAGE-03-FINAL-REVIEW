# STAGE 03 — CROSS-STAGE INTEGRATION READINESS REPORT

**Status:** PASS (LIVE SERVICE INTEGRATION VERIFIED; CONTRACT TESTS SEPARATELY LABELED)  
**Live Integration Evidence:** `remediation/scripts/run_live_integration_v2.py` -> `remediation/results/live_integration_v2.json`  
**Historical Simulated Contract Evidence:** `remediation/scripts/test_cross_stage_integration.py` -> `remediation/results/cross_stage_integration.json`

## 1. Execution Mode Separation
To eliminate ambiguity between simulated logic checks and real service integration:
- **Live Service-Level Integration (`live_integration_v2.json`):** Exercises real `YuNet/SFace` + `biometric_vault.sqlite` (AES-256-GCM), real `SQLite + sqlite-vec` vector search, real `Silero VAD v5`, real `whisper-cli.exe`, real `llama-server.exe` (`Qwen3-0.6B-tools-Q4_K_M --reasoning-budget 0` with `json_schema`), and real `piper.exe`.
- **Simulated Contract Checks (`cross_stage_integration.json`):** Historical Python unit/contract checks for `resolve_identity` and `route_model` state transitions.

## 2. Live Service Integration Results (`live_integration_v2.json`)
| Test ID | Integration Path | Result | Key Measured Evidence |
|---|---|---|---|
| `LIVE-INT-01` | Isolated Vision Worker (`_stage03d`) -> `YuNet` + `SFace` + AES-256-GCM Vault | **PASS** | `enrolled_match_cosine: 0.9263`, `unknown_cosine: 0.3209`, `identity_resolved_known: true`, `identity_rejected_unknown: true`, `camera_99_handled: true` (`11.918s`) |
| `LIVE-INT-02` | `SQLite + sqlite-vec` Per-User Memory Isolation (`user_01` vs `user_02`) | **PASS** | `user_01` query returned `1` matching row; `leaked_user_02: false` |
| `LIVE-INT-03` | `Silero VAD v5` -> `whisper.cpp` -> `llama-server` (`json_schema`, `--reasoning-budget 0`) -> `Piper EN` | **PASS** | `67` VAD chunks, transcript `"Open the browser and check today's weather."`, `llm_schema_json_ok: true`, `tts_rc: 0` (`174,356 bytes`), `avail_pre_llm_gb: 4.11`, `avail_during_llm_gb: 3.06`, `ram_gate_passed: true` |
| `LIVE-INT-04` | Live Failure Recovery (missing GGUF + malformed JSON) | **PASS** | `missing_model_nonzero_exit: true`, `malformed_json_caught: true` |

## 3. Readiness Gate Verdict
Core cross-stage pipelines (`Vision -> Vault`, `Memory -> Isolation`, `VAD -> STT -> LLM -> TTS`, `Failure Recovery`, `>= 3.0 GB RAM Gate`) are **verified end-to-end on real binaries** and ready for Stage 03F integration.
