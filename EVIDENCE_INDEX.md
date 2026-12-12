# STAGE 03A–03E COMPLETE EVIDENCE INDEX

1. **Root:** `.gitignore`, `README.md`, `EVIDENCE_INDEX.md`, `TECHNICAL_AUDIT_Q_AND_A.md`, `REPO_SHA256_MANIFEST.txt`
2. **Docs (`docs/`):**
   - `STAGE_03A_FINAL_REMEDIATION_REPORT.md`
   - `STAGE_03B_FINAL_REMEDIATION_REPORT.md`
   - `STAGE_03C_FINAL_REMEDIATION_REPORT.md`
   - `STAGE_03C_ARCHITECTURE_AND_PRD.md`
   - `STAGE_03D_FINAL_REMEDIATION_REPORT.md`
   - `STAGE_03E_FINAL_REMEDIATION_REPORT.md`
   - `STAGE_03E_VOICE_AND_PERSONALIZED_INTERACTION.md`
   - `STAGE_03_CROSS_STAGE_INTEGRATION_READINESS.md`
   - `STAGE_03_FINAL_SECURITY_AND_PRIVACY_AUDIT.md`
   - `STAGE_03_FINAL_DEVILS_ADVOCATE_AUDIT.md`
   - `STAGE_03_FINAL_CLOSURE_REPORT.md`
   - `STAGE_03_FINAL_TEST_EVIDENCE_INDEX.md`
   - `STAGE_03_DOCUMENTATION_INDEX.md`
   - `STAGE_03_FINAL_REQUIREMENTS_TRACEABILITY.csv`
   - `STAGE_03_FINAL_MODEL_AND_DEPENDENCY_MANIFEST.csv`
   - `STAGE_03_DELIVERABLES_SHA256.txt`
3. **Manifests (`manifests/`):**
   - `STAGE_03_FINAL_REQUIREMENTS_TRACEABILITY.csv`
   - `STAGE_03_FINAL_MODEL_AND_DEPENDENCY_MANIFEST.csv`
4. **Fresh v2 Remediation Scripts & Results (`remediation/`):**
   - `scripts/run_voice_remediation_v2.py` -> `results/stage03e_remediation_v2.json`
   - `scripts/run_vision_remediation_v2.py` -> `results/stage03d_remediation_v2.json`
   - `scripts/run_model_remediation_v2.py` -> `results/stage03b_model_remediation_v2.json`
   - `scripts/run_live_integration_v2.py` -> `results/live_integration_v2.json`
5. **Historical Scripts & Results (Preserved):**
   - `remediation/scripts/{retest_qwen3_nonthinking.py, remediate_vision.py, remediate_voice.py, test_cross_stage_integration.py}`
   - `remediation/results/{qwen3_nonthinking.json, stage03d_remediation.json, stage03e_remediation.json, cross_stage_integration.json}`
   - `stage03b/`, `stage03d/`, `stage03e/` benchmarks & `tauri_probe` source
