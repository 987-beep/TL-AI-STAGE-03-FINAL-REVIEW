import json, math, os, struct, subprocess, time, urllib.request, zlib, base64
import psutil

BASE = r"A:\KAATYA TL BROS\TL AI SYSTEM\_stage03b"
MODELS_DIR = r"A:\KAATYA TL BROS\Models"
LLAMA_SERVER = os.path.join(BASE, "bin", "llama_cpp", "llama-server.exe")
OUT_JSON = os.path.join(BASE, "benchmarks", "embed_vision_results.json")


def make_test_png(path, w=256, h=256):
    # Simple RGB PNG: red top half, blue bottom half
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        row_color = (220, 40, 40) if y < h // 2 else (40, 80, 220)
        raw.extend(bytes(row_color) * w)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), 6)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def post_json(url, payload, timeout=180):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wait_health(proc, port=18081, timeout_s=120):
    t0 = time.perf_counter()
    for _ in range(int(timeout_s * 2)):
        if proc.poll() is not None:
            return False, time.perf_counter() - t0
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                if r.status == 200:
                    return True, time.perf_counter() - t0
        except Exception:
            time.sleep(0.5)
    return False, time.perf_counter() - t0


def test_embedding():
    avail = psutil.virtual_memory().available / (1024 ** 3)
    res = {"model": "qwen3-embedding-0.6b-q8_0.gguf", "avail_ram_before_gb": round(avail, 2)}
    if avail < 3.0:
        res["status"] = "SKIPPED_LOW_RAM"
        return res
    mpath = os.path.join(MODELS_DIR, "qwen3-embedding-0.6b-q8_0.gguf")
    proc = subprocess.Popen(
        [LLAMA_SERVER, "-m", mpath, "--embeddings", "-t", "3", "-c", "1024", "--host", "127.0.0.1", "--port", "18081"],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
    )
    try:
        ok, load_s = wait_health(proc, 18081, 90)
        res["loaded"] = ok
        res["load_s"] = round(load_s, 2)
        if not ok:
            res["err"] = proc.stderr.read().decode("utf-8", errors="replace")[-400:]
            return res
        ps_p = psutil.Process(proc.pid)
        peak_rss = ps_p.memory_info().rss

        docs = [
            "Python FastAPI backend server for local AI orchestration",
            "Playwright browser automation and Windows UI control",
            "Hindi and English voice assistant with Piper text to speech",
            "SQLite vector database using sqlite-vec for RAG memory",
            "Cooking recipe for masala chai with ginger and cardamom",
        ]
        t0 = time.perf_counter()
        embs = []
        for d in docs:
            r = post_json("http://127.0.0.1:18081/v1/embeddings", {"model": "qwen3-emb", "input": d})
            embs.append(r["data"][0]["embedding"])
            peak_rss = max(peak_rss, ps_p.memory_info().rss)
        res["embed_5_docs_s"] = round(time.perf_counter() - t0, 3)
        res["dim"] = len(embs[0])

        # Repeatability + query similarity
        q = post_json("http://127.0.0.1:18081/v1/embeddings", {"model": "qwen3-emb", "input": "local vector memory database in SQLite"})["data"][0]["embedding"]
        q2 = post_json("http://127.0.0.1:18081/v1/embeddings", {"model": "qwen3-emb", "input": "local vector memory database in SQLite"})["data"][0]["embedding"]
        res["repeatability_cos"] = round(cosine(q, q2), 6)
        sims = [(round(cosine(q, e), 4), d[:45]) for d, e in zip(docs, embs)]
        sims.sort(reverse=True)
        res["top_matches"] = sims[:3]
        res["peak_rss_mb"] = round(peak_rss / (1024 ** 2), 1)
        res["status"] = "OK"
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        time.sleep(1.0)
    return res


def test_vision():
    avail = psutil.virtual_memory().available / (1024 ** 3)
    res = {"model": "Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf", "avail_ram_before_gb": round(avail, 2)}
    if avail < 3.0:
        res["status"] = "SKIPPED_LOW_RAM"
        return res
    img_path = os.path.join(BASE, "benchmarks", "test_img.png")
    make_test_png(img_path, 256, 256)
    with open(img_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")

    mpath = os.path.join(MODELS_DIR, "Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf")
    mmpath = os.path.join(MODELS_DIR, "mmproj-Qwen2.5-VL-3B-Instruct-Q8_0.gguf")
    proc = subprocess.Popen(
        [LLAMA_SERVER, "-m", mpath, "--mmproj", mmpath, "--no-mmproj-offload", "-t", "3", "-c", "2048", "--host", "127.0.0.1", "--port", "18081"],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
    )
    try:
        ok, load_s = wait_health(proc, 18081, 120)
        res["loaded"] = ok
        res["load_s"] = round(load_s, 2)
        if not ok:
            res["err"] = proc.stderr.read().decode("utf-8", errors="replace")[-400:]
            return res
        ps_p = psutil.Process(proc.pid)
        peak_rss = ps_p.memory_info().rss
        t0 = time.perf_counter()
        r = post_json("http://127.0.0.1:18081/v1/chat/completions", {
            "model": "qwen2.5-vl",
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": "Describe the two colors in this image briefly."},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                ],
            }],
            "max_tokens": 50,
            "temperature": 0.1,
        }, timeout=240)
        res["vision_resp_s"] = round(time.perf_counter() - t0, 2)
        peak_rss = max(peak_rss, ps_p.memory_info().rss)
        res["peak_rss_mb"] = round(peak_rss / (1024 ** 2), 1)
        res["vision_out"] = (r["choices"][0]["message"].get("content") or "")[:200]
        res["status"] = "OK"
    except Exception as e:
        res["status"] = "ERROR"
        res["err"] = str(e)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        time.sleep(1.0)
    return res


if __name__ == "__main__":
    out = {"embedding": test_embedding(), "vision": test_vision()}
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))
