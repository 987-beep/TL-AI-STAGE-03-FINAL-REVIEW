# STAGE 03 — FINAL TEST EVIDENCE INDEX

| Stage | Artifact / Raw JSON / Script | What It Establishes |
|---|---|---|
| **03B** | `_stage03b/benchmarks/run_llm_suite.py` & `llm_results.json` | 12 Priority A/B LLMs, tok/s, TTFT, RSS, JSON, tool calling |
| **03B** | `_stage03b/benchmarks/run_embed_vision.py` & `embed_vision_results.json` | `qwen3-embedding-0.6b` (`1.08s`, `643MB`) & `Qwen2.5-VL-3B` (`4.1GB`, `13.08s`) |
| **03B** | `_stage03b/benchmarks/run_combined_suite.py` & `combined_results.json` | Tauri `2.13.0` probe (`151-284MB`) + Combined Tests A–E (`6.57-6.86GB` free) |
| **03D** | `_stage03d/benchmarks/run_vision_bench.py` & `vision_results.json` | `Lenovo EasyCamera` `5.11 FPS`, YuNet/SFace/MediaPipe, Tests A–G |
| **03E** | `_stage03e/benchmarks/run_voice_bench_03e.py` & `stage03e_results.json` | Kokoro `RTF 13-15`, WeSpeaker `0.63-0.86` vs `0.00-0.20`, Silero VAD |
| **Rem 03B** | `_stage03_remediation/scripts/retest_qwen3_nonthinking.py` & `qwen3_nonthinking.json` | `Qwen3-1.7B` JSON pass with `--reasoning-budget 0` |
| **Rem 03D** | `_stage03_remediation/scripts/remediate_vision.py` & `stage03d_remediation.json` | Real-photo 2-person/low-light, DPAPI+AES-GCM+rotation+`secure_delete` |
| **Rem 03E** | `_stage03_remediation/scripts/remediate_voice.py` & `stage03e_remediation.json` | `vosk-small-hi` `1.43s` exact HI, `faster-whisper` `1.37s`, `combined_swapped >= 4.15GB` free |
| **Integ** | `_stage03_remediation/scripts/test_cross_stage_integration.py` & `cross_stage_integration.json` | `13/13` cross-stage identity, memory, crash, RAM & zero-spend tests |
