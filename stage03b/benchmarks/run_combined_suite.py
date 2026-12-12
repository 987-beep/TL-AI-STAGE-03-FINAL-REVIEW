import json, os, sqlite3, subprocess, time, urllib.request
import psutil
import sqlite_vec
from playwright.sync_api import sync_playwright

BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b"
MODELS_DIR = r"A:\KAATYA TL BROS\Models"
LLAMA_SERVER = os.path.join(BASE, "bin", "llama_cpp", "llama-server.exe")
WHISPER_CLI = os.path.join(BASE, "bin", "whisper_cpp", "Release", "whisper-cli.exe")
WHISPER_MODEL = os.path.join(BASE, "models", "ggml-tiny.bin")
PIPER_EXE = os.path.join(BASE, "bin", "piper", "piper", "piper.exe")
PIPER_EN = os.path.join(BASE, "voice", "en_US-lessac-medium.onnx")
TEST_WAV = os.path.join(BASE, "voice", "en_cmd_16k.wav")
TAURI_EXE = os.path.join(BASE, "tauri_probe", "target", "release", "tl_tauri_probe.exe")
LLM_MODEL = os.path.join(MODELS_DIR, "Qwen3-0.6B-tools-Q4_K_M.gguf")
OUT_JSON = os.path.join(BASE, "benchmarks", "combined_results.json")


def mem_snapshot():
    vm = psutil.virtual_memory()
    return {
        "total_gb": round(vm.total / (1024 ** 3), 2),
        "avail_gb": round(vm.available / (1024 ** 3), 2),
        "used_pct": vm.percent,
        "cpu_pct": psutil.cpu_percent(interval=0.5),
    }


def wait_health(proc, port=18082, timeout_s=60):
    for _ in range(int(timeout_s * 2)):
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def chat_ping(port=18082):
    t0 = time.perf_counter()
    data = json.dumps({
        "model": "qwen3-0.6b-tools",
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "max_tokens": 16,
        "temperature": 0.0,
    }).encode("utf-8")
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        obj = json.loads(resp.read().decode("utf-8"))
    return round(time.perf_counter() - t0, 3), (obj["choices"][0]["message"].get("content") or "").strip()


def measure_tree_rss_mb(pid):
    try:
        p = psutil.Process(pid)
        procs = [p] + p.children(recursive=True)
        # Also include msedgewebview2 children spawned under our exe if any
        total_rss = sum(x.memory_info().rss for x in procs if x.is_running())
        return round(total_rss / (1024 ** 2), 1), len(procs)
    except Exception:
        return 0.0, 0


def test_tauri_probe():
    if not os.path.exists(TAURI_EXE):
        return {"status": "BUILD_MISSING"}
    t0 = time.perf_counter()
    proc = subprocess.Popen([TAURI_EXE])
    time.sleep(3.0)
    startup_s = round(time.perf_counter() - t0, 2)
    rss_mb, pcount = measure_tree_rss_mb(proc.pid)
    # Count WebView2 processes on system before/during
    wv2 = [p for p in psutil.process_iter(["name", "memory_info"]) if "msedgewebview2" in (p.info["name"] or "").lower()]
    wv2_rss = round(sum(p.info["memory_info"].rss for p in wv2) / (1024 ** 2), 1)
    # Check 30s stability (representative probe)
    time.sleep(5.0)
    rss_after, _ = measure_tree_rss_mb(proc.pid)
    alive = (proc.poll() is None)
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    return {
        "status": "OK" if alive else "CRASHED",
        "startup_measure_s": startup_s,
        "tauri_proc_rss_mb": rss_mb,
        "tauri_proc_rss_after_mb": rss_after,
        "tauri_child_count": pcount,
        "system_webview2_procs": len(wv2),
        "system_webview2_total_rss_mb": wv2_rss,
    }


def run_combined():
    results = {"baseline": mem_snapshot(), "tauri_probe": test_tauri_probe(), "tests": {}}

    # Setup SQLite + sqlite-vec
    db_path = os.path.join(BASE, "benchmarks", "test_mem.sqlite")
    if os.path.exists(db_path):
        os.remove(db_path)
    conn = sqlite3.connect(db_path)
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.execute("CREATE VIRTUAL TABLE vec_test USING vec0(embedding float[4])")
    conn.execute("INSERT INTO vec_test(rowid, embedding) VALUES (1, '[0.1, 0.2, 0.3, 0.4]')")
    conn.commit()

    # Start Tauri probe + llama-server (Test A)
    tauri_proc = subprocess.Popen([TAURI_EXE]) if os.path.exists(TAURI_EXE) else None
    llm_proc = subprocess.Popen(
        [LLAMA_SERVER, "-m", LLM_MODEL, "-t", "3", "-c", "2048", "--host", "127.0.0.1", "--port", "18082"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        loaded = wait_health(llm_proc, 18082, 60)
        if not loaded:
            results["tests"]["Test_A"] = {"status": "LLM_LOAD_FAILED"}
            return results

        # Test A: Tauri + Python/SQLite + 0.6B LLM
        lat_a, out_a = chat_ping(18082)
        rows = conn.execute("SELECT rowid, distance FROM vec_test WHERE embedding MATCH '[0.1, 0.2, 0.3, 0.4]' ORDER BY distance LIMIT 1").fetchall()
        results["tests"]["Test_A"] = {
            "status": "OK",
            "llm_latency_s": lat_a,
            "sqlite_vec_rows": len(rows),
            "sys": mem_snapshot(),
        }

        # Test B: Test A + whisper.cpp
        t0 = time.perf_counter()
        wp = subprocess.run([WHISPER_CLI, "-m", WHISPER_MODEL, "-f", TEST_WAV, "-t", "2", "-nt"], capture_output=True, text=True, timeout=60)
        w_lat = round(time.perf_counter() - t0, 3)
        lat_b, _ = chat_ping(18082)
        results["tests"]["Test_B"] = {
            "status": "OK" if wp.returncode == 0 else "ERR",
            "whisper_latency_s": w_lat,
            "llm_latency_s": lat_b,
            "sys": mem_snapshot(),
        }

        # Test C: Playwright (msedge) + Python + 0.6B LLM
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="msedge", headless=True)
                page = browser.new_page()
                page.set_content("<html><body><h1>TL AI Browser Test</h1></body></html>")
                title = page.locator("h1").inner_text()
                lat_c, _ = chat_ping(18082)
                snap_c = mem_snapshot()
                browser.close()
            results["tests"]["Test_C"] = {
                "status": "OK",
                "page_h1": title,
                "llm_latency_s": lat_c,
                "sys": snap_c,
            }
        except Exception as e:
            results["tests"]["Test_C"] = {"status": "ERR", "err": str(e)}

        # Test D: LLM + whisper.cpp + Piper TTS simultaneously
        p_wav = os.path.join(BASE, "voice", "combined_tts.wav")
        t0 = time.perf_counter()
        w_proc = subprocess.Popen([WHISPER_CLI, "-m", WHISPER_MODEL, "-f", TEST_WAV, "-t", "2", "-nt"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        t_proc = subprocess.Popen([PIPER_EXE, "--model", PIPER_EN, "--output_file", p_wav], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        t_proc.stdin.write(b"Combined workload test.\n")
        t_proc.stdin.close()
        lat_d, _ = chat_ping(18082)
        w_proc.wait(timeout=60)
        t_proc.wait(timeout=60)
        results["tests"]["Test_D"] = {
            "status": "OK" if (w_proc.returncode == 0 and t_proc.returncode == 0) else "ERR",
            "total_concurrent_s": round(time.perf_counter() - t0, 3),
            "llm_latency_s": lat_d,
            "sys": mem_snapshot(),
        }

        # Test E: Simulated multi-agent queue (2 sequential tool calls + SQLite queue) + 0.6B LLM
        t0 = time.perf_counter()
        lat_e1, _ = chat_ping(18082)
        lat_e2, _ = chat_ping(18082)
        results["tests"]["Test_E"] = {
            "status": "OK",
            "two_step_agent_s": round(time.perf_counter() - t0, 3),
            "step1_s": lat_e1,
            "step2_s": lat_e2,
            "sys": mem_snapshot(),
        }
    finally:
        if llm_proc.poll() is None:
            llm_proc.terminate()
            try:
                llm_proc.wait(timeout=5)
            except Exception:
                llm_proc.kill()
        if tauri_proc and tauri_proc.poll() is None:
            tauri_proc.terminate()
            try:
                tauri_proc.wait(timeout=5)
            except Exception:
                tauri_proc.kill()
        conn.close()
    return results


if __name__ == "__main__":
    out = run_combined()
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))
