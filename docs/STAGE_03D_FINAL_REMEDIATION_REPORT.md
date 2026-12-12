# STAGE 03D — FINAL REMEDIATION REPORT (LIVE VISION & BIOMETRIC VAULT)

**Status:** **PASS WITH EXPLICIT EXCEPTIONS** (Real-world multi-angle enrollment calibration requires consenting live users in Stage 04; 2D webcam lacks hardware anti-spoofing).  
**Evidence:** `_stage03d/benchmarks/vision_results.json`, `_stage03_remediation/results/stage03d_remediation.json`.

## 1. Remediation Tests & Measured Results
- **Real Photographic 2-Person & Low-Light Test (`opencv_lena_or_face1.jpg` + `opencv_messi.jpg`):**
  - `YuNet` detected `2/2` faces in normal light and `2/2` in `45%` low-light (`791.76 ms` total pipeline).
  - `SFace` cosine on resized/tilted/low-light faces dropped to `0.3435` (same) vs `0.3205` (diff), proving **enrollment must enforce well-lit front-facing crops + CLAHE normalization** and strict `>= 0.45` thresholds.
- **Biometric Vault (`test_biometric_vault.sqlite`):**
  - Verified Windows **DPAPI** (`CryptProtectData` / `CryptUnprotectData`), **AES-256-GCM** encryption, **key rotation (`v1 -> v2`)**, `PRAGMA secure_delete = ON`, and `PRAGMA wal_checkpoint(TRUNCATE)` after deletion (`0` remaining rows). **FIXED AND VERIFIED.**
- **Camera Recovery & Throughput:** `Lenovo EasyCamera` physical capture is `5.11 FPS` (`12.49 s` cold DirectShow open); invalid index `9` failed gracefully (`isOpened=False`). Adaptive `1–5 FPS` sampling matches hardware.
