# Evidence Directory Index

- `docs/` — 13 Stage 03A–03E final deliverables + historical `STAGE_03C_ARCHITECTURE_AND_PRD.md`, `STAGE_03E_VOICE_AND_PERSONALIZED_INTERACTION.md`, and `STAGE_03_DELIVERABLES_SHA256.txt`.
- `manifests/` — Copies of `STAGE_03_FINAL_REQUIREMENTS_TRACEABILITY.csv` and `STAGE_03_FINAL_MODEL_AND_DEPENDENCY_MANIFEST.csv`.
- `stage03b/benchmarks/` — `run_llm_suite.py`, `llm_results.json`, `run_embed_vision.py`, `embed_vision_results.json`, `run_combined_suite.py`, `combined_results.json`.
- `stage03b/tauri_probe/` — Minimal Tauri v2 (`2.13.0`) probe source (`Cargo.toml`, `build.rs`, `tauri.conf.json`, `src/main.rs`, `dist/index.html`).
- `stage03d/benchmarks/` — `run_vision_bench.py`, `vision_results.json`.
- `stage03e/benchmarks/` — `run_voice_bench_03e.py`, `stage03e_results.json`.
- `remediation/scripts/` — `retest_qwen3_nonthinking.py`, `remediate_vision.py`, `remediate_voice.py`, `test_cross_stage_integration.py`.
- `remediation/results/` — `qwen3_nonthinking.json`, `stage03d_remediation.json`, `stage03e_remediation.json`, `cross_stage_integration.json`.
- `TECHNICAL_AUDIT_Q_AND_A.md` — Reconciliation of all 10 audit questions.
- `REPO_SHA256_MANIFEST.txt` — SHA-256 checksums for all tracked files in this repository.
