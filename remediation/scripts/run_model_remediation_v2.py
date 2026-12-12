import json
import os
import subprocess
import time
import urllib.request
import psutil

LLAMA_SERVER = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b\bin\llama_cpp\llama-server.exe"
MODELS = [
    {"path": r"A:\KAATYA TL BROS\Models\Qwen3-0.6B-tools-Q4_K_M.gguf", "extra_args": ["--reasoning-budget", "0"]},
    {"path": r"A:\KAATYA TL BROS\Models\qwen2.5-1.5b-instruct-q4_k_m.gguf", "extra_args": []},
    {"path": r"A:\KAATYA TL BROS\Models\Qwen3-1.7B-Q4_K_M.gguf", "extra_args": ["--reasoning-budget", "0"]},
]
OUT_JSON = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03_remediation\results\stage03b_model_remediation_v2.json"

CALC_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "calc_result",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "sum": {"type": "integer"},
                "ok": {"type": "boolean"},
            },
            "required": ["sum", "ok"],
            "additionalProperties": False,
        },
    },
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "calc_sum",
            "description": "Add two integers a and b",
            "parameters": {
                "type": "object",
                "properties": {
                    "a": {"type": "integer"},
                    "b": {"type": "integer"},
                },
                "required": ["a", "b"],
            },
        },
    }
]


def post_chat(port: int, payload: dict):
    t0 = time.perf_counter()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    dt = time.perf_counter() - t0
    return dt, data


def parse_json_lenient(txt: str):
    s = (txt or "").strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    return json.loads(s)


def run_all():
    results = []
    port = 18089
    for cfg in MODELS:
        mpath = cfg["path"]
        fn = os.path.basename(mpath)
        cmd = [LLAMA_SERVER, "-m", mpath, "-t", "3", "-c", "2048", "--host", "127.0.0.1", "--port", str(port), "--jinja"] + cfg["extra_args"]
        t_start = time.perf_counter()
        p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        entry = {"model": fn, "extra_args": cfg["extra_args"], "tests": {}}
        try:
            ready = False
            for _ in range(90):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                        if r.status == 200:
                            ready = True
                            break
                except Exception:
                    time.sleep(0.5)
            entry["load_s"] = round(time.perf_counter() - t_start, 3)
            if not ready:
                entry["error"] = "Server failed to become ready"
                results.append(entry)
                continue

            ps_p = psutil.Process(p.pid)

            # 1. Unconstrained JSON
            try:
                dt1, d1 = post_chat(port, {
                    "model": fn,
                    "messages": [{"role": "user", "content": 'Return ONLY valid JSON with keys "sum" (17+25) and "ok" (true).'}],
                    "max_tokens": 64,
                    "temperature": 0.0,
                })
                c1 = d1["choices"][0]["message"].get("content", "")
                try:
                    obj1 = parse_json_lenient(c1)
                    ok1 = (obj1.get("sum") == 42 and obj1.get("ok") is True)
                except Exception:
                    ok1 = False
                entry["tests"]["unconstrained_json"] = {
                    "ok": ok1,
                    "resp_s": round(dt1, 3),
                    "tok_s": round(d1.get("timings", {}).get("predicted_per_second", 0.0), 2),
                    "raw": c1[:200],
                }
            except Exception as e:
                entry["tests"]["unconstrained_json"] = {"ok": False, "err": str(e)}

            # 2. Schema-constrained JSON
            try:
                dt2, d2 = post_chat(port, {
                    "model": fn,
                    "messages": [{"role": "user", "content": "Compute 17 + 25 and set ok to true."}],
                    "response_format": CALC_SCHEMA,
                    "max_tokens": 64,
                    "temperature": 0.0,
                })
                c2 = d2["choices"][0]["message"].get("content", "")
                try:
                    obj2 = json.loads(c2)
                    ok2 = (obj2.get("sum") == 42 and obj2.get("ok") is True)
                except Exception:
                    ok2 = False
                entry["tests"]["schema_constrained_json"] = {
                    "ok": ok2,
                    "resp_s": round(dt2, 3),
                    "tok_s": round(d2.get("timings", {}).get("predicted_per_second", 0.0), 2),
                    "raw": c2[:200],
                }
            except Exception as e:
                entry["tests"]["schema_constrained_json"] = {"ok": False, "err": str(e)}

            # 3. OpenAI tool_calls + no-tool resistance
            try:
                dt3, d3 = post_chat(port, {
                    "model": fn,
                    "messages": [{"role": "user", "content": "Use calc_sum to add 19 and 23."}],
                    "tools": TOOLS,
                    "tool_choice": "auto",
                    "max_tokens": 96,
                    "temperature": 0.0,
                })
                tcalls = d3["choices"][0]["message"].get("tool_calls") or []
                tool_ok = False
                if tcalls:
                    tc0 = tcalls[0]["function"]
                    args = json.loads(tc0["arguments"]) if isinstance(tc0["arguments"], str) else tc0["arguments"]
                    tool_ok = (tc0["name"] == "calc_sum" and args.get("a") == 19 and args.get("b") == 23)

                dt3b, d3b = post_chat(port, {
                    "model": fn,
                    "messages": [{"role": "user", "content": "What is the capital of France? Answer directly without calling any tool."}],
                    "tools": TOOLS,
                    "tool_choice": "auto",
                    "max_tokens": 48,
                    "temperature": 0.0,
                })
                tcalls_no = d3b["choices"][0]["message"].get("tool_calls") or []
                no_tool_ok = (len(tcalls_no) == 0 and "paris" in (d3b["choices"][0]["message"].get("content") or "").lower())
                entry["tests"]["tool_calling"] = {
                    "tool_call_ok": tool_ok,
                    "no_tool_resist_ok": no_tool_ok,
                    "resp_s": round(dt3, 3),
                    "tool_calls": tcalls,
                }
            except Exception as e:
                entry["tests"]["tool_calling"] = {"tool_call_ok": False, "no_tool_resist_ok": False, "err": str(e)}

            # 4. Instruction following
            try:
                dt4, d4 = post_chat(port, {
                    "model": fn,
                    "messages": [{"role": "user", "content": "Output exactly 3 bullet points (each starting with '- ') about local AI privacy. Keep each bullet under 8 words."}],
                    "max_tokens": 96,
                    "temperature": 0.0,
                })
                c4 = (d4["choices"][0]["message"].get("content") or "").strip()
                bullets = [ln.strip() for ln in c4.splitlines() if ln.strip().startswith("- ")]
                inst_ok = (len(bullets) == 3 and all(len(b[2:].split()) <= 8 for b in bullets))
                entry["tests"]["instruction_following"] = {
                    "ok": inst_ok,
                    "bullet_count": len(bullets),
                    "resp_s": round(dt4, 3),
                    "raw": c4[:240],
                }
            except Exception as e:
                entry["tests"]["instruction_following"] = {"ok": False, "err": str(e)}

            entry["rss_mb"] = round(ps_p.memory_info().rss / (1024 ** 2), 1)
            entry["avail_ram_gb"] = round(psutil.virtual_memory().available / (1024 ** 3), 2)
            results.append(entry)
        finally:
            p.terminate()
            p.wait(timeout=5)
            time.sleep(0.5)
        port += 1

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("Saved:", OUT_JSON)
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run_all()
