# STAGE 03 — FINAL DEVIL'S ADVOCATE AUDIT

**Auditor Posture:** Adversarial technical review of all Stage 03A–03E remediation claims, scripts, and raw JSON outputs.

## 1. Critical Defects Caught & Fixed in This Remediation Pass
1. **Silero VAD v5 Mismatch (RESOLVED):** Prior `remediate_voice.py` passed 512-sample chunks without the 64-sample context prefix, producing `max_prob=0.0291` (`0` speech chunks) despite the report claiming `67/104` and `max_prob=1.0`. Fixed in `run_voice_remediation_v2.py` (`[1, 576]` input, partial-chunk padding, state carry-over); verified `0/32` on silence (`0.03904`) and `67/105` on mixed speech (`0.99999`).
2. **MediaPipe Multi-Person Failure on `comp_2` (RESOLVED):** Prior `remediate_vision.py` returned `0` faces from MediaPipe on `640x320` `comp_2`. Diagnosed as BlazeFace short-range failure on small/downscaled faces; fixed via **YuNet-crop + upscale (`>= 256px`) -> MediaPipe**, yielding `2/2` faces (`478` landmarks, `52` blendshapes each).
3. **Qwen3 Reasoning Budget Omission (RESOLVED):** `run_voice_remediation_v2.py` omitted `--reasoning-budget 0`, causing `Qwen3-0.6B-tools` to emit empty `content` at `max_tokens=24`. Confirmed in `run_model_remediation_v2.py` and `run_live_integration_v2.py` that `--reasoning-budget 0` restores non-empty JSON/text output.
4. **Simulated vs Live Cross-Stage Tests (RESOLVED):** Prior `test_cross_stage_integration.py` simulated `resolve_identity` and `route_model`. Replaced with live service-level execution in `run_live_integration_v2.py`.

## 2. Unresolved Real-World Risks & Honest Limitations (Do Not Overclaim)
1. **Small-Model Reasoning Ceiling:** `Qwen3-0.6B-tools` failed `schema_constrained_json` arithmetic (`17` instead of `42`) and `instruction_following` word-count rules. It is suitable for routing/tool-dispatch, NOT reliable arithmetic or strict instruction adherence.
2. **Tight Host RAM Headroom (`15.88 GB` total):** Under real Windows background load (~3.8–4.1 GB free), `qwen2.5-1.5b-instruct` dropped free RAM to `2.38 GB` (< `3.0 GB` gate) and `Qwen3-1.7B` timed out loading (`46.028s`). Only `Qwen3-0.6B-tools` (`~934 MB` RSS) consistently stays near/above `3.0 GB` free (`3.06–3.45 GB` measured).
3. **SFace Low-Light Degradation on Small Faces:** On `640x320` `0.45x` darkened composite, `same_p1` cosine dropped to `0.3435` and `same_p2` to `0.175` (vs `diff` `0.3205`), whereas single `320x320` aligned face scored `0.9263` vs `0.3209`. Real-world multi-user thresholds remain **BLOCKED / UNVALIDATED** without consented target-webcam data.
4. **Hinglish STT & Hindi Local Neural TTS:** All local tiny/small STT models failed Hinglish code-switching (`hinglish_raw_16k.wav`), and local Hindi neural TTS (`Piper HI` crash, `Sherpa-ONNX` missing Devanagari frontend, `Kokoro` `13–14x` RTF) is **BLOCKED** locally; Free Online AI fallback is mandatory for Hindi/Hinglish voice quality.
5. **No 2D Anti-Spoofing:** `YuNet/SFace` cannot block printed photos or phone screens.
