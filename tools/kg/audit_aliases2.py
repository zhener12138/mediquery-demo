# -*- coding: utf-8 -*-
"""第二轮（宽口径）复核：只复核第一轮判 BAD 的那些。

第一轮用的是「宁可错删」的严口径，抽查发现它把一些确实成立的俗语也判成了 BAD
（「老是担心 → 焦虑」「嘴里有味 → 口臭」「吃一点就饱 → 食欲减退」）。
所以再问一遍，这次明确要求「门诊里能不能对上」，两轮都判 BAD 的才删。
"""
import io
import json
import subprocess
import time
import urllib.request

ROOT = r"E:\JavaAIProject"
DB = "mediquery"
IN = ROOT + r"\_kg\alias_audit.json"
OUT = ROOT + r"\_kg\alias_audit2.json"
BATCH = 40

PROMPT = """下面是若干条「患者的口语说法 → 医学症状名称」的对照表。
患者是在门诊口述自己的感受，用的是最朴素的日常话，不是医学术语。

请判断：这句话在门诊里，医生听到之后**能不能**把它理解成右边那个症状？
只要语义上对得上就答 OK —— 俗语、委婉说法、不完整的描述都算对得上，
不要因为「不够精确」「说法太宽」就判错。

只有当你确认这句话说的是**别的东西**（别的部位、别的症状）时，才答 BAD。

只输出每行的编号与结论，格式严格如下，不要解释、不要表头：
1|OK
2|BAD

对照表：
{table}
"""


def sql(q):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "--default-character-set=utf8mb4", "-N", "-B", "-e", q, DB],
                       capture_output=True)
    rows = []
    for line in p.stdout.decode("utf-8", "replace").split("\n"):
        line = line.rstrip("\r")
        if line.strip():
            rows.append(line.split("\t"))
    return rows


def load_key():
    for line in io.open(ROOT + r"\mediquery-demo\backend\.env", encoding="utf-8"):
        if line.startswith("AI_DASHSCOPE_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("no key")


def call(key, batch, retries=3):
    table = "\n".join("%d|%s|%s" % (i + 1, a, s) for i, (a, s) in enumerate(batch))
    body = {
        "model": "qwen-plus",
        "messages": [{"role": "user", "content": PROMPT.format(table=table)}],
        "temperature": 0.0,
        "max_tokens": 200,
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
                data=data, method="POST")
            req.add_header("Content-Type", "application/json; charset=utf-8")
            req.add_header("Authorization", "Bearer " + key)
            with urllib.request.urlopen(req, timeout=90) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            return payload["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLE001
            if attempt == retries - 1:
                return "__ERROR__:%s" % e
            time.sleep(3 * (attempt + 1))


def parse(raw):
    verdict = {}
    for line in raw.split("\n"):
        s = line.strip()
        if "|" not in s:
            continue
        left, right = s.split("|", 1)
        try:
            idx = int(left.strip())
        except ValueError:
            continue
        right = right.strip().upper()
        if right.startswith("OK"):
            verdict[idx] = "OK"
        elif right.startswith("BAD"):
            verdict[idx] = "BAD"
    return verdict


def main():
    d = json.load(io.open(IN, encoding="utf-8"))
    bad = [r for r in d["results"] if r["verdict"] == "BAD"]
    print("rechecking=%d" % len(bad))

    key = load_key()
    final = []
    keep_due_second = 0
    for start in range(0, len(bad), BATCH):
        chunk = bad[start:start + BATCH]
        raw = call(key, [(r["alias"], r["symptom"]) for r in chunk])
        if raw.startswith("__ERROR__"):
            for r in chunk:
                final.append({**r, "verdict2": "UNKNOWN"})
            print("  batch error: %s" % raw[:100], flush=True)
            continue
        verdict = parse(raw)
        for i, r in enumerate(chunk):
            v = verdict.get(i + 1, "UNKNOWN")
            if v == "OK":
                keep_due_second += 1
            final.append({**r, "verdict2": v})
        print("  %d/%d  second-pass OK=%d" % (start + len(chunk), len(bad), keep_due_second), flush=True)
        time.sleep(0.3)

    confirmed = [r for r in final if r["verdict2"] == "BAD"]
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"rechecked": len(bad), "confirmed_bad": len(confirmed),
                   "rescued": keep_due_second, "results": final}, f, ensure_ascii=False, indent=1)
    print("wrote %s  confirmed_bad=%d rescued=%d" % (OUT, len(confirmed), keep_due_second))


if __name__ == "__main__":
    main()
