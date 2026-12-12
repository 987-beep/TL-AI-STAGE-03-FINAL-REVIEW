import json, os, subprocess, time, urllib.request, psutil

LLAMA_SERVER = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b\bin\llama_cpp\llama-server.exe"
MODELS = [
    r"A:\KAATYA TL BROS\Models\qwen3-0.6b-q4_k_m.gguf",
    r"A:\KAATYA TL BROS\Models\Qwen3-1.7B-Q4_K_M.gguf",
]
OUT_JSON = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03_remediation\results\qwen3_nonthinking.json"

res = []
for m in MODELS:
    fn = os.path.basename(m)
    p = subprocess.Popen(
        [LLAMA_SERVER, "-m", m, "-t", "3", "-c", "2048", "--reasoning-budget", "0", "--host", "127.0.0.1", "--port", "18086", "--jinja"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        for _ in range(60):
            try:
                with urllib.request.urlopen("http://127.0.0.1:18086/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(0.5)
        ps_p = psutil.Process(p.pid)
        t0 = time.perf_counter()
        req = urllib.request.Request(
            "http://127.0.0.1:18086/v1/chat/completions",
            data=json.dumps({
                "model": fn,
                "messages": [{"role": "user", "content": 'Return ONLY valid JSON with keys "sum" (42) and "ok" (true).'}],
                "max_tokens": 50,
                "temperature": 0.0,
            }).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            ans = json.loads(r.read().decode())["choices"][0]["message"].get("content", "")
        dt = time.perf_counter() - t0
        cleaned = ans.strip().strip("`").replace("json\n", "", 1).strip()
        try:
            jok = (json.loads(cleaned).get("sum") == 42)
        except Exception:
            jok = False
        res.append({"model": fn, "reasoning_budget": 0, "resp_s": round(dt, 3), "json_ok": jok, "out": ans[:120], "rss_mb": round(ps_p.memory_info().rss / (1024 ** 2), 1)})
    finally:
        p.terminate()
        p.wait(timeout=5)
        time.sleep(0.5)

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(res, f, indent=2)
print(json.dumps(res, indent=2))
