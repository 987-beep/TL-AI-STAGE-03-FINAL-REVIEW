# STAGE 03 — FINAL DEVIL'S ADVOCATE AUDIT

1. **Local Hindi TTS Still Unsolved at Low CPU RTF:** `piper.exe` Hindi crashed (`0xC0000409`), `sherpa-onnx 2.0.4` wheel lacked Devanagari phoneme frontend, and `Kokoro int8` ran at `RTF 14.57` (`68 s`). *Mitigation:* Explicitly marked **BLOCKED** locally; use **Free Online TTS** (`Gemini Flash TTS`) when online and `Piper EN` / `Windows SAPI5` / pre-cached clips locally.
2. **Real-Photo `SFace` Low-Light Sensitivity:** On `320×320` resized/low-light (`45%`) faces, `SFace` cosine dropped to `0.3435` vs `0.3205`. *Mitigation:* Enforce well-lit frontal enrollment crops + CLAHE normalization + `>= 0.45` high threshold; uncertain matches never unlock private memory.
3. **2D Webcam Anti-Spoofing Impossible on `Lenovo EasyCamera`:** Marked **BLOCKED**; face ID is convenience-only, never high-security auth.
4. **Python 3.14 `PyAV` Breakage in `faster-whisper 1.2.1`:** `decode_audio` raises `TypeError: metadata_errors`. *Mitigation:* Verified workaround passing pre-decoded `numpy` float32 arrays directly.
5. **Combined RAM Exhaustion (`2.22 GB`):** *Mitigation:* Verified sequential worker swapping (`combined_swapped` maintained **`4.15–5.01 GB` free RAM**).
6. **Hinglish & Indian-Accented Live Mic Speech:** Only synthetic/TTS speech was tested (privacy rule); real human Hinglish & live-mic AEC remain Stage 04 user-consented calibration items.
