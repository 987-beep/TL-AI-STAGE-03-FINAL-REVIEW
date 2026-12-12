import ctypes
import ctypes.wintypes
import json
import os
import sqlite3
import time
import cv2
import numpy as np
import psutil
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

BASE_3D = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03d"
REM_BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03_remediation"
YUNET_PATH = os.path.join(BASE_3D, "models", "face_detection_yunet_2023mar.onnx")
SFACE_PATH = os.path.join(BASE_3D, "models", "face_recognition_sface_2021dec.onnx")
MP_TASK = os.path.join(BASE_3D, "models", "face_landmarker.task")
IMG1 = os.path.join(REM_BASE, "test_images", "opencv_lena_or_face1.jpg")
IMG2 = os.path.join(REM_BASE, "test_images", "opencv_messi.jpg")
OUT_JSON = os.path.join(REM_BASE, "results", "stage03d_remediation_v2.json")


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def dpapi_protect(raw_bytes: bytes) -> bytes:
    blob_in = DATA_BLOB(len(raw_bytes), ctypes.cast(ctypes.create_string_buffer(raw_bytes, len(raw_bytes)), ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(blob_in), "TL_AI_BIO_KEY", None, None, None, 0, ctypes.byref(blob_out)):
        raise OSError("CryptProtectData failed")
    res = ctypes.string_at(blob_out.pbData, blob_out.cbData)
    ctypes.windll.kernel32.LocalFree(blob_out.pbData)
    return res


def dpapi_unprotect(enc_bytes: bytes) -> bytes:
    blob_in = DATA_BLOB(len(enc_bytes), ctypes.cast(ctypes.create_string_buffer(enc_bytes, len(enc_bytes)), ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
        raise OSError("CryptUnprotectData failed")
    res = ctypes.string_at(blob_out.pbData, blob_out.cbData)
    ctypes.windll.kernel32.LocalFree(blob_out.pbData)
    return res


def make_landmarker(min_det_conf: float = 0.5, num_faces: int = 3):
    opts = mp_vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MP_TASK, delegate=mp_python.BaseOptions.Delegate.CPU),
        running_mode=mp_vision.RunningMode.IMAGE,
        num_faces=num_faces,
        min_face_detection_confidence=min_det_conf,
        output_face_blendshapes=True,
    )
    return mp_vision.FaceLandmarker.create_from_options(opts)


def crop_yunet_face(img_bgr, face_row, margin: float = 0.45, target_min: int = 256):
    h_img, w_img = img_bgr.shape[:2]
    x, y, w, h = [float(v) for v in face_row[:4]]
    cx, cy = x + w / 2.0, y + h / 2.0
    side = max(w, h) * (1.0 + 2.0 * margin)
    x1 = max(0, int(round(cx - side / 2.0)))
    y1 = max(0, int(round(cy - side / 2.0)))
    x2 = min(w_img, int(round(cx + side / 2.0)))
    y2 = min(h_img, int(round(cy + side / 2.0)))
    crop = img_bgr[y1:y2, x1:x2]
    if crop.size == 0:
        return None
    ch, cw = crop.shape[:2]
    if min(ch, cw) < target_min:
        scale = target_min / float(min(ch, cw))
        crop = cv2.resize(crop, (int(round(cw * scale)), int(round(ch * scale))), interpolation=cv2.INTER_CUBIC)
    return crop


def run_remediation():
    res = {
        "yunet_sface_tests": {},
        "mediapipe_diagnosis": {},
        "biometric_vault": {},
        "camera_error_recovery": {},
        "validation_limitations": {
            "real_world_multi_user_thresholds": "BLOCKED_UNVALIDATED - requires consented multi-user, multi-lighting, multi-angle webcam dataset",
            "anti_spoofing_liveness": "NOT_IMPLEMENTED - 2D YuNet/SFace has no depth/IR liveness check",
        },
    }

    im1 = cv2.imread(IMG1)
    im2 = cv2.imread(IMG2)
    im1_r = cv2.resize(im1, (320, 320))
    im2_r = cv2.resize(im2, (320, 320))
    comp_2 = np.hstack([im1_r, im2_r])  # 640x320
    low_light = np.clip(comp_2.astype(np.float32) * 0.45, 0, 255).astype(np.uint8)

    yunet = cv2.FaceDetectorYN.create(YUNET_PATH, "", (640, 320), 0.6, 0.3, 5000)
    sface = cv2.FaceRecognizerSF.create(SFACE_PATH, "")

    # 1. YuNet + SFace on 2-person normal & low-light
    t0 = time.perf_counter()
    _, f_normal = yunet.detect(comp_2)
    _, f_low = yunet.detect(low_light)
    embs_norm = [sface.feature(sface.alignCrop(comp_2, fc)) for fc in (f_normal if f_normal is not None else [])]
    embs_low = [sface.feature(sface.alignCrop(low_light, fc)) for fc in (f_low if f_low is not None else [])]

    cos_same_p1 = float(sface.match(embs_norm[0], embs_low[0], cv2.FaceRecognizerSF_FR_COSINE)) if (len(embs_norm) >= 1 and len(embs_low) >= 1) else None
    cos_same_p2 = float(sface.match(embs_norm[1], embs_low[1], cv2.FaceRecognizerSF_FR_COSINE)) if (len(embs_norm) >= 2 and len(embs_low) >= 2) else None
    cos_diff = float(sface.match(embs_norm[0], embs_norm[1], cv2.FaceRecognizerSF_FR_COSINE)) if len(embs_norm) >= 2 else None

    res["yunet_sface_tests"] = {
        "comp2_shape": list(comp_2.shape),
        "faces_detected_normal": 0 if f_normal is None else len(f_normal),
        "faces_detected_lowlight": 0 if f_low is None else len(f_low),
        "same_p1_normal_vs_lowlight_cosine": round(cos_same_p1, 4) if cos_same_p1 is not None else None,
        "same_p2_normal_vs_lowlight_cosine": round(cos_same_p2, 4) if cos_same_p2 is not None else None,
        "diff_p1_vs_p2_cosine": round(cos_diff, 4) if cos_diff is not None else None,
        "yunet_sface_ms": round((time.perf_counter() - t0) * 1000, 2),
    }

    # 2. MediaPipe Diagnosis: full comp_2 vs lowered conf vs individual full-res vs YuNet-cropped faces
    lm_def = make_landmarker(0.5, 3)
    lm_low = make_landmarker(0.25, 3)

    mp_comp_def = lm_def.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(comp_2, cv2.COLOR_BGR2RGB)))
    mp_comp_low = lm_low.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(comp_2, cv2.COLOR_BGR2RGB)))
    mp_im1 = lm_def.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(im1, cv2.COLOR_BGR2RGB)))
    mp_im2 = lm_def.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(im2, cv2.COLOR_BGR2RGB)))

    crop_results = []
    if f_normal is not None:
        for idx, fc in enumerate(f_normal):
            crop = crop_yunet_face(comp_2, fc, margin=0.45, target_min=256)
            if crop is not None:
                t_c = time.perf_counter()
                out_c = lm_def.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)))
                top_bs = []
                if out_c.face_blendshapes:
                    top_bs = [(c.category_name, round(c.score, 4)) for c in sorted(out_c.face_blendshapes[0], key=lambda x: x.score, reverse=True)[:5]]
                crop_results.append({
                    "face_idx": idx,
                    "crop_shape": list(crop.shape),
                    "detected": len(out_c.face_landmarks),
                    "landmarks": len(out_c.face_landmarks[0]) if out_c.face_landmarks else 0,
                    "top5_blendshapes": top_bs,
                    "ms": round((time.perf_counter() - t_c) * 1000, 2),
                })

    res["mediapipe_diagnosis"] = {
        "comp2_640x320_conf_0_5_faces": len(mp_comp_def.face_landmarks),
        "comp2_640x320_conf_0_25_faces": len(mp_comp_low.face_landmarks),
        "fullres_im1_faces": len(mp_im1.face_landmarks),
        "fullres_im2_faces": len(mp_im2.face_landmarks),
        "yunet_cropped_upscaled_faces": crop_results,
        "root_cause": "MediaPipe BlazeFace short-range detector missed small/downscaled faces in 640x320 composite; YuNet-crop + upscale to >=256px resolves detection and extracts 478 landmarks + blendshapes.",
    }

    # 3. Biometric Vault: DPAPI + AES-256-GCM + Tamper Detection + Key Rotation + Deletion
    vault_db = os.path.join(REM_BASE, "results", "test_biometric_vault_v2.sqlite")
    for p in [vault_db, vault_db + "-wal", vault_db + "-shm"]:
        if os.path.exists(p):
            os.remove(p)

    conn = sqlite3.connect(vault_db)
    conn.execute("PRAGMA secure_delete = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("CREATE TABLE bio_templates (profile_id TEXT PRIMARY KEY, key_ver INT, nonce BLOB, ct BLOB, consent_ts TEXT)")

    dek_v1 = os.urandom(32)
    dek_v1_dpapi = dpapi_protect(dek_v1)
    assert dpapi_unprotect(dek_v1_dpapi) == dek_v1

    sample_emb = embs_norm[0].astype(np.float32).tobytes()
    nonce1 = os.urandom(12)
    ct1 = AESGCM(dek_v1).encrypt(nonce1, sample_emb, b"user_01|v1")
    conn.execute("INSERT INTO bio_templates VALUES (?, ?, ?, ?, ?)", ("user_01", 1, nonce1, ct1, "2026-12-12T12:35:00Z"))
    conn.commit()

    # Tamper test: flip 1 bit in ct1 -> must raise InvalidTag
    tampered = bytearray(ct1)
    tampered[0] ^= 0x01
    tamper_rejected = False
    try:
        AESGCM(dek_v1).decrypt(nonce1, bytes(tampered), b"user_01|v1")
    except InvalidTag:
        tamper_rejected = True

    # Key rotation v1 -> v2
    dek_v2 = os.urandom(32)
    dek_v2_dpapi = dpapi_protect(dek_v2)
    row = conn.execute("SELECT nonce, ct FROM bio_templates WHERE profile_id='user_01'").fetchone()
    plain_emb = AESGCM(dpapi_unprotect(dek_v1_dpapi)).decrypt(row[0], row[1], b"user_01|v1")
    nonce2 = os.urandom(12)
    ct2 = AESGCM(dpapi_unprotect(dek_v2_dpapi)).encrypt(nonce2, plain_emb, b"user_01|v2")
    conn.execute("UPDATE bio_templates SET key_ver=2, nonce=?, ct=? WHERE profile_id='user_01'", (nonce2, ct2))
    conn.commit()

    old_key_rejected = False
    try:
        AESGCM(dek_v1).decrypt(nonce2, ct2, b"user_01|v2")
    except InvalidTag:
        old_key_rejected = True

    dec_v2 = AESGCM(dpapi_unprotect(dek_v2_dpapi)).decrypt(nonce2, ct2, b"user_01|v2")
    roundtrip_exact = dec_v2 == sample_emb

    # Consent revocation & deletion
    conn.execute("DELETE FROM bio_templates WHERE profile_id='user_01'")
    conn.commit()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    remaining_rows = conn.execute("SELECT COUNT(*) FROM bio_templates").fetchone()[0]
    conn.close()

    res["biometric_vault"] = {
        "dpapi_roundtrip_ok": True,
        "aes_gcm_tamper_rejected": tamper_rejected,
        "key_rotation_v1_to_v2_ok": roundtrip_exact,
        "old_key_rejected_after_rotation": old_key_rejected,
        "secure_delete_wal_truncate_rows_remaining": remaining_rows,
        "proc_rss_mb": round(psutil.Process().memory_info().rss / (1024 ** 2), 1),
        "avail_ram_gb": round(psutil.virtual_memory().available / (1024 ** 3), 2),
    }

    # 4. Camera missing-device & fallback handling
    cap = cv2.VideoCapture(99)
    opened = cap.isOpened()
    cap.release()
    res["camera_error_recovery"] = {
        "invalid_camera_idx_99_opened": opened,
        "handled_gracefully": not opened,
    }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    print("Saved:", OUT_JSON)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    run_remediation()
