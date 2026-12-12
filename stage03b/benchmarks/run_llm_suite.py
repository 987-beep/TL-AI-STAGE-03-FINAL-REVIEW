import json
import os
import subprocess
import time
import urllib.request
import urllib.error
import psutil

BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b"
MODELS_DIR = r"A:\KAATYA TL BROS\Models"
LLAMA_BENCH = os.path.join(BASE, "bin", "llama_cpp", "llama-bench.exe")
LLAMA_SERVER = os.path.join(BASE, "bin", "llama_cpp", "llama-server.exe")
OUT_JSON = os.path.join(BASE, "benchmarks", "llm_results.json")

PRIORITY_A = [
    "qwen3-0.6b-q4_k_m.gguf",
    "Qwen3-0.6B-tools-Q4_K_M.gguf",
    "Qwen3-1.7B-Q4_K_M.gguf",
    "Qwen2.5-Coder-1.5B-Instruct-Q3_K_M.gguf",
    "qwen2.5-1.5b-instruct-q4_k_m.gguf",
    "SmolLM2-1.7B-Instruct-Q4_K_M.gguf",
]

PRIORITY_B = [
    "Qwen2.5-Math-1.5B-Instruct-Q4_K_M.gguf",
    "Qwen3-1.7B-Q3_K_M.gguf",
    "Qwen3-4B-Q4_K_M.gguf",
    "Qwen3-4B-Q4_K_S.gguf",
    "phi-4-mini-instruct-q4_k_m.gguf",
    "qwen2.5-coder-3b-instruct-q4_k_m (1).gguf",
]

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "calc_sum",
            "description": "Add two integers a and b.",
            "parameters": {
                "type": "object",
                "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                "required": ["a", "b"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get current weather for a city.",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        },
    },
]


def post_json(url, payload, timeout=120):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def stream_chat(url, payload, timeout=120):
    payload = dict(payload, stream=True)
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    ttft = None
    chunks = []
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data: "):
                continue
            body = line[6:]
            if body == "[DONE]":
                break
            try:
                obj = json.loads(body)
                delta = obj["choices"][0].get("delta", {})
                txt = delta.get("content") or delta.get("reasoning_content") or ""
                if txt and ttft is None:
                    ttft = time.perf_counter() - t0
                if delta.get("content"):
                    chunks.append(delta["content"])
            except Exception:
                pass
    total = time.perf_counter() - t0
    return ttft, total, "".join(chunks)


def run_model(fn, tier):
    path = os.path.join(MODELS_DIR, fn)
    avail_gb = psutil.virtual_memory().available / (1024 ** 3)
    res = {
        "file": fn,
        "tier": tier,
        "avail_ram_before_gb": round(avail_gb, 2),
        "threads": 3,
        "ctx": 2048,
    }
    if avail_gb < 3.0:
        res["status"] = "SKIPPED_LOW_RAM"
        return res

    # 1. llama-bench
    try:
        p = subprocess.run(
            [LLAMA_BENCH, "-m", path, "-t", "3", "-p", "128", "-n", "64", "-r", "2", "-o", "json"],
            capture_output=True,
            text=True,
            timeout=240,
        )
        if p.returncode == 0:
            arr = json.loads(p.stdout)
            for item in arr:
                if item.get("n_prompt", 0) > 0:
                    res["pp_tok_s"] = round(item.get("avg_ts", 0), 2)
                if item.get("n_gen", 0) > 0:
                    res["gen_tok_s"] = round(item.get("avg_ts", 0), 2)
        else:
            res["bench_err"] = p.stderr[-300:]
    except Exception as e:
        res["bench_err"] = str(e)

    # 2. llama-server functional + RAM + TTFT
    proc = None
    try:
        t_start = time.perf_counter()
        proc = subprocess.Popen(
            [LLAMA_SERVER, "-m", path, "-t", "3", "-c", "2048", "--host", "127.0.0.1", "--port", "18080", "--jinja"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        ps_proc = psutil.Process(proc.pid)
        loaded = False
        for _ in range(180):
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen("http://127.0.0.1:18080/health", timeout=2) as r:
                    if r.status == 200:
                        loaded = True
                        break
            except Exception:
                time.sleep(0.5)
        res["loaded"] = loaded
        res["load_s"] = round(time.perf_counter() - t_start, 2)
        if not loaded:
            res["server_err"] = proc.stderr.read().decode("utf-8", errors="replace")[-400:]
            return res

        peak_rss = ps_proc.memory_info().rss
        url = "http://127.0.0.1:18080/v1/chat/completions"

        # Test 1: Coherence & TTFT
        ttft, tot, out1 = stream_chat(url, {
            "model": fn,
            "messages": [{"role": "user", "content": "Explain what a CPU cache is in 2 short sentences."}],
            "max_tokens": 80,
            "temperature": 0.2,
        })
        peak_rss = max(peak_rss, ps_proc.memory_info().rss)
        res["ttft_s"] = round(ttft, 2) if ttft is not None else None
        res["resp_total_s"] = round(tot, 2)
        res["coherence_out"] = out1[:240]

        # Test 2: Structured JSON
        r2 = post_json(url, {
            "model": fn,
            "messages": [{"role": "user", "content": 'Return ONLY valid JSON with keys "sum" (integer) and "ok" (boolean) for 17 + 25.'}],
            "max_tokens": 60,
            "temperature": 0.0,
        })
        peak_rss = max(peak_rss, ps_proc.memory_info().rss)
        raw2 = (r2["choices"][0]["message"].get("content") or "").strip()
        cleaned2 = raw2.strip("`").replace("json\n", "", 1).strip()
        try:
            j2 = json.loads(cleaned2)
            res["json_ok"] = (j2.get("sum") == 42)
        except Exception:
            res["json_ok"] = False
        res["json_raw"] = raw2[:150]

        # Test 3a: Tool selection
        r3 = post_json(url, {
            "model": fn,
            "messages": [{"role": "user", "content": "What is 19 plus 23? Call the appropriate tool."}],
            "tools": TOOLS,
            "max_tokens": 80,
            "temperature": 0.0,
        })
        peak_rss = max(peak_rss, ps_proc.memory_info().rss)
        tcalls = r3["choices"][0]["message"].get("tool_calls") or []
        if tcalls:
            tc = tcalls[0]["function"]
            res["tool_name"] = tc.get("name")
            res["tool_args"] = tc.get("arguments")
            res["tool_ok"] = (tc.get("name") == "calc_sum")
        else:
            res["tool_ok"] = False
            res["tool_raw"] = (r3["choices"][0]["message"].get("content") or "")[:120]

        # Test 3b: No-tool resistance
        r4 = post_json(url, {
            "model": fn,
            "messages": [{"role": "user", "content": "Say hello in one word without calling any tool."}],
            "tools": TOOLS,
            "max_tokens": 40,
            "temperature": 0.0,
        })
        peak_rss = max(peak_rss, ps_proc.memory_info().rss)
        tcalls4 = r4["choices"][0]["message"].get("tool_calls") or []
        res["no_tool_resist_ok"] = (len(tcalls4) == 0)

        res["peak_rss_mb"] = round(peak_rss / (1024 ** 2), 1)
        res["status"] = "OK"
    except Exception as e:
        res["server_err"] = str(e)
        res["status"] = "ERROR"
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        time.sleep(1.0)
    return res


def main():
    results = []
    for fn in PRIORITY_A:
        print(f"Running Priority A: {fn}", flush=True)
        r = run_model(fn, "A")
        results.append(r)
        with open(OUT_JSON, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        print(f"  -> {r.get('status')} pp={r.get('pp_tok_s')} gen={r.get('gen_tok_s')} rss={r.get('peak_rss_mb')}MB tool={r.get('tool_ok')}", flush=True)
    for fn in PRIORITY_B:
        print(f"Running Priority B: {fn}", flush=True)
        r = run_model(fn, "B")
        results.append(r)
        with open(OUT_JSON, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        print(f"  -> {r.get('status')} pp={r.get('pp_tok_s')} gen={r.get('gen_tok_s')} rss={r.get('peak_rss_mb')}MB tool={r.get('tool_ok')}", flush=True)


if __name__ == "__main__":
    main()
