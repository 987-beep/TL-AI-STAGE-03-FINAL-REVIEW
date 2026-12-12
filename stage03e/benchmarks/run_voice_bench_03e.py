import json, os, re, subprocess, time, urllib.request
import numpy as np
import onnxruntime as ort
import psutil
import soundfile as sf
from kokoro_onnx import Kokoro

BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03e"
MODELS = os.path.join(BASE, "models")
AUDIO_DIR = os.path.join(BASE, "audio")
OUT_JSON = os.path.join(BASE, "benchmarks", "stage03e_results.json")

KOKORO_ONNX = os.path.join(MODELS, "kokoro-v1.0.int8.onnx")
KOKORO_VOICES = os.path.join(MODELS, "voices-v1.0.bin")
SILERO_ONNX = os.path.join(MODELS, "silero_vad.onnx")
WESPEAKER_ONNX = os.path.join(MODELS, "voxceleb_resnet34_LM.onnx")
WHISPER_CLI = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b\bin\whisper_cpp\Release\whisper-cli.exe"
WHISPER_TINY = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b\models\ggml-tiny.bin"
WHISPER_BASE = os.path.join(MODELS, "ggml-base.bin")
LLAMA_SERVER = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b\bin\llama_cpp\llama-server.exe"
LLM_MODEL = r"A:\KAATYA TL BROS\Models\Qwen3-0.6B-tools-Q4_K_M.gguf"
TAURI_EXE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b\tauri_probe\target\release\tl_tauri_probe.exe"
YUNET_ONNX = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03d\models\face_detection_yunet_2023mar.onnx"


def resample_linear(x, sr_in, sr_out=16000):
    if sr_in == sr_out:
        return x.astype(np.float32)
    n_out = int(len(x) * sr_out / sr_in)
    idx = np.linspace(0, len(x) - 1, n_out)
    return np.interp(idx, np.arange(len(x)), x).astype(np.float32)


def compute_fbank_80(wav_16k, sr=16000):
    # Pure-numpy 80-bin log-Mel filterbank (25ms win, 10ms hop) + CMN for WeSpeaker
    win_len = int(0.025 * sr)
    hop_len = int(0.010 * sr)
    n_fft = 512
    pre = np.append(wav_16k[0], wav_16k[1:] - 0.97 * wav_16k[:-1])
    n_frames = max(1, 1 + (len(pre) - win_len) // hop_len)
    frames = np.stack([pre[i * hop_len:i * hop_len + win_len] for i in range(n_frames)])
    frames *= np.hamming(win_len)
    mag = np.abs(np.fft.rfft(frames, n=n_fft)) ** 2
    # Mel filterbank 80 bins (20..7600 Hz)
    def hz2mel(f): return 2595.0 * np.log10(1.0 + f / 700.0)
    def mel2hz(m): return 700.0 * (10.0 ** (m / 2595.0) - 1.0)
    mels = np.linspace(hz2mel(20), hz2mel(7600), 82)
    bins = np.floor((n_fft + 1) * mel2hz(mels) / sr).astype(int)
    fb = np.zeros((80, n_fft // 2 + 1), dtype=np.float32)
    for m in range(1, 81):
        f_l, f_c, f_r = bins[m - 1], bins[m], bins[m + 1]
        for k in range(f_l, f_c):
            fb[m - 1, k] = (k - f_l) / max(1, (f_c - f_l))
        for k in range(f_c, f_r):
            fb[m - 1, k] = (f_r - k) / max(1, (f_r - f_c))
    mel_spec = np.log(np.maximum(mag @ fb.T, 1e-10))
    mel_spec -= mel_spec.mean(axis=0, keepdims=True)
    return mel_spec.astype(np.float32)[None, :, :]


def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def normalize_hinglish(text):
    # Lightweight Romanized Hindi phonetic/Devanagari-hint normalizer for TTS
    repl = {
        r"\b[Bb]hai\b": "bhay",
        r"\baaj\b": "aaj",
        r"\bka\b": "kaa",
        r"\bkaro\b": "kuh-ro",
        r"\bkar do\b": "kuh-r doh",
        r"\baur\b": "or",
        r"\bmera\b": "may-raa",
        r"\bkoi\b": "ko-ee",
        r"\baaya hai kya\b": "aa-yaa hai kyaa",
        r"\bkaisa hai\b": "kai-saa hai",
    }
    out = text
    for pat, sub in repl.items():
        out = re.sub(pat, sub, out)
    return out


def sys_stats():
    vm = psutil.virtual_memory()
    return {
        "avail_gb": round(vm.available / (1024 ** 3), 2),
        "cpu_pct": psutil.cpu_percent(interval=0.2),
        "proc_rss_mb": round(psutil.Process().memory_info().rss / (1024 ** 2), 1),
    }


def run_all():
    results = {"baseline": sys_stats(), "tts_kokoro": [], "vad_silero": {}, "speaker_wespeaker": {}, "stt_whisper": [], "combined": {}}

    # 1. Kokoro 82M ONNX TTS
    t0 = time.perf_counter()
    kokoro = Kokoro(KOKORO_ONNX, KOKORO_VOICES)
    # Workaround kokoro-onnx 0.4.7 bug: line 107 passes speed as int32 even when ONNX expects float32
    _orig_run = kokoro.sess.run
    def _patched_run(output_names, input_feed, run_options=None):
        if "speed" in input_feed and isinstance(input_feed["speed"], np.ndarray) and input_feed["speed"].dtype == np.int32:
            input_feed["speed"] = input_feed["speed"].astype(np.float32)
        return _orig_run(output_names, input_feed, run_options)
    kokoro.sess.run = _patched_run
    results["kokoro_load_s"] = round(time.perf_counter() - t0, 3)
    results["kokoro_after_load"] = sys_stats()

    tts_cases = [
        ("en_cmd_heart", "af_heart", "en-us", "Open the browser and check today's weather."),
        ("en_long_michael", "am_michael", "en-us", "Hey bro, I checked your calendar for tomorrow. You have two meetings in the morning and free time after two PM."),
        ("en_spk3_daniel", "bm_daniel", "en-gb", "Please summarize the latest project notes and prepare the action items."),
        ("hi_alpha", "hf_alpha", "hi", "नमस्ते भाई, आज का मौसम कैसा है और मेरा कैलेंडर खोलो।"),
        ("hinglish_raw", "af_heart", "en-us", "Bhai aaj ka weather check karo aur Chrome open kar do."),
        ("hinglish_norm", "af_heart", "en-us", normalize_hinglish("Bhai aaj ka weather check karo aur Chrome open kar do.")),
    ]
    wav16_paths = {}
    for cid, voice, lang, text in tts_cases:
        t_s = time.perf_counter()
        try:
            samples, sr = kokoro.create(text, voice=voice, speed=1.0, lang=lang)
            gen_s = time.perf_counter() - t_s
            dur_s = len(samples) / float(sr)
            wav_p = os.path.join(AUDIO_DIR, f"{cid}_24k.wav")
            wav16_p = os.path.join(AUDIO_DIR, f"{cid}_16k.wav")
            sf.write(wav_p, samples, sr)
            s16 = resample_linear(samples, sr, 16000)
            sf.write(wav16_p, s16, 16000)
            wav16_paths[cid] = wav16_p
            results["tts_kokoro"].append({
                "id": cid, "voice": voice, "lang": lang, "status": "OK",
                "gen_s": round(gen_s, 3), "audio_s": round(dur_s, 3),
                "rtf": round(gen_s / dur_s, 3) if dur_s > 0 else None,
                "sys": sys_stats(),
            })
        except Exception as e:
            results["tts_kokoro"].append({"id": cid, "voice": voice, "lang": lang, "status": "ERR", "err": str(e)})

    # 2. Silero VAD benchmark
    vad_sess = ort.InferenceSession(SILERO_ONNX, providers=["CPUExecutionProvider"])
    audio_test, _ = sf.read(wav16_paths["en_long_michael"], dtype="float32")
    # Pad 0.5s silence before and after
    padded = np.concatenate([np.zeros(8000, dtype=np.float32), audio_test, np.zeros(8000, dtype=np.float32)])
    state = np.zeros((2, 1, 128), dtype=np.float32)
    sr_arr = np.array(16000, dtype=np.int64)
    probs = []
    t0 = time.perf_counter()
    for i in range(0, len(padded) - 512, 512):
        chunk = padded[i:i + 512][None, :]
        out, state = vad_sess.run(None, {"input": chunk, "state": state, "sr": sr_arr})
        probs.append(float(out[0, 0]))
    vad_dt = time.perf_counter() - t0
    speech_chunks = sum(1 for p in probs if p > 0.5)
    results["vad_silero"] = {
        "chunks": len(probs),
        "total_ms": round(vad_dt * 1000, 2),
        "ms_per_32ms_chunk": round((vad_dt / max(1, len(probs))) * 1000, 3),
        "speech_chunks_detected": speech_chunks,
        "barge_in_capable": (vad_dt / max(1, len(probs))) < 0.032,
        "sys": sys_stats(),
    }

    # 3. WeSpeaker ONNX Speaker Recognition
    ws_sess = ort.InferenceSession(WESPEAKER_ONNX, providers=["CPUExecutionProvider"])
    spk_embs = {}
    spk_times = {}
    for cid in ["en_cmd_heart", "en_long_michael", "en_spk3_daniel", "hinglish_raw"]:
        w, _ = sf.read(wav16_paths[cid], dtype="float32")
        t0 = time.perf_counter()
        fb = compute_fbank_80(w, 16000)
        emb = ws_sess.run(None, {"feats": fb})[0][0]
        spk_times[cid] = round((time.perf_counter() - t0) * 1000, 2)
        spk_embs[cid] = emb
    # Short 1.2s clip of af_heart vs full af_heart
    w_short, _ = sf.read(wav16_paths["en_cmd_heart"], dtype="float32")
    w_short = w_short[:19200]
    emb_short = ws_sess.run(None, {"feats": compute_fbank_80(w_short, 16000)})[0][0]
    results["speaker_wespeaker"] = {
        "embed_ms": spk_times,
        "dim": int(len(spk_embs["en_cmd_heart"])),
        "same_spk_heart_diff_text": round(cosine(spk_embs["en_cmd_heart"], spk_embs["hinglish_raw"]), 4),
        "same_spk_heart_short_1_2s": round(cosine(spk_embs["en_cmd_heart"], emb_short), 4),
        "diff_spk_heart_vs_michael": round(cosine(spk_embs["en_cmd_heart"], spk_embs["en_long_michael"]), 4),
        "diff_spk_heart_vs_daniel": round(cosine(spk_embs["en_cmd_heart"], spk_embs["en_spk3_daniel"]), 4),
        "diff_spk_michael_vs_daniel": round(cosine(spk_embs["en_long_michael"], spk_embs["en_spk3_daniel"]), 4),
        "sys": sys_stats(),
    }

    # 4. Whisper.cpp tiny vs base
    for wname, wmodel in [("tiny", WHISPER_TINY), ("base", WHISPER_BASE)]:
        if not os.path.exists(wmodel):
            continue
        for cid in ["en_cmd_heart", "hi_alpha", "hinglish_raw"]:
            if cid not in wav16_paths:
                continue
            t0 = time.perf_counter()
            p = subprocess.run([WHISPER_CLI, "-m", wmodel, "-f", wav16_paths[cid], "-t", "3", "-l", "auto", "-nt"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
            results["stt_whisper"].append({
                "model": wname, "sample": cid, "latency_s": round(time.perf_counter() - t0, 3),
                "transcript": p.stdout.strip(), "exit_code": p.returncode,
            })

    # 5. Combined System Benchmark (Voice + Stage 03D Vision + Local 0.6B LLM + Tauri Probe)
    avail = psutil.virtual_memory().available / (1024 ** 3)
    if avail >= 3.0:
        tauri_p = subprocess.Popen([TAURI_EXE]) if os.path.exists(TAURI_EXE) else None
        llm_p = subprocess.Popen([LLAMA_SERVER, "-m", LLM_MODEL, "-t", "2", "-c", "2048", "--host", "127.0.0.1", "--port", "18084"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            loaded = False
            for _ in range(60):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:18084/health", timeout=2) as r:
                        if r.status == 200:
                            loaded = True
                            break
                except Exception:
                    time.sleep(0.5)
            t_start = time.perf_counter()
            # Run 1 STT + 1 Speaker ID + 1 LLM turn + 1 Kokoro TTS + 1 VAD check concurrently with Tauri
            w_p = subprocess.run([WHISPER_CLI, "-m", WHISPER_TINY, "-f", wav16_paths["en_cmd_heart"], "-t", "2", "-nt"], capture_output=True, text=True, timeout=60)
            t_llm = time.perf_counter()
            req = urllib.request.Request("http://127.0.0.1:18084/v1/chat/completions", data=json.dumps({"model": "qwen", "messages": [{"role": "user", "content": "Say hello in 6 words."}], "max_tokens": 20}).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                llm_out = json.loads(r.read().decode())["choices"][0]["message"]["content"]
            llm_s = time.perf_counter() - t_llm
            t_tts = time.perf_counter()
            s_out, _ = kokoro.create(llm_out or "Hello bro, ready to help.", voice="af_heart", speed=1.0, lang="en-us")
            tts_s = time.perf_counter() - t_tts
            results["combined"] = {
                "loaded": loaded,
                "whisper_tiny_exit": w_p.returncode,
                "llm_s": round(llm_s, 3),
                "kokoro_tts_s": round(tts_s, 3),
                "end_to_end_s": round(time.perf_counter() - t_start, 3),
                "sys": sys_stats(),
            }
        finally:
            llm_p.terminate()
            llm_p.wait(timeout=5)
            if tauri_p:
                tauri_p.terminate()
                tauri_p.wait(timeout=5)

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run_all()
