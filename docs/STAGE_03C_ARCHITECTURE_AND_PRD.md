# TL AI SYSTEM — STAGE 03C: FINAL ARCHITECTURE, MULTIMODAL INTELLIGENCE & PRODUCT REQUIREMENTS

**Parent Project:** KAATYA TL BROS | **Software:** TL AI SYSTEM | **Display Name:** TL AI  
**Target Baseline (Measured Stage 03B):** Windows 10 Home 22H2 (Build 19045.7548), Intel Core i3-6100T (2C/4T, 3.20 GHz), 15.88 GB RAM, Intel HD Graphics 530 (no dGPU), Drive `A:` (122.74 GB free).  
**External Research Access Date:** `2026-12-12`.

---

## 1. Final System Architecture & Subsystem Diagram

TL AI is a **local-first, zero-spend-first, unified hybrid AI platform** coordinated by a single **Central Main AI Brain** rather than disconnected bots.

```mermaid
flowchart TB
    UI["Tauri v2 + React Command Centre & Cat Companion<br/>(Live Cam View, Mic/Cam Kill Switches, User Profiles, Tasks, Spend/Quota)"]
    IPC["Authenticated Localhost IPC (127.0.0.1 + Per-Launch Bearer Token)"]
    SCHED["Central Resource Scheduler & Process Watchdog<br/>(>=3.0 GB Free RAM Gate, -t 3 CPU Cap, Priority Queue P0..P5)"]

    subgraph CORE["Python 3.14.7 Control Plane (FastAPI + PydanticAI)"]
        BRAIN["Central Main AI Brain & Leader<br/>(Confidence Fusion, Context, Routing, Verification)"]
        ROUTER["Zero-Spend Model Router<br/>(Free Online -> Local GGUF -> Opt-In Paid)"]
        AGENTS["Specialist Agents (Coder, Research, Operator, Comms)<br/>+ Ephemeral Dynamic Sub-Agents"]
        PERM["4-Tier Permission Engine + Emergency Stop Kill Switch"]
    end

    subgraph PERCEPTION["Isolated Perception & Voice Workers (Stage 03D / 03E)"]
        CAM["Vision Worker (CPU)<br/>OpenCV YuNet + SFace + MediaPipe Blendshapes + ByteTrack/IOU"]
        VOICE["Voice Worker (CPU)<br/>Silero VAD + whisper.cpp + WeSpeaker ONNX + Kokoro 82M / Piper EN"]
    end

    subgraph DATA["Separated Local Storage (Stage 03F)"]
        MEM["tl_ai_memory.sqlite<br/>(Profiles, Per-User History, Tasks, sqlite-vec + FTS5)"]
        BIO["biometric_vault.sqlite (AES-256-GCM + DPAPI Key)<br/>(Face Embeddings, Voiceprints, Consent Records)"]
    end

    LLM["llama-server (CPU -t 3, Single Active Model)<br/>Qwen3-0.6B-tools / Qwen2.5-1.5B / Qwen3-Emb / Qwen2.5-VL"]
    CLOUD["Free Online APIs (Gemini Free, Groq, OpenRouter :free, Cloudflare, Mistral)<br/>+ Optional Paid APIs (Disabled by Default)"]
    AUTO["Automation & Integrations<br/>Playwright (msedge) | pywinauto | Telegram | Google Workspace | Meta/WA"]

    UI <--> IPC <--> BRAIN
    BRAIN --> SCHED
    SCHED --> LLM
    SCHED --> CAM
    SCHED --> VOICE
    BRAIN <--> ROUTER
    ROUTER <--> LLM
    ROUTER <--> CLOUD
    BRAIN <--> AGENTS --> PERM --> AUTO
    CAM --> BRAIN
    VOICE --> BRAIN
    BRAIN <--> MEM
    CAM <--> BIO
    VOICE <--> BIO
```

---

## 2. Main Command Centre Requirements

- **Live Vision & Hardware Controls:** Optional live camera feed, optional background vision mode, **persistent visible Cam/Mic LED indicators**, and **one-click / global-hotkey instant shutdown** for camera, microphone, and automation workers.
- **Multi-Person & Profile Awareness:** Bounding boxes/tracking labels for recognized users vs. `"Unknown Visitor"` (never auto-enrolled), active user profile switcher, and user-specific notifications.
- **Conversation, Companion & Tasks:** Synchronized animated **Cat Desktop Companion** (`idle`, `listening`, `thinking`, `speaking`, `acting`, `alert`), per-user conversation history, live task/agent status, and model/quota/cost telemetry (`[Provider | Model | FREE/PAID | Quota | Est. $0.00]`).
- **Design Inspiration:** Clean operational layout inspired by **OpenClaw** (Vite modular panels) and **Dexter** (structured task/copilot workflows) — original TL AI design, no generic sci-fi HUD clutter.
- **Resilience:** UI remains responsive even if `llama-server`, vision, or voice workers crash (subprocess isolation + watchdog).

---

## 3. Central Main AI Brain

Receives structured inputs: user text, `whisper.cpp` transcripts, `WeSpeaker` speaker-ID estimates (with confidence score), `YuNet+SFace` face-ID estimates (with confidence score), `MediaPipe` expression blendshape estimates, camera entry/exit events, conversation context, approved memories, task history, and agent results.
- **Confidence Fusion Rule:** Uncertain face matches, voice matches, or expression estimates are **never** treated as confirmed facts. Low-confidence identities trigger polite disambiguation or `"Guest/Unknown"` isolation.
- **Delegation Split:** Perception models (`YuNet/SFace`, `MediaPipe`, `WeSpeaker`, `Silero VAD`, `whisper.cpp`) extract structured signals; the **Central LLM** (`qwen2.5-1.5b-instruct` locally or Free Online LLM) fuses context, selects tools, and generates responses.

---

## 4. Stage 03D — Live Vision & Multi-Person Intelligence Specification

- **Candidate Stack (CPU-Safe & Commercially Permissive):**
  - **Detection & Recognition:** **OpenCV YuNet + SFace** (`Apache 2.0 / OpenCV License`, ONNX CPU; ~30–50 ms/face). *InsightFace pre-trained weights rejected due to non-commercial dataset restrictions.*
  - **Landmarks & Expressions:** **MediaPipe Face Landmarker** (`Apache 2.0`, official Python 3.14 support, CPU delegate, 52 blendshapes) for cautious reaction estimates (`smile`, `browInnerUp`, `jawOpen`) — never psychological diagnosis.
  - **Multi-Person Tracking:** Lightweight IOU/centroid tracker across sampled frames; **adaptive frame sampling** (e.g., 1–2 FPS idle motion check, 5 FPS active tracking, on-demand `Qwen2.5-VL-3B` scene analysis only when idle LLM unloaded).
- **Identity, Arrival/Departure & Photography Rules:**
  - Consent-based enrollment (explicit opt-in, duplicate check, user correction, instant profile deletion).
  - Unknown visitors are **never** auto-enrolled; visitor photos (if enabled by user) are stored separately from enrolled biometric templates with configurable retention/auto-purge.
  - Configurable monitored zone + cooldown window to prevent duplicate arrival/departure notifications.

---

## 5. Stage 03E — Natural Voice & Personalized Interaction Specification

- **Listening & Barge-In:** `sounddevice` + **Silero VAD** (`MIT`, ONNX) + **`whisper.cpp`** (`ggml-tiny`/`base` locally at `~187 MB` RSS; `Groq whisper-large-v3` free tier for higher-accuracy Hindi/Hinglish when online). Instant TTS cancellation on VAD speech onset.
- **Speaker Recognition:** **WeSpeaker ECAPA-TDNN / ResNet via ONNX Runtime** (`Apache 2.0` + `MIT`; verify `CC-BY-4.0` attribution on VoxCeleb weights) — separate from ASR, with strict confidence thresholds and correction support.
- **Natural Speaking (English, Hindi, Hinglish):**
  - **Primary Local TTS Candidate:** **Kokoro TTS (82M ONNX)** (`Apache 2.0` code & weights, supports English + Hindi) + **Hinglish Text Normalizer** (transliterates Romanized Hindi tokens before synthesis).
  - **Fallback:** **Piper EN** (`en_US-lessac-medium.onnx`, `RTF 0.28–0.30` verified in Stage 03B). *Note: `piper.exe 2023.11.14-2` Hindi crashed (`0xC0000409`); `piper1-gpl` is GPLv3 (avoided for core); `edge-tts` is non-commercial/unofficial (avoided).*
- **Emotional Speech & Personality:** Friendly, intelligent bro-like default tone adapted per-user using cautious context + text + voice/face cues (never diagnosing psychological states).

---

## 6. Stage 03F — Unified Identity, Memory & Multimodal Integration Specification

- **Isolated Multi-User Profiles:** Each enrolled user has a `user_id`, preferences, approved memories, conversation history, and task history (`pending`, `completed`, `failed`) in `tl_ai_memory.sqlite` (`SQLite + sqlite-vec + FTS5`).
- **Biometric Separation:** Face embeddings (`SFace`) and voiceprints (`WeSpeaker`) live exclusively in `biometric_vault.sqlite` with AES-256-GCM encryption (key wrapped by Windows DPAPI/Credential Manager).
- **Conflict Resolution (Face vs. Voice):**
  - If Face & Voice agree above high threshold → attribute interaction to `user_id`.
  - If Face & Voice disagree or confidence is medium/low → treat as `Unverified / Multi-Person`, ask for confirmation before accessing private memories/tasks, and never leak another user's private history.
- **Authorized Cross-User Queries:** Queries like *"What did Rahul ask you to do yesterday?"* succeed **only** if the active verified user has explicit permission to view Rahul's shared/delegated tasks.

---

## 7. Security, Privacy & Zero-Spend Cloud Strategy

- **Zero-Spend Modes:** `Free Online Only` | `Local Models Only` | `Free Online + Local` *(Default)* | `Paid AI` *(Disabled by default; requires explicit billing toggle + monthly `$` cap)*.
- **Biometric Privacy Rule (Hard):** Face images, voiceprints, and private biometric/personal conversations **must NEVER** be sent to free online AI providers (`Gemini Free`, `OpenRouter :free`, `Mistral Free` train on data by default). Local-only processing is mandatory for all raw biometrics.
- **Sandboxing & Credentials:** Windows Credential Manager (DPAPI) for keys/OAuth; Windows Job Objects + AppContainer for untrusted plugins/workers (acknowledging these are partial containment, paired with 4-tier human approvals and global Kill Switch).

---

## 8. Resource Scheduling Architecture (`i3-6100T`, 15.88 GB RAM)

- **Hard Safety Gate:** Keep **≥ 3.0 GB** available RAM; cap `llama-server` at `-t 3` (leaving 1 logical thread for UI/VAD).
- **Priority Levels:** `P0` Emergency Stop & Cam/Mic Kill > `P1` Live Voice/Interactive Chat > `P2` Main AI Leader Tasks > `P3` Vision/Speaker Sampling > `P4` Specialist Agents/Playwright > `P5` Background RAG Indexing.
- **Mutual Exclusion Rule:** Never run `Qwen2.5-VL-3B` (`4.1 GB` RSS), `Playwright`, or `RAG Embedding` concurrently with another heavy LLM. Unload idle `llama-server` after TTL.

---

## 9. Architecture Decision Record (Summary)

| Component | Recommended | Alternatives | Configurable? | Key Reason & Trade-off |
|---|---|---|---|---|
| **Desktop UI** | **Tauri v2 + React** | PySide6, Electron | Locked (Core) | Verified `151–284 MB` probe RSS, WebView2 security, rich animations. |
| **Backend** | **Python 3.14.7 (FastAPI + PydanticAI-slim)** | Rust-only, LangGraph | Locked (Core) | 11/11 binary wheels verified on `3.14.7`. |
| **Local LLM** | **`llama.cpp` (`llama-server`)** | Ollama | Configurable | `Qwen3-0.6B-tools` (`44.16 tok/s`) & `Qwen2.5-1.5B` (`19.37 tok/s`) verified. |
| **Memory DB** | **SQLite + `sqlite-vec` + FTS5** | LanceDB, Qdrant | Locked (v1) | Single-file, zero daemon; `sqlite-vec 0.1.9` verified. |
| **Vision ID** | **OpenCV YuNet + SFace + MediaPipe** | InsightFace, dlib | Configurable | `Apache 2.0` commercial-safe; InsightFace weights restricted. |
| **Voice STT/TTS** | **`whisper.cpp` + WeSpeaker ONNX + Kokoro 82M / Piper EN** | `piper1-gpl`, `edge-tts` | Configurable | `Qwen3-ASR` excluded (`7.3–7.8 GB` RSS); Kokoro solves Hindi + Apache 2.0. |
| **Automation** | **Playwright (`msedge`) + `pywinauto`** | Pure Vision CUA | Locked (Core) | Verified `msedge` channel avoids 150 MB Chromium download. |

---

## 10. Devil's Advocate Review & Practical Corrections

1. **Continuous 30 FPS Vision + Voice + LLM on 2C/4T `i3-6100T` is unrealistic:** *Correction:* Cap camera processing to **1–2 FPS idle / 5 FPS active**, run `YuNet/SFace` only on motion/change, and pause background indexing during voice turns.
2. **Multi-user history leakage via ambiguous speaker/face ID:** *Correction:* Require dual-signal or high-confidence threshold before unlocking private memory; default to `Guest` scope when uncertain.
3. **Free-tier privacy trap:** *Correction:* Hard-block biometric frames, audio clips, and tagged `Private` memories from leaving the device to `Gemini Free` / `OpenRouter :free`.
4. **Piper Hindi crash (`0xC0000409`) & Kokoro CPU latency:** *Correction:* Benchmark `Kokoro 82M ONNX` + `WeSpeaker ONNX` + `YuNet/SFace/MediaPipe` in **Stage 03D/03E** before production lock, and chunk Kokoro sentences for low TTFA.

---

## 11. Updated Stage Roadmap & Implementation Sequence

1. **Stage 03C (Current — Complete):** Final Architecture & Product Requirements.
2. **Stage 03D — Live Vision & Multi-Person Intelligence:** Implement & benchmark `OpenCV YuNet + SFace` + `MediaPipe` + consent-based encrypted `biometric_vault.sqlite` + Command Centre camera controls.
3. **Stage 03E — Natural Voice & Personalized Interaction:** Benchmark & integrate `Kokoro 82M ONNX` (EN/HI + Hinglish normalizer) + `WeSpeaker ONNX` + `Silero VAD` + `whisper.cpp` barge-in loop.
4. **Stage 03F — Unified Identity, Memory & Multimodal Integration:** Integrate per-user `tl_ai_memory.sqlite` (`sqlite-vec`), confidence-gated identity fusion, and cross-user permissioned history.
5. **Stage 04 — Main Command Centre, Cat Companion, Automation & Integrations:** Build full Tauri v2 + React Command Centre, Zero-Spend Cloud Router, Playwright/`pywinauto` automation, Telegram, and Google Workspace.
6. **Stage 05 — Hardening, Packaging & Verification:** End-to-end testing, security audit, ESU/OS verification, and release packaging.

---

**Remaining Unknowns (To Benchmark in 03D/03E):** `Kokoro 82M ONNX` CPU TTFA/RTF on `i3-6100T`; `YuNet+SFace+MediaPipe` combined FPS on `i3-6100T`; `WeSpeaker ONNX` accuracy on Hinglish/noisy audio.
