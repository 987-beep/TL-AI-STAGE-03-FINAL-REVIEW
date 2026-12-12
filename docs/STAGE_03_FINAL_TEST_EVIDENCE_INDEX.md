# STAGE 03 — FINAL TEST EVIDENCE INDEX

## 1. Fresh v2 Remediation Scripts & Raw JSON Results (Executed 2026-12-12)
- `remediation/scripts/run_voice_remediation_v2.py` -> `remediation/results/stage03e_remediation_v2.json`
  - Silero VAD v5 schema & 6 fixture runs (silence, raw speech, normalized speech, mixed speech/silence, low-amp unnormalized, low-amp normalized)
  - Sherpa-ONNX Hindi TTS check (`FAILED_NO_FRONTEND`), Piper EN (`RTF=0.612`), Windows SAPI5 (`0.954s`)
  - STT comparison (`whisper_cpp_tiny`, `whisper_cpp_base`, `faster_whisper_tiny_int8`, `vosk_small_hi_0.22`) across EN, HI, Hinglish
  - Audio error recovery & combined E2E pipeline
- `remediation/scripts/run_vision_remediation_v2.py` -> `remediation/results/stage03d_remediation_v2.json`
  - YuNet + SFace 2-person normal vs `0.45x` low-light
  - MediaPipe diagnosis (`comp_2` 0-face root cause + YuNet-crop `>= 256px` fix)
  - Biometric vault (DPAPI, AES-256-GCM tamper `InvalidTag`, key rotation `v1->v2`, `secure_delete`, `wal_checkpoint(TRUNCATE)`)
  - Camera index 99 error recovery
- `remediation/scripts/run_model_remediation_v2.py` -> `remediation/results/stage03b_model_remediation_v2.json`
  - `Qwen3-0.6B-tools-Q4_K_M`, `qwen2.5-1.5b-instruct-q4_k_m`, `Qwen3-1.7B-Q4_K_M` across unconstrained JSON, schema-constrained JSON, `tool_calls`, and instruction following
- `remediation/scripts/run_live_integration_v2.py` -> `remediation/results/live_integration_v2.json`
  - Live service-level integration: Vision+Vault worker, `sqlite-vec` per-user isolation, `VAD -> STT -> llama-server -> Piper EN`, and failure recovery

## 2. Historical Baseline & Earlier Remediation Artifacts (Preserved for Auditability)
- `stage03b/benchmarks/*`, `stage03d/benchmarks/*`, `stage03e/benchmarks/*`
- `remediation/scripts/retest_qwen3_nonthinking.py`, `remediate_vision.py`, `remediate_voice.py` (historical buggy 512-sample VAD), `test_cross_stage_integration.py` (simulated contract checks)
