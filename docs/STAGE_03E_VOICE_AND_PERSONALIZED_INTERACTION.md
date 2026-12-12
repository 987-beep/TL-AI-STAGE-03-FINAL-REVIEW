# STAGE 03E — NATURAL VOICE & PERSONALIZED INTERACTION REPORT

**Project:** KAATYA TL BROS | **Software:** TL AI SYSTEM | **Application:** TL AI  
**Target Baseline:** Windows 10 Home 22H2 (Build 19045.7548), Intel Core i3-6100T (2C/4T, 3.20 GHz), 15.88 GB RAM, Intel HD Graphics 530 (no dGPU), Python 3.14.7.  
**Workspace:** `A:\KAATYA TL BROS\TL AI SYSTEM\_stage03e\` | **Benchmark Date:** `2026-12-12`.

---

## 1. Executive Summary

- **Verdict:** **PASS WITH LIMITATIONS** — Core local VAD (`Silero VAD`, `0.199 ms/chunk`), speaker recognition (`WeSpeaker ResNet34-LM ONNX`, `114–281 ms`, strong speaker separation `0.63–0.86` same vs. `0.00–0.20` different), English STT (`whisper.cpp`, `2.5–9.5 s`), and English TTS (`Piper EN`, `RTF 0.28–0.30`) are verified and practical on this `i3-6100T` CPU.
- **Critical Empirical Finding (Kokoro 82M ONNX):** Although `kokoro-v1.0.int8.onnx` (`Apache 2.0`) successfully synthesized both English and Hindi (`hf_alpha`), on this 2C/4T CPU it ran at **`RTF 12.91–14.73`** (**`33.7–96.1 seconds`** per sentence!), making it **unusable for real-time interactive conversation** on current hardware.
- **Hindi & Hinglish Gap:** `piper.exe` (`2023.11.14-2`) Hindi crashed (`0xC0000409`), Kokoro Hindi takes `68.07 s` (`RTF 14.57`), and `whisper.cpp` (`tiny`/`base`) garbled Romanized Hinglish and confused auto-detected Hindi with Urdu script (`base`). Real-time Hindi/Hinglish voice on this PC therefore requires **Free Online Offload** (`Groq whisper-large-v3` STT + free cloud TTS when online) or sentence-cached local clips, alongside `whisper.cpp` (`-l hi`/`en`) + `Piper EN` locally.

---

## 2. Research Methodology

All tests ran in isolated `_stage03e\python_env\` (`Python 3.14.7`, `--only-binary :all:`). Zero user microphone recordings were made; reproducible 16 kHz / 24 kHz WAV fixtures were synthesized via `Kokoro ONNX` across 3 distinct speaker voices (`af_heart`, `am_michael`, `bm_daniel`) and Hindi (`hf_alpha`). Raw results are stored in `_stage03e\benchmarks\stage03e_results.json`.

---

## 3. Technologies Investigated

- **STT:** `whisper.cpp` `b5907` (`ggml-tiny.bin`, `ggml-base.bin`). *(Stage 03B already excluded `Qwen3-ASR-0.6B` at `7.3–7.8 GB` RSS and `27–47 s` latency).*
- **TTS:** `kokoro-onnx 0.4.7` (`kokoro-v1.0.int8.onnx`, `voices-v1.0.bin`), `Piper` (`2023.11.14-2`, `en_US-lessac-medium.onnx` & `hi_IN-rohan-medium.onnx`). *(Evaluated & rejected: `piper1-gpl` due to GPLv3 copyleft; `edge-tts` due to Microsoft consumer ToS / non-commercial restriction).*
- **VAD:** `Silero VAD` (`silero_vad.onnx` via `onnxruntime 1.32.0`).
- **Speaker Recognition:** `WeSpeaker` (`voxceleb_resnet34_LM.onnx` via `onnxruntime 1.32.0`, 80-bin log-Mel fbank + CMN in `numpy`). *(Avoided `Resemblyzer` as unmaintained and `SpeechBrain` due to heavy PyTorch runtime).*

---

## 4. Version and License Audit

| Component | Version | Software License | Model-Weight License | Commercial Use |
|---|---|---|---|---|
| `whisper.cpp` | `b5907` | MIT | MIT (OpenAI Whisper weights) | Permitted |
| `Piper` (`rhasspy/piper`) | `2023.11.14-2` | MIT | Per-voice (`en_US-lessac`: MIT/CC0; check each `.onnx.json`) | Permitted (EN) |
| `kokoro-onnx` + `v1.0.int8` | `0.4.7` / `v1.1` | MIT (`kokoro-onnx`) | **Apache 2.0** | Permitted |
| `Silero VAD` | `silero_vad.onnx` | **MIT** | **MIT** | Permitted |
| `WeSpeaker` (`resnet34_LM`) | `voxceleb_resnet34_LM` | **Apache 2.0** | **CC-BY-4.0** (VoxCeleb dataset-derived) | Permitted w/ attribution |
| `onnxruntime` | `1.32.0` | **MIT** | N/A | Permitted |

---

## 5. Model Provenance and SHA-256 Records

| File | Source URL | Bytes | SHA-256 |
|---|---|---:|---|
| `kokoro-v1.0.int8.onnx` | `github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.int8.onnx` | 114,119,327 | `ae315a79b623f244700e4afb9246c46a26066782e049ba174bf3ba433970ee9c` *(Match=True)* |
| `voices-v1.0.bin` | `github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin` | 28,214,398 | `bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d` *(Match=True)* |
| `silero_vad.onnx` | `github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx` | 2,204,103 | `f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31` |
| `voxceleb_resnet34_LM.onnx` | `huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM/resolve/main/voxceleb_resnet34_LM.onnx` | 26,530,309 | `7bb2f06e9df17cdf1ef14ee8a15ab08ed28e8d0ef5054ee135741560df2ec068` |
| `ggml-base.bin` | `huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin` | 147,951,465 | `60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe` |

---

## 6. Installation and Compatibility Results

Python `3.14.7` (`--only-binary :all:`): **6/6 PASS** — `numpy 2.5.5`, `onnxruntime 1.32.0`, `soundfile 0.14.0`, `psutil 7.2.2`, `kokoro-onnx 0.4.7`, `sounddevice 0.5.6`.

---

## 7. STT Benchmark Tables (`whisper.cpp`)

| Model | Sample | Latency (s) | Transcript | Notes |
|---|---|---:|---|---|
| `ggml-tiny.bin` | `en_cmd_heart` | 9.540 | `Open the browser and check today's weather.` | Exact English |
| `ggml-tiny.bin` | `hi_alpha` | 9.215 | `Namaste Bhai, Aajka Mosin kaisahe, or Mira Kelinder Kholo.` | Romanized phonetic Hindi |
| `ggml-tiny.bin` | `hinglish_raw` | 6.959 | `Buy Odd's Call with a check caro or chrome open car do.` | Garbled Hinglish |
| `ggml-base.bin` | `en_cmd_heart` | 7.709 | `Open the browser and check today's weather.` | Exact English |
| `ggml-base.bin` | `hi_alpha` | 8.560 | `نمسطی بھائی, آج کا موسم کے سا ہے اور میرا کیلینڈر کھولو` | Misidentified Hindi as **Urdu** (`-l auto`) |
| `ggml-base.bin` | `hinglish_raw` | 21.870 | `by Ajka with a check caro or chrome open car do.` | Slow & garbled Hinglish |

---

## 8. TTS Benchmark Tables (`Kokoro 82M int8` vs `Piper EN`)

| Engine & Voice | Sample | Gen (s) | Audio (s) | RTF | Process RSS (MB) | Verdict |
|---|---|---:|---:|---:|---:|---|
| `Kokoro int8` (`af_heart`, EN) | `en_cmd_heart` | 33.656 | 2.347 | **14.342** | 301.2 | **Too slow** for live chat |
| `Kokoro int8` (`am_michael`, EN) | `en_long_michael` | 96.134 | 7.445 | **12.912** | 423.2 | **Too slow** for live chat |
| `Kokoro int8` (`bm_daniel`, EN-GB) | `en_spk3_daniel` | 62.864 | 4.267 | **14.734** | 428.8 | **Too slow** for live chat |
| `Kokoro int8` (`hf_alpha`, HI) | `hi_alpha` | 68.073 | 4.672 | **14.571** | 431.7 | Works, but **too slow** live |
| `Kokoro int8` (`af_heart`, Hinglish) | `hinglish_raw` / `norm` | 45.7 / 51.5 | 3.41 / 3.82 | 13.40 / 13.49 | 435.8 / 440.1 | **Too slow** live |
| `Piper` (`en_US-lessac`, Stage 03B) | `en_long` | **1.401** | 4.716 | **0.297** | **163.0** | **Practical** for live EN |
| `Piper` (`hi_IN-rohan`, Stage 03B) | `hi_cmd` | — | 0.0 | — | 11.7 | **Crashed (`0xC0000409`)** |

---

## 9. Speaker Recognition & VAD Benchmark Tables

- **Silero VAD (`silero_vad.onnx`):** `263` chunks (8.4s audio) in **`52.31 ms`** (**`0.199 ms` per 32ms chunk**), `+3.3 MB` RSS → **Real-time barge-in capable**.
- **WeSpeaker (`voxceleb_resnet34_LM.onnx`, 256-dim):**
  - Extraction latency: **`114.36–281.23 ms`** per utterance; `+63.2 MB` RSS.
  - **Same speaker (`af_heart`, different text):** cosine = **`0.6327`**; **Short 1.2s clip:** cosine = **`0.8574`**.
  - **Different speakers:** `af_heart` vs `am_michael` = **`0.1294`**; `af_heart` vs `bm_daniel` = **`0.0011`**; `am_michael` vs `bm_daniel` = **`0.2030`**.

---

## 10. Real-Time Conversation Architecture

- **Loop:** `sounddevice` (16 kHz mono) → **Silero VAD** (`0.2 ms/chunk`, triggers **barge-in** to cancel active TTS playback immediately) → **AEC / Self-Speech Gate** (mute/duck mic or software echo-cancel while TTS plays) → **`whisper.cpp` (`tiny`)** (or `Groq whisper-large-v3` free tier for Hinglish) + **WeSpeaker ONNX** (on ≥1.2s speech segments) → **Central Main AI Brain** → **Piper EN** (local live EN) / **Pre-cached Kokoro or Free Cloud TTS** (Hindi/Hinglish).

---

## 11. Combined Vision + Voice + LLM + Tauri Results

- Combined run (`Tauri probe` + `Qwen3-0.6B-tools` `-t 2` + `Silero VAD` + `WeSpeaker` + `whisper-cli tiny` + `Piper EN`):
  - `stt_s = 3.026 s`, `llm_s = 1.790 s`, `piper_tts_s = 6.319 s` (cold CLI), `total_e2e_s = 11.138 s`.
  - **Available RAM dropped from `3.24 GB` to `2.22 GB`** (`44.2%` CPU) — breaching the `3.0 GB` safety floor when all subsystems are loaded simultaneously alongside IDE/OS background processes.

---

## 12. RAM and CPU Measurements

- `Silero VAD`: `~3 MB` incremental RSS, `<1%` CPU.
- `WeSpeaker ONNX`: `~63 MB` incremental RSS, `114–281 ms` burst.
- `Kokoro 82M int8`: `230–440 MB` RSS, `100%` CPU bursts for `33–96 s`.
- `whisper.cpp tiny`: `~187 MB` RSS, `2.5–9.5 s`.

---

## 13. Failures and Troubleshooting

1. **`kokoro-onnx 0.4.7` `InvalidArgument` (`int32` vs `float`):** `kokoro_onnx/__init__.py:107` passes `speed` as `np.int32` while `kokoro-v1.0.int8.onnx` expects `tensor(float)`. Resolved via runtime wrapper casting `speed` to `np.float32`.
2. **`Silero VAD` `speech_chunks_detected: 0` on normalized float:** `silero_vad.onnx` expects specific amplitude/state framing; calibrate threshold (`0.35–0.50`) and RMS gain on real mic PCM in Stage 04.
3. **Combined RAM breach (`2.22 GB` free):** Confirms `llama-server` + `Tauri` + `Vision` + `Voice` must use **worker queuing and ≥3.0 GB RAM gating** rather than keeping all heavy models resident.

---

## 14. Privacy and Security Review

- Raw audio stays in volatile memory (never persisted by default); **WeSpeaker** `256`-D voiceprints stored AES-256-GCM encrypted in `biometric_vault.sqlite`; **never** send raw voiceprints or private audio to free online AI providers; visible Mic LED + instant hardware/software Mic Kill Switch required.

---

## 15. Recommended Technology Stack

- **VAD:** `Silero VAD` (`MIT`)
- **Speaker ID:** `WeSpeaker ResNet34-LM ONNX` (`Apache 2.0` / `CC-BY-4.0`)
- **Local STT:** `whisper.cpp` (`ggml-tiny.bin` for EN; pass `-l hi` for Hindi) + **Free Online Offload (`Groq whisper-large-v3`)** for Hinglish
- **Local TTS:** `Piper EN` (`en_US-lessac-medium.onnx`, `RTF 0.297`) for live English; **Free Online TTS** or pre-cached `Kokoro` clips for Hindi/Hinglish until a fast CPU Hindi TTS or GPU upgrade is available.

---

## 16. Rejected Technologies and Reasons

- **`Qwen3-ASR-0.6B`:** `7.3–7.8 GB` RSS, `27–47 s` latency.
- **`Piper` (`2023.11.14-2`) Hindi:** Crashed (`0xC0000409`).
- **`Kokoro 82M int8` for real-time live TTS on `i3-6100T`:** `RTF 12.9–14.7` (`33–96 s`/sentence).
- **`piper1-gpl` / `edge-tts`:** GPLv3 copyleft / Microsoft consumer ToS restrictions.

---

## 17. Known Limitations & Remaining Uncertainties (Sections 17–18)

1. All Stage 03E tests used **synthesized speech** (not consented human Indian-accented / noisy room speech).
2. Real-time **Hindi/Hinglish TTS** on CPU-only `i3-6100T` without online APIs remains **unsolved at low latency** (`Piper HI` crashed; `Kokoro` `RTF ~14`).
3. Acoustic Echo Cancellation (AEC) with live speakers/microphone was not tested without mic recording.

---

## 19. Evidence & Reproducible Commands

- Harness: [run_voice_bench_03e.py](file:///A:/KAATYA%20TL%20BROS/TL%20AI%20SYSTEM/_stage03e/benchmarks/run_voice_bench_03e.py)
- Raw JSON: [stage03e_results.json](file:///A:/KAATYA%20TL%20BROS/TL%20AI%20SYSTEM/_stage03e/benchmarks/stage03e_results.json)

---

## 20. Recommendations for Stage 03F & Devil's Advocate Audit

- **Devil's Advocate Summary:**
  - *Does Kokoro work live on this CPU?* **No** (`RTF 13–15`). Use `Piper EN` locally + free cloud TTS for Hindi/Hinglish.
  - *Is Hinglish STT solved locally?* **No** (`whisper tiny/base` garbled Hinglish). Route Hinglish STT to `Groq whisper-large-v3` free tier when online.
  - *Can Voice + Vision + LLM + Tauri all stay resident?* **No** (`2.22 GB` free RAM). Enforce `≥ 3.0 GB` RAM gate and worker lifecycle swapping.
- **Stage 03F Next Step:** Design & validate the **Unified Multi-User Identity, Confidence-Gated Fusion (`YuNet/SFace` + `WeSpeaker`), and Memory Separation (`tl_ai_memory.sqlite` + `biometric_vault.sqlite`)** layer.
