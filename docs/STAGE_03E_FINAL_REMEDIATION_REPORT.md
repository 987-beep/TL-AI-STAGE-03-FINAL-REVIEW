# STAGE 03E — FINAL REMEDIATION REPORT (VOICE, VAD, STT & TTS)

**Status:** PASS WITH EXPLICIT EXCEPTIONS  
**Fresh Execution Evidence:** `remediation/scripts/run_voice_remediation_v2.py` -> `remediation/results/stage03e_remediation_v2.json`  
**Historical Baseline Evidence:** `stage03e/benchmarks/stage03e_results.json`

## 1. Silero VAD v5 Critical Defect Fix (`stage03e_remediation_v2.json`)
- **Prior Contradiction:** Previous `remediate_voice.py` passed 512-sample chunks without the required 64-sample context prefix, yielding `max_prob=0.0291` and `0` speech chunks.
- **Schema Inspected:** `silero_vad.onnx` expects `input: [batch, seq]` (`[1, 576]` = 64-sample context + 512-sample 16 kHz chunk), `state: [2, batch, 128]`, `sr: [] int64 = 16000`.
- **Fixed Results (with partial-chunk zero-padding & context carry-over):**
  - `silence_1s` (32 chunks): `max_prob=0.03904`, `0` chunks `>= 0.35`, `0` chunks `>= 0.50` (`0.384 ms/chunk`).
  - `speech_en_raw` (74 chunks): `max_prob=0.99999`, `67` chunks `>= 0.35`, `66` chunks `>= 0.50`.
  - `mixed_silence_speech_silence` (105 chunks): `max_prob=0.99999`, `67` chunks `>= 0.35`, `67` chunks `>= 0.50`.
  - `low_amp_0_03_unnormalized` (74 chunks): `max_prob=0.99994`, `65` chunks `>= 0.35`, `64` chunks `>= 0.50`.
  - `low_amp_0_03_normalized` (74 chunks): `max_prob=1.0`, `67` chunks `>= 0.35`, `66` chunks `>= 0.50`.

## 2. Multilingual STT Comparison (`stage03e_remediation_v2.json`)
| Engine | Lang | Fixture | Latency (s) | Transcript / Quality |
|---|---|---|---:|---|
| `faster_whisper_tiny_int8` (numpy input) | `en` | `en_cmd_heart_16k.wav` | 0.845 | `"Open the browser and check today's weather."` (Accurate) |
| `whisper_cpp_tiny` | `en` | `en_cmd_heart_16k.wav` | 2.072 | `"Open the browser and check today's weather."` (Accurate) |
| `vosk_small_hi_0.22` | `hi` | `hi_alpha_16k.wav` | 1.551 | `"नमस्ते भाई आज का मौसम कैसा है और मेरा कैलेंडर खोलो"` (Accurate Devanagari) |
| `whisper_cpp_tiny` | `hi` | `hi_alpha_16k.wav` | 3.049 | Romanized imperfect (`"Namaste Bhai, Aajka Mosin..."`) |
| `whisper_cpp_base` | `hi` | `hi_alpha_16k.wav` | 4.940 | Wrong script (Urdu/Nastaliq output) |
| `whisper_cpp_base` | `hi` | `hinglish_raw_16k.wav` | 4.525 | Degraded (`"By Ajka with a Check Carro or Chrome Open Card Do."`) |
| `vosk_small_hi_0.22` | `hi` | `hinglish_raw_16k.wav` | 3.424 | Degraded (`"वहीं आज था परीक्षा फॉर्म ओपन था"`) |
| `faster_whisper_tiny_int8` | `hi` | `hinglish_raw_16k.wav` | 14.505 | Hallucinated Hindi text |

**Conclusion:** English (`faster-whisper tiny int8` / `whisper.cpp tiny`) and pure Hindi (`vosk-model-small-hi-0.22`) are **VERIFIED**. Local **Hinglish code-switching STT is DEGRADED/UNSUITABLE** and requires Free Online AI fallback (e.g., Groq Whisper large-v3-turbo / Gemini).

## 3. TTS, Error Recovery & Combined Pipeline
- **Piper EN (`en_US-lessac-medium.onnx`):** **VERIFIED** (`gen_s=2.048s`, `audio_s=3.346s`, `RTF=0.612`).
- **Windows SAPI5 EN:** **VERIFIED** (`gen_s=0.954s`, `163,172 bytes`).
- **Sherpa-ONNX Hindi (`vits-piper-hi_IN-pratham-medium-int8`):** **BLOCKED (`FAILED_NO_FRONTEND`)** — `sherpa-onnx 2.0.4` PyPI wheel lacks `espeak-ng` Devanagari frontend (`phoneme_codepoints is empty`).
- **Piper Hindi (`hi_IN-rohan-medium.onnx`):** **BLOCKED** (Stage 03B binary crashed `0xC0000409`).
- **Kokoro 82M int8:** Impractical for real-time CPU (`RTF ~13–14.7x` in historical `stage03e_results.json`; `kokoro_onnx 0.4.7` also had `speed` `int32` vs `float32` bug).
- **Audio Error Recovery:** Missing WAV raises `LibsndfileError` cleanly; 0-sample VAD returns `0` chunks cleanly.
- **Combined E2E (`VAD -> STT -> LLM -> TTS` in `run_voice_remediation_v2.py`):** Verified `67` VAD chunks -> `whisper.cpp` `"Open the browser and check today's weather."` -> `Piper` TTS (`36,512 bytes`, `11.556s` E2E). Note: in that run `--reasoning-budget 0` was omitted from `llama-server`, yielding empty `llm_reply` and `2.99 GB` post-LLM free RAM (`stayed_above_3gb: false`); both were fixed and re-verified in `run_live_integration_v2.py` (`avail_during_llm_gb: 3.06 GB`, `llm_schema_json_ok: true`).
