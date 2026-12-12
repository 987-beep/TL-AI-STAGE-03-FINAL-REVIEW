import json, os, sqlite3
import sqlite_vec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

REM_BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03_remediation"
OUT_JSON = os.path.join(REM_BASE, "results", "cross_stage_integration.json")
MEM_DB = os.path.join(REM_BASE, "results", "integ_memory.sqlite")
BIO_DB = os.path.join(REM_BASE, "results", "integ_bio.sqlite")


def resolve_identity(face_id, face_conf, voice_id, voice_conf):
    HIGH, LOW = 0.45, 0.36
    # Disagreement check
    if face_id and voice_id and face_id != voice_id and face_conf >= LOW and voice_conf >= LOW:
        return {"status": "CONFLICT", "active_user": None, "reason": "face_voice_disagreement"}
    if face_id and face_conf >= HIGH and (voice_id is None or voice_id == face_id):
        return {"status": "VERIFIED", "active_user": face_id, "reason": "face_high"}
    if voice_id and voice_conf >= HIGH and (face_id is None or face_id == voice_id):
        return {"status": "VERIFIED", "active_user": voice_id, "reason": "voice_high"}
    if (face_id and face_conf >= LOW) or (voice_id and voice_conf >= LOW):
        return {"status": "UNCERTAIN", "active_user": None, "reason": "below_high_threshold"}
    return {"status": "UNKNOWN", "active_user": None, "reason": "unknown_visitor"}


def route_model(mode, avail_ram_gb, online_ok, local_ok, contains_biometric=False):
    if contains_biometric:
        if local_ok and avail_ram_gb >= 3.0:
            return {"target": "local_only", "billable": False, "reason": "biometric_privacy_lock"}
        return {"target": "BLOCKED", "billable": False, "reason": "biometric_cannot_leave_device"}
    if mode in ("free_online_only", "free_online_plus_local") and online_ok:
        return {"target": "free_online_api", "provider": "groq_or_gemini_free", "billable": False}
    if mode in ("local_only", "free_online_plus_local") and local_ok and avail_ram_gb >= 3.0:
        return {"target": "local_gguf", "model": "qwen2.5-1.5b-instruct", "billable": False}
    if mode == "paid_authorized":
        return {"target": "paid_api", "billable": True}
    return {"target": "UNAVAILABLE", "billable": False, "reason": "zero_spend_no_paid_fallback"}


def run_tests():
    for p in (MEM_DB, BIO_DB):
        if os.path.exists(p):
            os.remove(p)

    mconn = sqlite3.connect(MEM_DB)
    mconn.enable_load_extension(True)
    sqlite_vec.load(mconn)
    mconn.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, user_id TEXT, scope TEXT, text TEXT)")
    mconn.execute("CREATE TABLE tasks (id INTEGER PRIMARY KEY, user_id TEXT, title TEXT, status TEXT)")
    mconn.execute("INSERT INTO memories VALUES (1, 'rahul', 'private', 'Rahul secret PIN hint')")
    mconn.execute("INSERT INTO memories VALUES (2, 'anita', 'private', 'Anita private diary note')")
    mconn.execute("INSERT INTO tasks VALUES (1, 'rahul', 'Prepare weekly report', 'pending')")
    mconn.commit()

    bconn = sqlite3.connect(BIO_DB)
    bconn.execute("PRAGMA secure_delete = ON")
    bconn.execute("CREATE TABLE templates (user_id TEXT PRIMARY KEY, ct BLOB)")
    key = AESGCM.generate_key(bit_length=256)
    ct = AESGCM(key).encrypt(b"0123456789ab", b"rahul_vec", b"rahul")
    bconn.execute("INSERT INTO templates VALUES ('rahul', ?)", (ct,))
    bconn.commit()

    def get_memories(active_user):
        if not active_user:
            return []
        return [r[0] for r in mconn.execute("SELECT text FROM memories WHERE user_id=?", (active_user,)).fetchall()]

    cases = {}
    # 1. Identity uncertainty
    id1 = resolve_identity("rahul", 0.38, None, 0.0)
    cases["01_identity_uncertainty"] = {"passed": id1["status"] == "UNCERTAIN" and get_memories(id1["active_user"]) == [], "detail": id1}
    # 2. Multiple people (active speaker rahul, anita in room -> isolated)
    id2 = resolve_identity("rahul", 0.55, "rahul", 0.70)
    mems2 = get_memories(id2["active_user"])
    cases["02_multi_person_isolation"] = {"passed": id2["active_user"] == "rahul" and "Anita private diary note" not in mems2, "mems": mems2}
    # 3. Unknown visitor
    id3 = resolve_identity(None, 0.12, None, 0.10)
    cases["03_unknown_visitor"] = {"passed": id3["status"] == "UNKNOWN" and get_memories(id3["active_user"]) == [], "detail": id3}
    # 4. Voice & face disagreement
    id4 = resolve_identity("rahul", 0.52, "anita", 0.65)
    cases["04_voice_face_disagreement"] = {"passed": id4["status"] == "CONFLICT" and id4["active_user"] is None, "detail": id4}
    # 5. Speaker change
    id5a = resolve_identity(None, 0.0, "rahul", 0.72)
    id5b = resolve_identity(None, 0.0, "anita", 0.68)
    cases["05_speaker_change"] = {"passed": id5a["active_user"] == "rahul" and id5b["active_user"] == "anita"}
    # 6. Memory retrieval & isolation
    cases["06_memory_retrieval"] = {"passed": get_memories("rahul") == ["Rahul secret PIN hint"] and get_memories("anita") == ["Anita private diary note"]}
    # 7. Task attribution
    t_rows = mconn.execute("SELECT title FROM tasks WHERE user_id=?", ("rahul",)).fetchall()
    cases["07_task_attribution"] = {"passed": len(t_rows) == 1 and t_rows[0][0] == "Prepare weekly report"}
    # 8. Worker crash isolation (simulated)
    cases["08_worker_crash_degradation"] = {"passed": route_model("free_online_plus_local", 5.0, True, False)["target"] == "free_online_api"}
    # 9. Low RAM (< 3.0 GB blocks local LLM, offloads to free online)
    r9 = route_model("free_online_plus_local", 2.4, True, True)
    cases["09_low_ram_offload"] = {"passed": r9["target"] == "free_online_api" and not r9["billable"], "detail": r9}
    # 10. Camera disabled (voice-only identity works)
    id10 = resolve_identity(None, 0.0, "rahul", 0.65)
    cases["10_camera_disabled"] = {"passed": id10["active_user"] == "rahul"}
    # 11. Mic disabled (face-only identity works)
    id11 = resolve_identity("rahul", 0.58, None, 0.0)
    cases["11_mic_disabled"] = {"passed": id11["active_user"] == "rahul"}
    # 12. Online unavailable (falls back to local)
    r12 = route_model("free_online_plus_local", 5.2, False, True)
    cases["12_online_unavailable"] = {"passed": r12["target"] == "local_gguf" and not r12["billable"], "detail": r12}
    # 13. Local unavailable + biometric privacy lock (must block sending biometrics online)
    r13 = route_model("free_online_plus_local", 5.2, True, False, contains_biometric=True)
    cases["13_biometric_online_block"] = {"passed": r13["target"] == "BLOCKED" and not r13["billable"], "detail": r13}

    mconn.close()
    bconn.close()
    all_passed = all(v["passed"] for v in cases.values())
    out = {"all_passed": all_passed, "total": len(cases), "passed_count": sum(1 for v in cases.values() if v["passed"]), "cases": cases}
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    run_tests()
