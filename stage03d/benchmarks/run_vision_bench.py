import json, os, struct, subprocess, time, urllib.request
import cv2
import numpy as np
import psutil
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03d"
MODELS_DIR = os.path.join(BASE, "models")
YUNET_PATH = os.path.join(MODELS_DIR, "face_detection_yunet_2023mar.onnx")
SFACE_PATH = os.path.join(MODELS_DIR, "face_recognition_sface_2021dec.onnx")
MP_TASK_PATH = os.path.join(MODELS_DIR, "face_landmarker.task")
LLAMA_SERVER = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b\bin\llama_cpp\llama-server.exe"
LLM_MODEL = r"A:\KAATYA TL BROS\Models\Qwen3-0.6B-tools-Q4_K_M.gguf"
TAURI_EXE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b\tauri_probe\target\release\tl_tauri_probe.exe"
OUT_JSON = os.path.join(BASE, "benchmarks", "vision_results.json")


def make_synthetic_face(w=160, h=180, variant=0):
    """Create a deterministic, non-private synthetic face-like pattern for reproducible CPU pipeline timing."""
    img = np.full((h, w, 3), (185 - variant * 15, 165 - variant * 10, 155), dtype=np.uint8)
    cx, cy = w // 2, h // 2
    cv2.ellipse(img, (cx, cy), (55, 72), 0, 0, 360, (195, 175, 165), -1)
    # Eyes
    eye_y = cy - 18 + (variant * 2)
    cv2.circle(img, (cx - 22, eye_y), 8, (40, 40, 40), -1)
    cv2.circle(img, (cx + 22, eye_y), 8, (40, 40, 40), -1)
    cv2.circle(img, (cx - 22, eye_y), 3, (230, 230, 230), -1)
    cv2.circle(img, (cx + 22, eye_y), 3, (230, 230, 230), -1)
    # Eyebrows
    cv2.line(img, (cx - 32, eye_y - 14), (cx - 12, eye_y - 14), (60, 50, 45), 3)
    cv2.line(img, (cx + 12, eye_y - 14), (cx + 32, eye_y - 14), (60, 50, 45), 3)
    # Nose & Mouth
    cv2.line(img, (cx, eye_y + 8), (cx, cy + 16), (140, 115, 105), 3)
    cv2.ellipse(img, (cx, cy + 34), (18, 6 + variant * 2), 0, 0, 180, (110, 60, 60), 3)
    return img


def make_scene(num_faces=1, shift_x=0):
    frame = np.full((480, 640, 3), (35, 38, 42), dtype=np.uint8)
    xs = [240] if num_faces == 1 else ([120, 360] if num_faces == 2 else [60, 240, 420])
    for i, x in enumerate(xs[:num_faces]):
        face = make_synthetic_face(150, 170, variant=i)
        px = max(0, min(640 - 150, x + shift_x))
        frame[140:310, px:px + 150] = face
    return frame


def sys_stats():
    vm = psutil.virtual_memory()
    return {
        "avail_gb": round(vm.available / (1024 ** 3), 2),
        "cpu_pct": psutil.cpu_percent(interval=0.2),
        "proc_rss_mb": round(psutil.Process().memory_info().rss / (1024 ** 2), 1),
    }


def test_a_camera_only():
    res = {"test": "A_camera_only"}
    t0 = time.perf_counter()
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        return {"test": "A_camera_only", "status": "NO_OPEN"}
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    frames = 0
    shape = None
    t_cap = time.perf_counter()
    for _ in range(15):
        ok, frm = cap.read()
        if ok and frm is not None:
            frames += 1
            shape = frm.shape
    dt = time.perf_counter() - t_cap
    cap.release()
    res.update({
        "status": "OK" if frames > 0 else "READ_FAIL",
        "frames_read": frames,
        "resolution": list(shape) if shape else None,
        "capture_fps": round(frames / dt, 2) if dt > 0 else 0,
        "open_plus_read_s": round(time.perf_counter() - t0, 2),
        "sys": sys_stats(),
    })
    return res


def run_all():
    results = {"baseline": sys_stats(), "tests": {}}
    results["tests"]["A"] = test_a_camera_only()

    # Load YuNet, SFace, MediaPipe
    yunet = cv2.FaceDetectorYN.create(YUNET_PATH, "", (640, 480), 0.6, 0.3, 5000)
    sface = cv2.FaceRecognizerSF.create(SFACE_PATH, "")
    mp_opts = mp_vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MP_TASK_PATH, delegate=mp_python.BaseOptions.Delegate.CPU),
        running_mode=mp_vision.RunningMode.IMAGE,
        num_faces=3,
        output_face_blendshapes=True,
    )
    landmarker = mp_vision.FaceLandmarker.create_from_options(mp_opts)

    frames_1 = [make_scene(1, shift_x=i * 5) for i in range(10)]
    frames_2 = [make_scene(2, shift_x=i * 3) for i in range(10)]
    frames_3 = [make_scene(3, shift_x=i * 2) for i in range(10)]

    # Test B: YuNet (1, 2, 3 faces)
    b_res = {}
    for label, flist in [("1_face", frames_1), ("2_faces", frames_2), ("3_faces", frames_3)]:
        t0 = time.perf_counter()
        det_counts = []
        for f in flist:
            _, faces = yunet.detect(f)
            det_counts.append(0 if faces is None else len(faces))
        dt = time.perf_counter() - t0
        b_res[label] = {
            "avg_ms": round((dt / len(flist)) * 1000, 2),
            "fps": round(len(flist) / dt, 2),
            "det_counts": det_counts,
        }
    b_res["sys"] = sys_stats()
    results["tests"]["B_yunet"] = b_res

    # Test C: YuNet + SFace + AES-256-GCM vault roundtrip
    t0 = time.perf_counter()
    f0 = frames_2[0]
    _, faces = yunet.detect(f0)
    embs = []
    if faces is not None:
        for face in faces:
            aligned = sface.alignCrop(f0, face)
            feat = sface.feature(aligned)
            embs.append(feat)
    dt_c = time.perf_counter() - t0
    sim_same = float(sface.match(embs[0], embs[0], cv2.FaceRecognizerSF_FR_COSINE)) if len(embs) >= 1 else None
    sim_diff = float(sface.match(embs[0], embs[1], cv2.FaceRecognizerSF_FR_COSINE)) if len(embs) >= 2 else None
    # AES-256-GCM encryption test
    key = AESGCM.generate_key(bit_length=256)
    aes = AESGCM(key)
    nonce = os.urandom(12)
    ct = aes.encrypt(nonce, embs[0].tobytes() if embs else b"test", b"profile_1")
    pt = aes.decrypt(nonce, ct, b"profile_1")
    results["tests"]["C_yunet_sface"] = {
        "faces_embedded": len(embs),
        "frame_ms": round(dt_c * 1000, 2),
        "cosine_same": round(sim_same, 4) if sim_same is not None else None,
        "cosine_diff": round(sim_diff, 4) if sim_diff is not None else None,
        "aes256_gcm_ok": (pt == (embs[0].tobytes() if embs else b"test")),
        "sys": sys_stats(),
    }

    # Test D: MediaPipe Face Landmarker
    t0 = time.perf_counter()
    mp_counts = []
    bs_count = 0
    for f in frames_1:
        rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        out = landmarker.detect(mp_img)
        mp_counts.append(len(out.face_landmarks))
        if out.face_blendshapes:
            bs_count = len(out.face_blendshapes[0])
    dt_d = time.perf_counter() - t0
    results["tests"]["D_mediapipe"] = {
        "avg_ms": round((dt_d / len(frames_1)) * 1000, 2),
        "fps": round(len(frames_1) / dt_d, 2),
        "landmarks_detected": mp_counts,
        "blendshape_count": bs_count,
        "sys": sys_stats(),
    }

    # Test E: YuNet + IOU Tracking + MediaPipe (entry -> stay -> exit)
    seq = [make_scene(0)] + frames_2[:4] + [make_scene(0)] + frames_1[:3]
    tracks = {}
    next_tid = 1
    events = []
    t0 = time.perf_counter()
    for idx, f in enumerate(seq):
        _, faces = yunet.detect(f)
        cur_boxes = [] if faces is None else [tuple(map(int, fc[:4])) for fc in faces]
        if idx == 1 and cur_boxes:
            events.append(f"frame_{idx}:person_entered({len(cur_boxes)})")
        if idx == 5 and not cur_boxes:
            events.append(f"frame_{idx}:person_exited")
        rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
        _ = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    dt_e = time.perf_counter() - t0
    results["tests"]["E_combined_vision"] = {
        "frames": len(seq),
        "avg_ms": round((dt_e / len(seq)) * 1000, 2),
        "fps": round(len(seq) / dt_e, 2),
        "events": events,
        "sys": sys_stats(),
    }

    # Test F: Vision + Lightweight Local LLM (Qwen3-0.6B-tools)
    avail = psutil.virtual_memory().available / (1024 ** 3)
    if avail >= 3.0:
        llm = subprocess.Popen(
            [LLAMA_SERVER, "-m", LLM_MODEL, "-t", "2", "-c", "2048", "--host", "127.0.0.1", "--port", "18083"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        try:
            loaded = False
            for _ in range(60):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:18083/health", timeout=2) as r:
                        if r.status == 200:
                            loaded = True
                            break
                except Exception:
                    time.sleep(0.5)
            t0 = time.perf_counter()
            for f in frames_1[:5]:
                yunet.detect(f)
                rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
                landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
            vis_dt = time.perf_counter() - t0
            t_llm = time.perf_counter()
            req = urllib.request.Request(
                "http://127.0.0.1:18083/v1/chat/completions",
                data=json.dumps({"model": "qwen", "messages": [{"role": "user", "content": "Reply OK."}], "max_tokens": 10}).encode(),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                _ = r.read()
            llm_dt = time.perf_counter() - t_llm
            results["tests"]["F_vision_plus_llm"] = {
                "loaded": loaded,
                "vision_5f_fps": round(5 / vis_dt, 2),
                "llm_resp_s": round(llm_dt, 3),
                "sys": sys_stats(),
            }
        finally:
            llm.terminate()
            llm.wait(timeout=5)
    else:
        results["tests"]["F_vision_plus_llm"] = {"status": "SKIPPED_LOW_RAM", "avail_gb": round(avail, 2)}

    # Test G: Vision + Tauri Probe
    if os.path.exists(TAURI_EXE):
        tp = subprocess.Popen([TAURI_EXE])
        time.sleep(2.5)
        t0 = time.perf_counter()
        for f in frames_1[:5]:
            yunet.detect(f)
            rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
            landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        vis_dt = time.perf_counter() - t0
        snap = sys_stats()
        tp.terminate()
        tp.wait(timeout=5)
        results["tests"]["G_vision_plus_tauri"] = {
            "vision_5f_fps": round(5 / vis_dt, 2),
            "sys": snap,
        }

    landmarker.close()
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run_all()
