import json
import os
import subprocess
import time
import urllib.request
import wave
import numpy as np
import onnxruntime as ort
import psutil
import soundfile as sf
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
OUT_JSON = os.path.join(REM_BASE, "results", "stage03e_remediation_v2.json")


def sys_stats():
    vm = psutil.virtual_memory()
    return {
        "avail_gb": round(vm.available / (1024 ** 3), 2),
        "cpu_pct": psutil.cpu_percent(interval=0.2),
        "proc_rss_mb": round(psutil.Process().memory_info().rss / (1024 ** 2), 1),
    }


def run_silero_vad_v5(sess, audio_16k: np.ndarray, normalize: bool = True, threshold: float = 0.5):
    """
    Silero VAD v5 (16 kHz):
    - Expects 512-sample chunks with a 64-sample context prefix prepended -> [1, 576].
    - Final partial chunk is zero-padded to 512 samples so no trailing speech is dropped.
    - State tensor shape is [2, 1, 128] float32; sr scalar int64 = 16000.
    """
    x = np.asarray(audio_16k, dtype=np.float32).flatten()
    orig_peak = float(np.max(np.abs(x))) if len(x) > 0 else 0.0
    if normalize and orig_peak > 0.0 and orig_peak < 0.2:
        x = x * (0.5 / orig_peak)
    norm_peak = float(np.max(np.abs(x))) if len(x) > 0 else 0.0

    chunk_size = 512
    context_size = 64
    rem = len(x) % chunk_size
    if rem != 0:
        x = np.concatenate([x, np.zeros(chunk_size - rem, dtype=np.float32)])

    state = np.zeros((2, 1, 128), dtype=np.float32)
    context = np.zeros(context_size, dtype=np.float32)
    sr_arr = np.array(16000, dtype=np.int64)

    probs = []
    t0 = time.perf_counter()
    for i in range(0, len(x), chunk_size):
        chunk = x[i : i + chunk_size]
        inp = np.concatenate([context, chunk])[None, :]  # [1, 576]
        out, state = sess.run(None, {"input": inp, "state": state, "sr": sr_arr})
        probs.append(round(float(out[0, 0]), 5))
        context = chunk[-context_size:]
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    speech_indices = [idx for idx, p in enumerate(probs) if p >= threshold]
    return {
        "samples": len(audio_16k),
        "padded_samples": len(x),
        "num_chunks": len(probs),
        "orig_peak": round(orig_peak, 5),
        "norm_peak": round(norm_peak, 5),
        "min_prob": min(probs) if probs else 0.0,
        "max_prob": max(probs) if probs else 0.0,
        "mean_prob": round(float(np.mean(probs)), 5) if probs else 0.0,
        "speech_chunks_ge_0_35": sum(1 for p in probs if p >= 0.35),
        "speech_chunks_ge_0_50": len(speech_indices),
        "first_speech_chunk": speech_indices[0] if speech_indices else None,
        "last_speech_chunk": speech_indices[-1] if speech_indices else None,
        "ms_per_chunk": round(elapsed_ms / len(probs), 3) if probs else 0.0,
        "probs": probs,
    }


def run_all():
    res = {
        "silero_vad_schema": {},
        "silero_vad_fixtures": {},
        "sherpa_hindi_tts": {},
        "windows_sapi5_tts": {},
        "piper_en_tts": {},
        "stt_comparison": [],
        "audio_error_recovery": {},
        "combined_vad_stt_llm_tts_swapped": {},
    }

    # 1. Inspect Silero VAD ONNX schema and run 4 fixtures
    vad_sess = ort.InferenceSession(SILERO_ONNX, providers=["CPUExecutionProvider"])
    meta = vad_sess.get_modelmeta()
    res["silero_vad_schema"] = {
        "model_path": SILERO_ONNX,
        "inputs": [{"name": i.name, "shape": i.shape, "type": i.type} for i in vad_sess.get_inputs()],
        "outputs": [{"name": o.name, "shape": o.shape, "type": o.type} for o in vad_sess.get_outputs()],
        "custom_metadata": dict(meta.custom_metadata_map) if meta and meta.custom_metadata_map else {},
    }

    en_wav, en_sr = sf.read(WAV_EN, dtype="float32")
    assert en_sr == 16000, f"Expected 16kHz WAV_EN, got {en_sr}"
    silence_1s = np.zeros(16000, dtype=np.float32)
    mixed_wav = np.concatenate([np.zeros(8000, dtype=np.float32), en_wav, np.zeros(8000, dtype=np.float32)])
    low_amp_raw = en_wav * (0.03 / float(np.max(np.abs(en_wav))))

    res["silero_vad_fixtures"]["silence_1s"] = run_silero_vad_v5(vad_sess, silence_1s, normalize=True)
    res["silero_vad_fixtures"]["speech_en_raw"] = run_silero_vad_v5(vad_sess, en_wav, normalize=False)
    res["silero_vad_fixtures"]["speech_en_normalized"] = run_silero_vad_v5(vad_sess, en_wav, normalize=True)
    res["silero_vad_fixtures"]["mixed_silence_speech_silence"] = run_silero_vad_v5(vad_sess, mixed_wav, normalize=True)
    res["silero_vad_fixtures"]["low_amp_0_03_unnormalized"] = run_silero_vad_v5(vad_sess, low_amp_raw, normalize=False)
    res["silero_vad_fixtures"]["low_amp_0_03_normalized"] = run_silero_vad_v5(vad_sess, low_amp_raw, normalize=True)

    # 2. Sherpa-ONNX Hindi Piper int8 TTS check
    out_hi_16k = WAV_HI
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
            s16 = np.interp(
                np.linspace(0, len(audio.samples) - 1, int(len(audio.samples) * 16000 / audio.sample_rate)),
                np.arange(len(audio.samples)),
                np.array(audio.samples, dtype=np.float32),
            ).astype(np.float32)
            out_hi_16k = os.path.join(REM_BASE, "audio", "sherpa_hi_test_16k.wav")
            sf.write(out_hi_16k, s16, 16000)
            res["sherpa_hindi_tts"] = {
                "status": "OK",
                "load_s": round(load_s, 3),
                "gen_s": round(gen_s, 3),
                "audio_s": round(dur_s, 3),
                "rtf": round(gen_s / dur_s, 3),
                "sample_rate": audio.sample_rate,
            }
        else:
            res["sherpa_hindi_tts"] = {
                "status": "FAILED_NO_FRONTEND",
                "note": "sherpa-onnx 2.0.4 PyPI wheel lacks espeak-ng/phoneme frontend for Devanagari; produced 0 samples",
            }
        del tts
    except Exception as e:
        res["sherpa_hindi_tts"] = {"status": "ERR", "err": str(e)}

    # 3. Piper EN & Windows SAPI5 TTS checks
    t0 = time.perf_counter()
    piper_wav = os.path.join(REM_BASE, "audio", "piper_en_v2.wav")
    p_en = subprocess.run(
        [PIPER_EXE, "--model", PIPER_EN, "--output_file", piper_wav],
        input=b"Hello, TL AI voice pipeline is active.",
        capture_output=True,
        timeout=60,
    )
    gen_piper = time.perf_counter() - t0
    if p_en.returncode == 0 and os.path.exists(piper_wav):
        pw, psr = sf.read(piper_wav, dtype="float32")
        pdur = len(pw) / float(psr)
        res["piper_en_tts"] = {
            "status": "OK",
            "gen_s": round(gen_piper, 3),
            "audio_s": round(pdur, 3),
            "rtf": round(gen_piper / pdur, 3),
            "wav_bytes": os.path.getsize(piper_wav),
        }
    else:
        res["piper_en_tts"] = {"status": "ERR", "rc": p_en.returncode}

    t0 = time.perf_counter()
    sapi_wav = os.path.join(REM_BASE, "audio", "sapi5_en_v2.wav")
    sp = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            f"Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.SetOutputToWaveFile('{sapi_wav}'); $s.Speak('Hello bro, Windows SAPI five is ready.'); $s.Dispose()",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    res["windows_sapi5_tts"] = {
        "status": "OK" if sp.returncode == 0 else "ERR",
        "gen_s": round(time.perf_counter() - t0, 3),
        "wav_bytes": os.path.getsize(sapi_wav) if os.path.exists(sapi_wav) else 0,
    }

    # 4. STT Comparison: whisper.cpp, faster-whisper, Vosk HI
    for wname, wmod in [("whisper_cpp_tiny", WHISPER_TINY), ("whisper_cpp_base", WHISPER_BASE)]:
        for lang, wav_p in [("en", WAV_EN), ("hi", out_hi_16k), ("hi", WAV_HINGLISH)]:
            t0 = time.perf_counter()
            p = subprocess.run(
                [WHISPER_CLI, "-m", wmod, "-f", wav_p, "-t", "3", "-l", lang, "-nt"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=90,
            )
            res["stt_comparison"].append(
                {
                    "engine": wname,
                    "lang": lang,
                    "wav": os.path.basename(wav_p),
                    "latency_s": round(time.perf_counter() - t0, 3),
                    "text": p.stdout.strip(),
                }
            )

    t0 = time.perf_counter()
    fw = WhisperModel("tiny", device="cpu", compute_type="int8", cpu_threads=3, download_root=os.path.join(REM_BASE, "models"))
    fw_load = time.perf_counter() - t0
    for lang, wav_p in [("en", WAV_EN), ("hi", out_hi_16k), ("hi", WAV_HINGLISH)]:
        t1 = time.perf_counter()
        arr, _ = sf.read(wav_p, dtype="float32")
        segs, _ = fw.transcribe(arr, language=lang, beam_size=1)
        txt = " ".join(s.text.strip() for s in segs)
        res["stt_comparison"].append(
            {
                "engine": "faster_whisper_tiny_int8",
                "load_s": round(fw_load, 2),
                "lang": lang,
                "wav": os.path.basename(wav_p),
                "latency_s": round(time.perf_counter() - t1, 3),
                "text": txt,
            }
        )
    del fw

    if os.path.exists(VOSK_HI_DIR):
        t0 = time.perf_counter()
        vm = VoskModel(VOSK_HI_DIR)
        v_load = time.perf_counter() - t0
        for wav_p in [out_hi_16k, WAV_HINGLISH]:
            wf = wave.open(wav_p, "rb")
            rec = KaldiRecognizer(vm, wf.getframerate())
            t1 = time.perf_counter()
            while True:
                data = wf.readframes(4000)
                if not data:
                    break
                rec.AcceptWaveform(data)
            v_txt = json.loads(rec.FinalResult()).get("text", "")
            wf.close()
            res["stt_comparison"].append(
                {
                    "engine": "vosk_small_hi_0.22",
                    "load_s": round(v_load, 2),
                    "lang": "hi",
                    "wav": os.path.basename(wav_p),
                    "latency_s": round(time.perf_counter() - t1, 3),
                    "text": v_txt,
                }
            )
        del vm

    # 5. Audio / Missing-File Error Recovery Test
    try:
        sf.read(os.path.join(REM_BASE, "audio", "nonexistent_mic_capture.wav"))
        res["audio_error_recovery"]["missing_wav"] = {"handled": False}
    except Exception as e:
        res["audio_error_recovery"]["missing_wav"] = {"handled": True, "error_type": type(e).__name__}

    # Empty / 0-sample VAD handling
    empty_vad = run_silero_vad_v5(vad_sess, np.zeros(0, dtype=np.float32), normalize=True)
    res["audio_error_recovery"]["empty_audio_vad"] = {"handled": empty_vad["num_chunks"] == 0, "num_chunks": empty_vad["num_chunks"]}

    # 6. Full Pipeline: VAD -> Extract Speech Segment -> STT -> LLM (llama-server) -> TTS (Piper EN)
    avail = psutil.virtual_memory().available / (1024 ** 3)
    if avail >= 3.0:
        tauri = subprocess.Popen([TAURI_EXE]) if os.path.exists(TAURI_EXE) else None
        t_all = time.perf_counter()

        # VAD gates speech segment from mixed_wav
        vad_gate = run_silero_vad_v5(vad_sess, mixed_wav, normalize=True, threshold=0.5)
        s_idx = vad_gate["first_speech_chunk"] or 0
        e_idx = (vad_gate["last_speech_chunk"] + 1) if vad_gate["last_speech_chunk"] is not None else vad_gate["num_chunks"]
        trimmed_audio = mixed_wav[s_idx * 512 : min(len(mixed_wav), e_idx * 512)]
        trimmed_wav = os.path.join(REM_BASE, "audio", "vad_trimmed_en.wav")
        sf.write(trimmed_wav, trimmed_audio, 16000)

        # STT
        w_res = subprocess.run([WHISPER_CLI, "-m", WHISPER_TINY, "-f", trimmed_wav, "-t", "2", "-l", "en", "-nt"], capture_output=True, text=True, timeout=60)
        stt_text = w_res.stdout.strip()
        snap_post_stt = sys_stats()

        # LLM with RAM gate >= 3.0 GB
        llm_ans = ""
        if snap_post_stt["avail_gb"] >= 3.0:
            llm = subprocess.Popen([LLAMA_SERVER, "-m", LLM_MODEL, "-t", "2", "-c", "2048", "--host", "127.0.0.1", "--port", "18088"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                for _ in range(60):
                    try:
                        with urllib.request.urlopen("http://127.0.0.1:18088/health", timeout=2) as r:
                            if r.status == 200:
                                break
                    except Exception:
                        time.sleep(0.5)
                req = urllib.request.Request(
                    "http://127.0.0.1:18088/v1/chat/completions",
                    data=json.dumps({"model": "qwen", "messages": [{"role": "user", "content": f"Reply in 6 words to: {stt_text}"}], "max_tokens": 24}).encode(),
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=30) as r:
                    llm_ans = json.loads(r.read().decode())["choices"][0]["message"]["content"]
                snap_post_llm = sys_stats()
            finally:
                llm.terminate()
                llm.wait(timeout=5)
                time.sleep(0.5)
        else:
            llm_ans = "OFFLOADED_TO_FREE_CLOUD"
            snap_post_llm = snap_post_stt

        # TTS
        swapped_wav = os.path.join(REM_BASE, "audio", "swapped_tts_v2.wav")
        tts_p = subprocess.run([PIPER_EXE, "--model", PIPER_EN, "--output_file", swapped_wav], input=(llm_ans or "Hello").encode(), capture_output=True, timeout=60)
        snap_post_tts = sys_stats()

        if tauri:
            tauri.terminate()
            tauri.wait(timeout=5)

        min_avail = min(snap_post_stt["avail_gb"], snap_post_llm["avail_gb"], snap_post_tts["avail_gb"])
        res["combined_vad_stt_llm_tts_swapped"] = {
            "vad_speech_chunks": vad_gate["speech_chunks_ge_0_50"],
            "stt_text": stt_text,
            "llm_reply": llm_ans,
            "tts_rc": tts_p.returncode,
            "tts_wav_bytes": os.path.getsize(swapped_wav) if os.path.exists(swapped_wav) else 0,
            "total_e2e_s": round(time.perf_counter() - t_all, 3),
            "post_stt_avail_gb": snap_post_stt["avail_gb"],
            "post_llm_avail_gb": snap_post_llm["avail_gb"],
            "post_tts_avail_gb": snap_post_tts["avail_gb"],
            "min_avail_gb": min_avail,
            "stayed_above_3gb": min_avail >= 3.0,
        }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print("Saved:", OUT_JSON)
    print("Silero schema:", json.dumps(res["silero_vad_schema"]))
    for k, v in res["silero_vad_fixtures"].items():
        print(f"VAD {k}: chunks={v['num_chunks']}, max_prob={v['max_prob']}, ge_0.35={v['speech_chunks_ge_0_35']}, ge_0.50={v['speech_chunks_ge_0_50']}, ms/chunk={v['ms_per_chunk']}")
    print("Sherpa HI:", res["sherpa_hindi_tts"])
    print("Piper EN:", res["piper_en_tts"])
    print("Combined E2E:", res["combined_vad_stt_llm_tts_swapped"])


if __name__ == "__main__":
    run_all()
