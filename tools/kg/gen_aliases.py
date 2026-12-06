# -*- coding: utf-8 -*-
"""给高频导入症状批量生成口语别名。

为什么只做高频：「慢性咳嗽伴咳痰」这种被 3 个病引用的症状，
患者几乎不会用它的原话描述；而被 20 个以上病引用的（腹痛、乏力、恶心、发热），
每个都是主诉里必然出现的词，缺了别名整个候选池都会错。

口径：
- 每个症状一次调用，产出 5~8 个口语说法，不带标点、不超过 8 字
- 已经和现有 601 条别名撞车的直接丢弃（uk_alias 是全局唯一）
- 症状标准名本身不进别名表（`selectVocabulary` 已经按权重 1.00 收了，重复是冗余）
- 结果落 JSON，人工抽查后再决定哪些进 SQL
"""
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

DB = "mediquery_kgtest"
OUT = r"E:\JavaAIProject\_kg\aliases_auto.json"
MIN_DF = 20

PROMPT = """你是中文医疗问答系统的标注员。给你一个症状的规范名称，
请列出普通中国人（非医生）描述这个症状时最可能说的口语说法。

症状：{name}

要求：
1. 只输出口语说法，不要规范术语，不要解释
2. 每条 2-8 个字，不带标点符号
3. 5-8 条，按常见程度从高到低
4. 不要包含症状名本身
5. 一行一条，不要编号，不要任何前缀

输出："""


def sql(q):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "-N", "-B", "-e", q, DB],
                       capture_output=True)
    out = []
    for line in p.stdout.decode("utf-8", "replace").split("\n"):
        line = line.rstrip("\r")
        if line.strip():
            out.append(line.split("\t"))
    return out


def load_key():
    for line in io.open(r"E:\JavaAIProject\mediquery-demo\backend\.env", encoding="utf-8"):
        if line.startswith("AI_DASHSCOPE_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("no key")


def call(key, name, retries=3):
    body = {
        "model": "qwen-plus",
        "messages": [{"role": "user", "content": PROMPT.format(name=name)}],
        "temperature": 0.3,
        "max_tokens": 400,
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
                data=data, method="POST")
            req.add_header("Content-Type", "application/json; charset=utf-8")
            req.add_header("Authorization", "Bearer " + key)
            resp = urllib.request.urlopen(req, timeout=60)
            payload = json.loads(resp.read().decode("utf-8"))
            return payload["choices"][0]["message"]["content"]
        except Exception as e:
            if attempt == retries - 1:
                return "__ERROR__:%s" % e
            time.sleep(2 * (attempt + 1))


def parse(raw):
    out = []
    for line in raw.split("\n"):
        s = line.strip()
        s = re.sub(r"^[\d]+[\.、\)]\s*", "", s)
        s = re.sub(r"^[-*·]\s*", "", s)
        s = s.strip("「」『』\"'()（） ")
        if not s:
            continue
        if any(ch in s for ch in "，。、；：！？,.!?;:"):
            continue
        if not (2 <= len(s) <= 8):
            continue
        out.append(s)
    return out


def main():
    key = load_key()

    targets = sql(
        "SELECT s.id, s.name, COUNT(ds.illness_id) AS df FROM symptom s "
        "JOIN disease_symptom ds ON ds.symptom_id = s.id "
        "WHERE s.id >= 100000 GROUP BY s.id, s.name HAVING df >= %d ORDER BY df DESC" % MIN_DF)
    sys.stdout.buffer.write(("targets=%d\n" % len(targets)).encode("utf-8"))

    existing = set()
    for r in sql("SELECT alias FROM symptom_alias"):
        existing.add(r[0].strip())
    for r in sql("SELECT name FROM symptom"):
        existing.add(r[0].strip())

    result = {}
    errors = []
    for i, (sid, name, df) in enumerate(targets, start=1):
        raw = call(key, name)
        if raw.startswith("__ERROR__"):
            errors.append((sid, name, raw))
            continue
        cands = [c for c in parse(raw) if c != name]
        fresh, dropped = [], []
        for c in cands:
            if c in existing:
                dropped.append(c)
                continue
            existing.add(c)
            fresh.append(c)
        result[sid] = {"name": name, "df": int(df), "aliases": fresh, "dropped": dropped}
        if i % 25 == 0:
            sys.stdout.buffer.write(("  progress %d/%d\n" % (i, len(targets))).encode("utf-8"))
            io.open(OUT, "w", encoding="utf-8", newline="\n").write(
                json.dumps(result, ensure_ascii=False, indent=1))

    io.open(OUT, "w", encoding="utf-8", newline="\n").write(
        json.dumps(result, ensure_ascii=False, indent=1))
    total_alias = sum(len(v["aliases"]) for v in result.values())
    sys.stdout.buffer.write((
        "done symptoms=%d aliases=%d dropped=%d errors=%d\n"
        % (len(result), total_alias,
           sum(len(v["dropped"]) for v in result.values()), len(errors))).encode("utf-8"))
    for e in errors[:5]:
        sys.stdout.buffer.write((str(e) + "\n").encode("utf-8"))


main()
