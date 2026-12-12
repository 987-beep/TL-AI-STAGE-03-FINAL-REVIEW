# TL AI SYSTEM — STAGE 03 TECHNICAL AUDIT Q&A

1. **Was Silero VAD v5 actually fixed and verified?**  
   **Yes.** `remediation/scripts/run_voice_remediation_v2.py` inspects `silero_vad.onnx` (`input: [batch, seq]`, `state: [2, batch, 128]`, `sr: [] int64`), prepends the 64-sample context prefix (`[1, 576]`), zero-pads final partial chunks, and carries `state`. Fresh `stage03e_remediation_v2.json` proves `0/32` speech chunks on 1s silence (`max_prob=0.03904`) and `67/105` on mixed speech/silence (`max_prob=0.99999`).

2. **Why did MediaPipe return 0 faces on `comp_2` earlier, and is it fixed?**  
   MediaPipe BlazeFace short-range missed small/downscaled faces in `640x320` `comp_2` (`0` at `conf=0.5`, `1` at `conf=0.25`). In `run_vision_remediation_v2.py`, cropping each YuNet bounding box with `45%` margin and upscaling to `>= 256x256` RGB yields `2/2` faces with `478` landmarks and `52` blendshapes (`23.29 ms` and `26.66 ms`).

3. **Are real-world multi-user SFace thresholds and 2D anti-spoofing validated?**  
   **No — explicitly marked `BLOCKED_UNVALIDATED`.** On `640x320` `0.45x` darkened composite, SFace cosine dropped to `0.3435`/`0.175` vs `0.3205` diff, whereas single `320x320` aligned face scored `0.9263` vs `0.3209`. Consented webcam calibration is deferred, and 2D YuNet/SFace has no anti-spoofing.

4. **How do local LLM candidates perform with `--reasoning-budget 0` and `json_schema`?**  
   In `stage03b_model_remediation_v2.json`: `Qwen3-0.6B-tools` (`933.7 MB` RSS, `3.45 GB` free RAM) passed unconstrained JSON (`32.51 tok/s`) and tool-calling, but failed `json_schema` arithmetic (`17` vs `42`) and instruction word-count. `qwen2.5-1.5b-instruct` (`1704.5 MB` RSS, `2.38 GB` free RAM) passed all 4 tests. `Qwen3-1.7B` timed out loading (`46.028s`) under ~3.8 GB host free RAM.

5. **What works for local Hindi/Hinglish voice vs what requires Free Online AI?**  
   English (`faster-whisper tiny int8` `0.845s`, `Piper EN` `0.612 RTF`, `SAPI5` `0.954s`) and pure Hindi STT (`vosk-small-hi-0.22` `1.551s`) are verified. Hinglish STT degraded across all local models, and local Hindi neural TTS is **BLOCKED** (`Piper HI` crashed, `Sherpa-ONNX 2.0.4` lacks Devanagari frontend, `Kokoro` `13–14x` RTF), requiring Free Online AI fallback.

6. **Are cross-stage integration tests real or simulated?**  
   `remediation/scripts/run_live_integration_v2.py` (`live_integration_v2.json`) runs **live service-level tests** across real `YuNet/SFace` + AES-256-GCM vault (`0.9263` vs `0.3209`), real `sqlite-vec` per-user isolation (`leaked_user_02: false`), real `Silero VAD -> whisper.cpp -> llama-server -> Piper EN` (`3.06 GB` free RAM), and real missing-model/malformed-JSON recovery.
