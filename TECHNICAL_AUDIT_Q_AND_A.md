# Stage 03 Technical Audit Questions & Reconciliations

1. **Why does `Qwen3-0.6B-tools` remain in the final stack when its JSON validation failed?**
   - In `stage03b/benchmarks/llm_results.json`, `Qwen3-0.6B-tools-Q4_K_M.gguf` passed **OpenAI `tool_calls` (`calc_sum`, `{"a": 19, "b": 23}`)**, `no_tool_resist_ok`, and coherence at **`44.16 tok/s`** (`924.4 MB` RSS). It failed raw `json_ok` (`json_raw=""`), so it is strictly designated a **fast tool-routing specialist**, NOT a standalone raw-JSON generator.
2. **What is the final recommended local general/tool model after the `Qwen3-1.7B` test?**
   - **`qwen2.5-1.5b-instruct-q4_k_m.gguf`** (`19.37 tok/s`, `1,709.2 MB` RSS) passed coherence, JSON, AND tool-calling out of the box without extra flags. **`Qwen3-1.7B-Q4_K_M.gguf`** is a secondary candidate requiring `--reasoning-budget 0`.
3. **What are the actual memory and performance costs of using `Qwen3-1.7B`?**
   - `15.19 tok/s` generation, `48.67 tok/s` prompt processing, `0.60 s` TTFT, `2,054.7 MB` peak RSS (`2,009.9 MB` RSS and `10.043 s` JSON response with `--reasoning-budget 0` in `remediation/results/qwen3_nonthinking.json`).
4. **Is local Hindi neural TTS actually available at conversational speed?**
   - **NO.** Explicitly **BLOCKED** on `i3-6100T`: `piper.exe` Hindi crashed (`0xC0000409`), `sherpa-onnx 2.0.4` wheel lacked a Devanagari frontend, and `Kokoro 82M int8` ran at **`RTF 14.57`** (`68.07 s` for `4.67 s` audio).
5. **Is Gemini Flash TTS genuinely free and available for the intended usage?**
   - Per official Google documentation (`ai.google.dev/gemini-api/docs/pricing`, accessed `2026-12-12`), select Gemini Flash/Live preview audio outputs have an **experimentation Free Tier** in Google AI Studio within RPM/RPD limits (where prompts/audio may be used by Google for training), while dedicated Google Cloud TTS typically requires billing (paid Gemini 3.8 Flash TTS is `$9/MTok` audio output through Dec 31, 2026, increasing to `$18/MTok` on Jan 1, 2027). **No live Gemini TTS API call was executed** in Stage 03B–03E due to the zero-credential rule.
6. **Are real-photo vision tests sufficient to justify the proposed recognition thresholds?**
   - **NO.** Only 2 public OpenCV sample photos (`lena.jpg`, `messi5.jpg`) were tested (`remediation/results/stage03d_remediation.json`), and `SFace` cosine dropped to `0.3435` vs `0.3205` on resized/low-light faces. Real enrolled user calibration in Stage 04 is required before locking production thresholds.
7. **Does the biometric vault correctly handle key protection, rotation, deletion and recovery?**
   - Verified in `remediation/results/stage03d_remediation.json`: Windows DPAPI (`CryptProtectData`/`CryptUnprotectData`), `AES-256-GCM`, `v1 -> v2` key rotation, `PRAGMA secure_delete = ON`, and `PRAGMA wal_checkpoint(TRUNCATE)` (`0` rows remaining). DPAPI does not protect against same-user malware.
8. **Do identity tests prevent cross-user memory and task attribution?**
   - Yes, verified in `remediation/results/cross_stage_integration.json` (Cases 01–07): `UNCERTAIN`, `UNKNOWN`, and `CONFLICT` return `active_user = null` and empty memory lists.
9. **Do the 13 integration tests exercise real components or only mocked contracts?**
   - **Partially real, partially simulated:** `test_cross_stage_integration.py` executed **real SQLite + `sqlite-vec` + `AES-256-GCM`**, while `resolve_identity`, `route_model`, and worker crash/low-RAM states were **contract-simulated Python functions**, not live `llama-server`/`YuNet`/`WeSpeaker` IPC calls.
10. **Does the final architecture accurately reflect every hardware limitation?**
    - Yes: `i3-6100T` (2C/4T), `15.88 GB` RAM, `5.11 FPS` webcam, `>= 3.0 GB` free RAM gate, sequential worker swapping (`4.15–5.01 GB` free in `combined_swapped`), and explicit **BLOCKED** status for 2D anti-spoofing and local Hindi neural TTS.
