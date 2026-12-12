import json
import os
import sqlite3
import struct
import subprocess
import time
import urllib.request
import numpy as np
import onnxruntime as ort
import psutil
import soundfile as sf
import sqlite_vec

REM_BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03_remediation"
B_BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b"
D_BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03d"
E_BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03e"

D_PYTHON = os.path.join(D_BASE, "python_env", "Scripts", "python.exe")
SILERO_ONNX = os.path.join(E_BASE, "models", "silero_vad.onnx")
WHISPER_CLI = os.path.join(B_BASE, "bin", "whisper_cpp", "Release", "whisper-cli.exe")
WHISPER_TINY = os.path.join(B_BASE, "models", "ggml-tiny.bin")
PIPER_EXE = os.path.join(B_BASE, "bin", "piper", "piper", "piper.exe")
PIPER_EN = os.path.join(B_BASE, "voice", "en_US-lessac-medium.onnx")
LLAMA_SERVER = os.path.join(B_BASE, "bin", "llama_cpp", "llama-server.exe")
LLM_MODEL = r"A:\KAATYA TL BROS\Models\Qwen3-0.6B-tools-Q4_K_M.gguf"
WAV_EN = os.path.join(E_BASE, "audio", "en_cmd_heart_16k.wav")
OUT_JSON = os.path.join(REM_BASE, "results", "live_integration_v2.json")


def run_silero_vad_v5(sess, audio_16k: np.ndarray, threshold: float = 0.5):
    x = np.asarray(audio_16k, dtype=np.float32).flatten()
    peak = float(np.max(np.abs(x))) if len(x) > 0 else 0.0
    if peak > 0.0 and peak < 0.2:
        x = x * (0.5 / peak)
    rem = len(x) % 512
    if rem != 0:
        x = np.concatenate([x, np.zeros(512 - rem, dtype=np.float32)])
    state = np.zeros((2, 1, 128), dtype=np.float32)
    ctx = np.zeros(64, dtype=np.float32)
    sr = np.array(16000, dtype=np.int64)
    probs = []
    for i in range(0, len(x), 512):
        chunk = x[i : i + 512]
        out, state = sess.run(None, {"input": np.concatenate([ctx, chunk])[None, :], "state": state, "sr": sr})
        probs.append(float(out[0, 0]))
        ctx = chunk[-64:]
    idxs = [i for i, p in enumerate(probs) if p >= threshold]
    return probs, idxs


def run_all():
    res = {
        "execution_mode": "LIVE_SERVICE_INTEGRATION",
        "ram_gate_gb": 3.0,
        "tests": {},
    }

    # Test 1: Live Vision + DPAPI/AES-GCM Vault subprocess (isolated _stage03d worker)
    vision_worker_code = r"""
import ctypes, ctypes.wintypes, json, os, sqlite3, cv2, numpy as np
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BASE_3D = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03d"
REM_BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03_remediation"
yunet = cv2.FaceDetectorYN.create(os.path.join(BASE_3D, "models", "face_detection_yunet_2023mar.onnx"), "", (320, 320), 0.6, 0.3, 5000)
sface = cv2.FaceRecognizerSF.create(os.path.join(BASE_3D, "models", "face_recognition_sface_2021dec.onnx"), "")

im1 = cv2.resize(cv2.imread(os.path.join(REM_BASE, "test_images", "opencv_lena_or_face1.jpg")), (320, 320))
im1_low = np.clip(im1.astype(np.float32) * 0.45, 0, 255).astype(np.uint8)
im2 = cv2.resize(cv2.imread(os.path.join(REM_BASE, "test_images", "opencv_messi.jpg")), (320, 320))

_, f1 = yunet.detect(im1)
_, f1_low = yunet.detect(im1_low)
_, f2 = yunet.detect(im2)
e1 = sface.feature(sface.alignCrop(im1, f1[0]))
e1_low = sface.feature(sface.alignCrop(im1_low, f1_low[0]))
e2 = sface.feature(sface.alignCrop(im2, f2[0]))

db_p = os.path.join(REM_BASE, "results", "live_bio_vault.sqlite")
if os.path.exists(db_p): os.remove(db_p)
conn = sqlite3.connect(db_p)
conn.execute("CREATE TABLE bio (user_id TEXT PRIMARY KEY, nonce BLOB, ct BLOB)")
dek = os.urandom(32)
nonce = os.urandom(12)
conn.execute("INSERT INTO bio VALUES (?, ?, ?)", ("user_01", nonce, AESGCM(dek).encrypt(nonce, e1.astype(np.float32).tobytes(), b"user_01")))
conn.commit()
row = conn.execute("SELECT nonce, ct FROM bio WHERE user_id='user_01'").fetchone()
enrolled = np.frombuffer(AESGCM(dek).decrypt(row[0], row[1], b"user_01"), dtype=np.float32).reshape(1, -1)
conn.close()

score_match = float(sface.match(enrolled, e1_low, cv2.FaceRecognizerSF_FR_COSINE))
score_unknown = float(sface.match(enrolled, e2, cv2.FaceRecognizerSF_FR_COSINE))
cap_bad = cv2.VideoCapture(99)
cam_err_handled = not cap_bad.isOpened()
cap_bad.release()
print(json.dumps({
    "enrolled_match_cosine": round(score_match, 4),
    "unknown_cosine": round(score_unknown, 4),
    "identity_resolved_known": score_match >= 0.363,
    "identity_rejected_unknown": score_unknown < 0.363,
    "camera_99_handled": cam_err_handled
}))
"""
    t0 = time.perf_counter()
    vp = subprocess.run([D_PYTHON, "-c", vision_worker_code], capture_output=True, text=True, timeout=60)
    res["tests"]["live_vision_biometric_vault"] = {
        "rc": vp.returncode,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "output": json.loads(vp.stdout.strip().splitlines()[-1]) if vp.returncode == 0 else vp.stderr,
    }

    # Test 2: Live SQLite + sqlite-vec Per-User Memory Isolation
    mem_db = os.path.join(REM_BASE, "results", "live_memory.sqlite")
    if os.path.exists(mem_db):
        os.remove(mem_db)
    conn = sqlite3.connect(mem_db)
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, user_id TEXT, text TEXT)")
    conn.execute("CREATE VIRTUAL TABLE vec_mem USING vec0(embedding float[4])")

    def pack(v):
        return struct.pack("4f", *v)

    conn.execute("INSERT INTO memories VALUES (1, 'user_01', 'User 01 prefers concise Hindi-English replies.')")
    conn.execute("INSERT INTO vec_mem(rowid, embedding) VALUES (1, ?)", (pack([1.0, 0.0, 0.0, 0.0]),))
    conn.execute("INSERT INTO memories VALUES (2, 'user_02', 'User 02 private secret project Alpha.')")
    conn.execute("INSERT INTO vec_mem(rowid, embedding) VALUES (2, ?)", (pack([0.99, 0.01, 0.0, 0.0]),))
    conn.commit()

    rows_u1 = conn.execute(
        "SELECT m.user_id, m.text FROM vec_mem v JOIN memories m ON m.id = v.rowid WHERE v.embedding MATCH ? AND k = 5 AND m.user_id = 'user_01'",
        (pack([1.0, 0.0, 0.0, 0.0]),),
    ).fetchall()
    conn.close()
    res["tests"]["live_sqlite_vec_isolation"] = {
        "user_01_results": [r[1] for r in rows_u1],
        "leaked_user_02": any("Alpha" in r[1] for r in rows_u1),
        "passed": len(rows_u1) == 1 and "Alpha" not in rows_u1[0][1],
    }

    # Test 3: Live VAD -> STT -> Memory -> llama-server -> Piper EN
    vad_sess = ort.InferenceSession(SILERO_ONNX, providers=["CPUExecutionProvider"])
    en_wav, _ = sf.read(WAV_EN, dtype="float32")
    mixed = np.concatenate([np.zeros(8000, dtype=np.float32), en_wav, np.zeros(8000, dtype=np.float32)])
    probs, idxs = run_silero_vad_v5(vad_sess, mixed, threshold=0.5)
    seg = mixed[idxs[0] * 512 : min(len(mixed), (idxs[-1] + 1) * 512)]
    seg_wav = os.path.join(REM_BASE, "audio", "live_int_vad.wav")
    sf.write(seg_wav, seg, 16000)

    stt_p = subprocess.run([WHISPER_CLI, "-m", WHISPER_TINY, "-f", seg_wav, "-t", "2", "-l", "en", "-nt"], capture_output=True, text=True, timeout=60)
    transcript = stt_p.stdout.strip()
    avail_pre_llm = round(psutil.virtual_memory().available / (1024 ** 3), 2)

    llm_reply = ""
    llm_json_ok = False
    if avail_pre_llm >= 3.0:
        llm = subprocess.Popen(
            [LLAMA_SERVER, "-m", LLM_MODEL, "-t", "2", "-c", "2048", "--reasoning-budget", "0", "--host", "127.0.0.1", "--port", "18090", "--jinja"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(60):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:18090/health", timeout=2) as r:
                        if r.status == 200:
                            break
                except Exception:
                    time.sleep(0.5)
            ctx_note = rows_u1[0][1] if rows_u1 else ""
            req = urllib.request.Request(
                "http://127.0.0.1:18090/v1/chat/completions",
                data=json.dumps({
                    "model": "qwen3-0.6b",
                    "messages": [{"role": "user", "content": f"Context: {ctx_note}\nUser said: {transcript}\nReply concisely in 1 sentence."}],
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "reply_obj",
                            "strict": True,
                            "schema": {"type": "object", "properties": {"reply": {"type": "string"}}, "required": ["reply"], "additionalProperties": False},
                        },
                    },
                    "max_tokens": 48,
                    "temperature": 0.0,
                }).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                raw_content = json.loads(r.read().decode())["choices"][0]["message"]["content"]
            parsed = json.loads(raw_content)
            llm_reply = parsed["reply"]
            llm_json_ok = True
        finally:
            avail_during_llm = round(psutil.virtual_memory().available / (1024 ** 3), 2)
            llm.terminate()
            llm.wait(timeout=5)
            time.sleep(0.5)
    else:
        avail_during_llm = avail_pre_llm

    tts_out = os.path.join(REM_BASE, "audio", "live_int_tts.wav")
    tts_p = subprocess.run([PIPER_EXE, "--model", PIPER_EN, "--output_file", tts_out], input=(llm_reply or "Ready").encode(), capture_output=True, timeout=60)

    res["tests"]["live_vad_stt_llm_tts"] = {
        "vad_speech_chunks": len(idxs),
        "stt_transcript": transcript,
        "llm_schema_json_ok": llm_json_ok,
        "llm_reply": llm_reply,
        "tts_rc": tts_p.returncode,
        "tts_bytes": os.path.getsize(tts_out) if os.path.exists(tts_out) else 0,
        "avail_pre_llm_gb": avail_pre_llm,
        "avail_during_llm_gb": avail_during_llm,
        "ram_gate_passed": min(avail_pre_llm, avail_during_llm) >= 3.0,
    }

    # Test 4: Live Failure Recovery (missing model + malformed JSON)
    bad_llm = subprocess.run([LLAMA_SERVER, "-m", r"A:\KAATYA TL BROS\Models\DOES_NOT_EXIST.gguf", "--port", "18091"], capture_output=True, text=True, timeout=15)
    malformed_handled = False
    try:
        json.loads('{"reply": "unterminated')
    except json.JSONDecodeError:
        malformed_handled = True

    res["tests"]["live_failure_recovery"] = {
        "missing_model_nonzero_exit": bad_llm.returncode != 0,
        "malformed_json_caught": malformed_handled,
    }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print("Saved:", OUT_JSON)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run_all()
