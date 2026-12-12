# STAGE 03C — FINAL REMEDIATION REPORT (ARCHITECTURE & PRD RECONCILIATION)

**Status:** PASS  
**Reference Documents:** `docs/STAGE_03C_ARCHITECTURE_AND_PRD.md`, `docs/STAGE_03E_VOICE_AND_PERSONALIZED_INTERACTION.md`

## 1. Reconciled Architecture Decisions (Driven by Stage 03B/03D/03E Evidence)
1. **Zero-Spend Free-Online-First + Local Fallback Router:**
   - Modes: `Free Online Only`, `Local Models Only`, `Free Online + Local` (default), `Paid AI Disabled` (default, explicit opt-in + spend cap required).
   - Hard RAM Gate (`>= 3.0 GB` available RAM): Blocks loading heavy local LLMs (`1.5B+`/`3B`) when free RAM is constrained; swaps workers sequentially (`STT -> Unload -> LLM -> Unload -> TTS`).
2. **Process-Isolated Worker Architecture (Tauri v2 + Python Sidecars):**
   - Separate isolated Python virtual environments/workers for Vision (`_stage03d`: OpenCV 5.1, MediaPipe 1.4.0) and Voice/Memory (`_stage03_remediation`: ONNXRuntime 1.32, faster-whisper 1.2.1, Vosk 0.3.41, sqlite-vec 0.1.9) to prevent dependency conflicts and isolate crashes from the Tauri UI.
3. **Vision Pipeline Reconciliation:**
   - **YuNet + SFace** for multi-person detection & identity; **YuNet-crop + upscale (`>= 256x256`) -> MediaPipe FaceLandmarker** for 478 landmarks + 52 blendshapes (replaces naive full-frame MediaPipe which missed small/downscaled faces).
   - Adaptive FPS: 1–2 FPS idle, up to 5 FPS active interaction.
4. **Voice Pipeline Reconciliation:**
   - **Silero VAD v5** (`[1, 576]` input = 64-sample context + 512-sample chunk) gates speech before STT.
   - **English STT:** `faster-whisper tiny int8` (`0.845s`) or `whisper.cpp tiny` (`2.072s`).
   - **Hindi STT:** `vosk-model-small-hi-0.22` (`1.551s`, accurate Devanagari) replaces Whisper tiny/base for pure Hindi.
   - **Hinglish STT:** Degraded locally across all tiny/small models; routed to Free Online AI when available.
   - **TTS:** `Piper EN` (`0.612 RTF`) + `Windows SAPI5` (`0.954s`) locally; local Hindi neural TTS (`Piper HI` crash `0xC0000409`, `Sherpa-ONNX 2.0.4` missing Devanagari frontend, `Kokoro int8` `~13-14x RTF`) deferred to Free Online TTS or Windows SAPI5/future espeak-ng build.
5. **Security & Identity Isolation:**
   - Biometric templates stored in `biometric_vault.sqlite` encrypted with **AES-256-GCM** using **Windows DPAPI** (`CryptProtectData`/`CryptUnprotectData`) protected DEKs, key rotation, `PRAGMA secure_delete = ON`, and `wal_checkpoint(TRUNCATE)`.
   - Per-user `sqlite-vec` memory filtering (`WHERE user_id = ?`) prevents cross-user data leakage.
