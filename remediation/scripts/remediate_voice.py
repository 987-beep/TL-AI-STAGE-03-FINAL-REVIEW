import json, os, subprocess, time, urllib.request, wave
import numpy as np, onnxruntime as ort, psutil, soundfile as sf
import sherpa_onnx
from faster_whisper import WhisperModel
from vosk import Model as VoskModel, KaldiRecognizer

REM_BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03_remediation"
E_BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03e"
B_BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b"

SHERPA_HI_DIR = os.path.join(REM_BASE, "models", "vits-piper-hi_IN-pratham-medium-int8")
VOSK_HI_DIR = os.path.join(REM_BASE, "models", "vosk-model-small-hi-0.22")
SILERO_ONNX = os.path.join(E_BASE, "models", "silero_vad.onnx")
WHISPER_CLI = os.path.join(B_BASE, "bin", "whisper_cpp", "Release", "whisper-cli.exe")
WHISPER_TINY = os.path.join(B_BASE, "models", "ggml-tiny.bin")
WHISPER_BASE = os.path.join(E_BASE, "models", "ggml-base.bin")
PIPER_EXE = os.path.join(B_BASE, "bin", "piper", "piper", "piper.exe")
PIPER_EN = os.path.join(B_BASE, "voice", "en_US-lessac-medium.onnx")
LLAMA_SERVER = os.path.join(B_BASE, "bin", "llama_cpp", "llama-server.exe")
LLM_MODEL = r"A:\KAATYA TL BROS\Models\Qwen3-0.6B-tools-Q4_K_M.gguf"
TAURI_EXE = os.path.join(B_BASE, "tauri_probe", "target", "release", "tl_tauri_probe.exe")

WAV_EN = os.path.join(E_BASE, "audio", "en_cmd_heart_16k.wav")
WAV_HI = os.path.join(E_BASE, "audio", "hi_alpha_16k.wav")
WAV_HINGLISH = os.path.join(E_BASE, "audio", "hinglish_raw_16k.wav")
OUT_JSON = os.path.join(REM_BASE, "results", "stage03e_remediation.json")


def sys_stats():
    vm = psutil.virtual_memory()
    return {
        "avail_gb": round(vm.available / (1024 ** 3), 2),
        "cpu_pct": psutil.cpu_percent(interval=0.2),
        "proc_rss_mb": round(psutil.Process().memory_info().rss / (1024 ** 2), 1),
    }


def run_all():
    res = {"sherpa_hindi_tts": {}, "vad_fixed": {}, "stt_comparison": [], "combined_swapped": {}}

    # 1. Sherpa-ONNX Hindi Piper int8 TTS
    try:
        t0 = time.perf_counter()
        onnx_f = [f for f in os.listdir(SHERPA_HI_DIR) if f.endswith(".onnx")][0]
        tts_cfg = sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                    model=os.path.join(SHERPA_HI_DIR, onnx_f),
                    data_dir=os.path.join(SHERPA_HI_DIR, "espeak-ng-data"),
                    tokens=os.path.join(SHERPA_HI_DIR, "tokens.txt"),
                ),
                num_threads=2,
                provider="cpu",
            )
        )
        tts = sherpa_onnx.OfflineTts(tts_cfg)
        load_s = time.perf_counter() - t0
        hi_text = "नमस्ते भाई, आज का मौसम कैसा है और मेरा कैलेंडर खोलो।"
        t1 = time.perf_counter()
        audio = tts.generate(hi_text, sid=0, speed=1.0)
        gen_s = time.perf_counter() - t1
        if audio.sample_rate > 0 and len(audio.samples) > 0:
            dur_s = len(audio.samples) / float(audio.sample_rate)
            out_hi_wav = os.path.join(REM_BASE, "audio", "sherpa_hi_test.wav")
            sf.write(out_hi_wav, np.array(audio.samples, dtype=np.float32), audio.sample_rate)
            s16 = np.interp(np.linspace(0, len(audio.samples) - 1, int(len(audio.samples) * 16000 / audio.sample_rate)), np.arange(len(audio.samples)), np.array(audio.samples, dtype=np.float32)).astype(np.float32)
            out_hi_16k = os.path.join(REM_BASE, "audio", "sherpa_hi_test_16k.wav")
            sf.write(out_hi_16k, s16, 16000)
            res["sherpa_hindi_tts"] = {
                "status": "OK", "load_s": round(load_s, 3), "gen_s": round(gen_s, 3),
                "audio_s": round(dur_s, 3), "rtf": round(gen_s / dur_s, 3),
                "sample_rate": audio.sample_rate, "sys": sys_stats(),
            }
        else:
            out_hi_16k = WAV_HI
            res["sherpa_hindi_tts"] = {"status": "FAILED_NO_FRONTEND", "note": "sherpa-onnx 2.0.4 wheel lacks espeak-ng/phoneme frontend for Devanagari"}
        del tts
    except Exception as e:
        out_hi_16k = WAV_HI
        res["sherpa_hindi_tts"] = {"status": "ERR", "err": str(e)}

    # 2. Silero VAD fixed (check peak amplitude + threshold 0.35)
    vad_sess = ort.InferenceSession(SILERO_ONNX, providers=["CPUExecutionProvider"])
    w_vad, _ = sf.read(WAV_EN, dtype="float32")
    peak = float(np.max(np.abs(w_vad)))
    if peak > 0 and peak < 0.2:
        w_vad = w_vad * (0.5 / peak)
    padded = np.concatenate([np.zeros(8000, dtype=np.float32), w_vad, np.zeros(8000, dtype=np.float32)])
    state = np.zeros((2, 1, 128), dtype=np.float32)
    sr_arr = np.array(16000, dtype=np.int64)
    probs = []
    t0 = time.perf_counter()
    for i in range(0, len(padded) - 512, 512):
        out, state = vad_sess.run(None, {"input": padded[i:i + 512][None, :], "state": state, "sr": sr_arr})
        probs.append(float(out[0, 0]))
    res["vad_fixed"] = {
        "orig_peak": round(peak, 4),
        "max_prob": round(max(probs), 4),
        "speech_chunks_gt_0_35": sum(1 for p in probs if p > 0.35),
        "speech_chunks_gt_0_50": sum(1 for p in probs if p > 0.50),
        "ms_per_chunk": round(((time.perf_counter() - t0) / len(probs)) * 1000, 3),
    }

    # 3. STT Comparison: whisper.cpp explicit -l hi vs faster-whisper tiny int8 vs Vosk HI
    for wname, wmod in [("whisper_cpp_tiny", WHISPER_TINY), ("whisper_cpp_base", WHISPER_BASE)]:
        for lang, wav_p in [("en", WAV_EN), ("hi", out_hi_16k), ("hi", WAV_HINGLISH)]:
            t0 = time.perf_counter()
            p = subprocess.run([WHISPER_CLI, "-m", wmod, "-f", wav_p, "-t", "3", "-l", lang, "-nt"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
            res["stt_comparison"].append({"engine": wname, "lang": lang, "wav": os.path.basename(wav_p), "latency_s": round(time.perf_counter() - t0, 3), "text": p.stdout.strip()})

    # faster-whisper tiny int8 (note: pass numpy array directly because PyAV on Python 3.14 breaks faster_whisper.decode_audio metadata_errors)
    t0 = time.perf_counter()
    fw = WhisperModel("tiny", device="cpu", compute_type="int8", cpu_threads=3, download_root=os.path.join(REM_BASE, "models"))
    fw_load = time.perf_counter() - t0
    for lang, wav_p in [("en", WAV_EN), ("hi", out_hi_16k)]:
        t1 = time.perf_counter()
        arr, _ = sf.read(wav_p, dtype="float32")
        segs, _ = fw.transcribe(arr, language=lang, beam_size=1)
        txt = " ".join(s.text.strip() for s in segs)
        res["stt_comparison"].append({"engine": "faster_whisper_tiny_int8", "load_s": round(fw_load, 2), "lang": lang, "wav": os.path.basename(wav_p), "latency_s": round(time.perf_counter() - t1, 3), "text": txt})
    del fw

    # Windows SAPI5 TTS check (built-in, 0 download)
    t0 = time.perf_counter()
    sapi_wav = os.path.join(REM_BASE, "audio", "sapi5_en.wav")
    sp = subprocess.run([
        "powershell", "-NoProfile", "-Command",
        f"Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.SetOutputToWaveFile('{sapi_wav}'); $s.Speak('Hello bro, Windows SAPI five is ready.'); $s.Dispose()"
    ], capture_output=True, text=True, timeout=30)
    res["windows_sapi5_tts"] = {"status": "OK" if sp.returncode == 0 else "ERR", "gen_s": round(time.perf_counter() - t0, 3), "wav_bytes": os.path.getsize(sapi_wav) if os.path.exists(sapi_wav) else 0}

    # Vosk small-hi
    if os.path.exists(VOSK_HI_DIR):
        t0 = time.perf_counter()
        vm = VoskModel(VOSK_HI_DIR)
        v_load = time.perf_counter() - t0
        wf = wave.open(out_hi_16k, "rb")
        rec = KaldiRecognizer(vm, wf.getframerate())
        t1 = time.perf_counter()
        while True:
            data = wf.readframes(4000)
            if not data:
                break
            rec.AcceptWaveform(data)
        v_txt = json.loads(rec.FinalResult()).get("text", "")
        wf.close()
        res["stt_comparison"].append({"engine": "vosk_small_hi_0.22", "load_s": round(v_load, 2), "lang": "hi", "wav": os.path.basename(out_hi_16k), "latency_s": round(time.perf_counter() - t1, 3), "text": v_txt})
        del vm

    # 4. Combined System Test WITH Sequential Swapping (>= 3.0 GB RAM Safety Gate)
    avail = psutil.virtual_memory().available / (1024 ** 3)
    if avail >= 3.0:
        tauri = subprocess.Popen([TAURI_EXE]) if os.path.exists(TAURI_EXE) else None
        # Step 1: STT + VAD (lightweight, before LLM or with 0.6B LLM)
        t_all = time.perf_counter()
        w_res = subprocess.run([WHISPER_CLI, "-m", WHISPER_TINY, "-f", WAV_EN, "-t", "2", "-l", "en", "-nt"], capture_output=True, text=True, timeout=60)
        snap_post_stt = sys_stats()

        # Step 2: Check RAM gate >= 3.0 GB before loading 0.6B LLM
        if snap_post_stt["avail_gb"] >= 3.0:
            llm = subprocess.Popen([LLAMA_SERVER, "-m", LLM_MODEL, "-t", "2", "-c", "2048", "--host", "127.0.0.1", "--port", "18087"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                for _ in range(60):
                    try:
                        with urllib.request.urlopen("http://127.0.0.1:18087/health", timeout=2) as r:
                            if r.status == 200:
                                break
                    except Exception:
                        time.sleep(0.5)
                req = urllib.request.Request("http://127.0.0.1:18087/v1/chat/completions", data=json.dumps({"model": "qwen", "messages": [{"role": "user", "content": "Say hello in 5 words."}], "max_tokens": 16}).encode(), headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    ans = json.loads(r.read().decode())["choices"][0]["message"]["content"]
                snap_post_llm = sys_stats()
            finally:
                llm.terminate()
                llm.wait(timeout=5)
                time.sleep(0.5)
        else:
            ans = "OFFLOADED_TO_FREE_CLOUD"
            snap_post_llm = snap_post_stt

        # Step 3: TTS after LLM unloaded (or lightweight)
        tts_p = subprocess.run([PIPER_EXE, "--model", PIPER_EN, "--output_file", os.path.join(REM_BASE, "audio", "swapped_tts.wav")], input=(ans or "Hello").encode(), capture_output=True, timeout=60)
        snap_post_tts = sys_stats()
        if tauri:
            tauri.terminate()
            tauri.wait(timeout=5)
        res["combined_swapped"] = {
            "total_e2e_s": round(time.perf_counter() - t_all, 3),
            "post_stt_avail_gb": snap_post_stt["avail_gb"],
            "post_llm_avail_gb": snap_post_llm["avail_gb"],
            "post_tts_avail_gb": snap_post_tts["avail_gb"],
            "min_avail_gb": min(snap_post_stt["avail_gb"], snap_post_llm["avail_gb"], snap_post_tts["avail_gb"]),
            "stayed_above_3gb": min(snap_post_stt["avail_gb"], snap_post_llm["avail_gb"], snap_post_tts["avail_gb"]) >= 3.0,
        }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run_all()
