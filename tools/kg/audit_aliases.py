# -*- coding: utf-8 -*-
"""审计 C 方案用 LLM 生成的口语别名：把「口语说法」和它挂的「症状名称」逐条对照，
判出哪些是错挂（例：乳房无缘无故流水 → 发育性骨盆异常）。

只跑可疑子集：权重 0.85（LLM 统一权重）且与症状名没有任何共同字。
共同字的那些是靠词形相近挂上去的，正确率高得多；权重不是 0.85 的是人工逐条写的。

用法：
    py audit_aliases.py            # 只审计，结果写 _kg/alias_audit.json
    py audit_aliases.py --apply    # 审计后把 BAD 的从库里删掉（并打印删除条数）
"""
import io
import json
import subprocess
import sys
import time
import urllib.request

ROOT = r"E:\JavaAIProject"
DB = "mediquery"
OUT = ROOT + r"\_kg\alias_audit.json"
BATCH = 40

PROMPT = """下面是若干条「患者的口语说法 → 它被归类成的医学症状名称」对照表。
请逐条判断：患者说左边这句话时，在问诊语境下能不能理解为他在描述右边那个症状。

判断标准：
- 只有当你确信这句话确实是在说那个症状时，才答 OK。
- 只要这句话说的明显是别的东西（别的部位、别的症状、别的病），就答 BAD。
- 不要因为「也许有关联」就放水；这类别名会直接影响分诊结果，宁可错删。

只输出每行的编号与结论，格式严格如下，不要任何解释、不要表头：
1|OK
2|BAD
3|OK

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


def parse(raw, size):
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
    apply_mode = "--apply" in sys.argv

    rows = sql("""
        SELECT a.id, a.alias, s.name
        FROM symptom_alias a JOIN symptom s ON s.id = a.symptom_id
        WHERE a.weight = 0.85
          AND a.alias NOT REGEXP CONCAT('[', REPLACE(REPLACE(s.name,'[',''),']',''), ']')
        ORDER BY a.id
    """)
    print("candidates=%d" % len(rows))

    key = load_key()
    results = []
    bad = []
    unknown = 0
    for start in range(0, len(rows), BATCH):
        chunk = rows[start:start + BATCH]
        pairs = [(r[1], r[2]) for r in chunk]
        raw = call(key, pairs)
        if raw.startswith("__ERROR__"):
            unknown += len(chunk)
            print("batch %d error: %s" % (start // BATCH + 1, raw[:120]))
            continue
        verdict = parse(raw, len(chunk))
        for i, r in enumerate(chunk):
            v = verdict.get(i + 1, "UNKNOWN")
            if v == "UNKNOWN":
                unknown += 1
            results.append({"id": int(r[0]), "alias": r[1], "symptom": r[2], "verdict": v})
            if v == "BAD":
                bad.append(int(r[0]))
        done = min(start + BATCH, len(rows))
        print("  audited %d/%d (bad=%d unknown=%d)" % (done, len(rows), len(bad), unknown), flush=True)
        time.sleep(0.3)

    with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"candidates": len(rows), "bad": len(bad), "unknown": unknown,
                   "results": results}, f, ensure_ascii=False, indent=1)
    print("wrote %s  bad=%d unknown=%d" % (OUT, len(bad), unknown))

    if apply_mode and bad:
        for start in range(0, len(bad), 500):
            chunk = bad[start:start + 500]
            sql("DELETE FROM symptom_alias WHERE id IN (%s);" % ",".join(str(x) for x in chunk))
        left = sql("SELECT COUNT(*) FROM symptom_alias")[0][0]
        print("deleted=%d  remaining aliases=%s" % (len(bad), left))


if __name__ == "__main__":
    main()
