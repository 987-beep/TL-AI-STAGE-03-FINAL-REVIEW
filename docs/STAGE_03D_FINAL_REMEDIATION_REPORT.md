# STAGE 03D — FINAL REMEDIATION REPORT (LIVE VISION & BIOMETRIC VAULT)

**Status:** PASS WITH EXPLICIT EXCEPTIONS  
**Fresh Execution Evidence:** `remediation/scripts/run_vision_remediation_v2.py` -> `remediation/results/stage03d_remediation_v2.json`  
**Historical Baseline Evidence:** `stage03d/benchmarks/vision_results.json`

## 1. MediaPipe Root-Cause Diagnosis & Fix (`stage03d_remediation_v2.json`)
- **Prior Defect:** MediaPipe `FaceLandmarker` returned `0` faces on the `640x320` 2-person composite (`comp_2`).
- **Root Cause Verified:** BlazeFace short-range detector in MediaPipe missed small/downscaled faces in `640x320` (`0` faces at `conf=0.5`, `1` face at `conf=0.25`; full-res `opencv_messi.jpg` also returned `0` faces directly).
- **Fix Implemented & Verified:** Run `YuNet` (`face_detection_yunet_2023mar.onnx`) first, crop each detected face with `45%` margin, upscale to `>= 256x256` RGB, then run `MediaPipe FaceLandmarker`:
  - `face_idx 0`: `1` face detected, `478` landmarks, top blendshapes extracted in `23.29 ms`.
  - `face_idx 1`: `1` face detected, `478` landmarks, top blendshapes extracted in `26.66 ms`.

## 2. YuNet + SFace Detection & Recognition Findings
- **2-Person Composite (`640x320`):** `YuNet` detected `2/2` faces in normal light and `2/2` faces in `0.45x` synthetic low-light (`217.57 ms` total for YuNet + SFace).
- **Important Empirical Limitation (SFace Under Low-Light / Small Faces):**
  - On the `640x320` composite (`0.45x` darkened): `same_p1_normal_vs_lowlight_cosine = 0.3435`, `same_p2_normal_vs_lowlight_cosine = 0.175`, `diff_p1_vs_p2_cosine = 0.3205`.
  - On single `320x320` aligned face (`live_integration_v2.json`): `enrolled_match_cosine = 0.9263` vs `unknown_cosine = 0.3209`.
  - **Exception / Blocked Item:** Real-world multi-user, multi-lighting, multi-angle recognition thresholds are **BLOCKED / UNVALIDATED** until evaluated on a consented target-webcam dataset. 2D `YuNet/SFace` has **NO anti-spoofing/liveness detection** (photo/screen spoofs are not blocked).

## 3. Biometric Vault & Error Recovery (`stage03d_remediation_v2.json`)
- **DPAPI + AES-256-GCM:** `dpapi_roundtrip_ok: true`, `aes_gcm_tamper_rejected: true` (`InvalidTag` raised on 1-bit ciphertext flip).
- **Key Rotation (`v1 -> v2`):** `key_rotation_v1_to_v2_ok: true`, `old_key_rejected_after_rotation: true`.
- **Consent Revocation & Deletion:** `DELETE` + `PRAGMA secure_delete = ON` + `PRAGMA wal_checkpoint(TRUNCATE)` -> `0` rows remaining. (Residual OS/disk-level backup copies remain outside SQLite's control and are documented in the Security Audit.)
- **Camera Error Recovery:** `cv2.VideoCapture(99)` returned `isOpened() == False` and exited gracefully without crashing.
