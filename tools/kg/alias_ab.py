# -*- coding: utf-8 -*-
"""A/B：口语别名到底帮忙还是帮倒忙。

三组对照（排序固定用 W2 分层拼接，避免混入第二个变量）：
  只有标准名（词表 = symptom.name）
  标准名 + 原有 601 条人工别名
  标准名 + 全部 2634 条（人工 601 + 生成 2033）

如果第三组比第二组差，说明模型生成的口语说法把噪声也一并放大了，
需要收紧（提高 weight 门槛 / 只保留高频症状的别名）。
"""
import io
import json
import math
import subprocess
import sys
import collections

DB = "mediquery_kgtest"
CASES = r"E:\JavaAIProject\mediquery-demo\backend\src\test\resources\eval\retrieval-cases.json"
OUT = r"E:\JavaAIProject\_kg\alias_ab.txt"

NEGATIONS = ["没有", "没", "不", "无", "否认", "未", "从未"]
DOUBLE_NEG = ["不排除", "无法排除", "不能排除", "难以排除", "不否认", "未排除"]
PUNCT = "，。、；！？,.!?;：\n\r "


def sql(q):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "-N", "-B", "-e", q, DB],
                       capture_output=True)
    out = []
    for line in p.stdout.decode("utf-8", "replace").split("\n"):
        line = line.rstrip("\r")
        if line.strip():
            out.append(line.split("\t"))
    return out


def vocab(kind):
    if kind == "name":
        rows = sql("SELECT id, name, 1.00 FROM symptom WHERE status=1")
    elif kind == "manual":
        rows = sql("SELECT id, name, 1.00 FROM symptom WHERE status=1 "
                   "UNION ALL SELECT symptom_id, alias, weight FROM symptom_alias WHERE weight>0.85")
    else:
        rows = sql("SELECT id, name, 1.00 FROM symptom WHERE status=1 "
                   "UNION ALL SELECT symptom_id, alias, weight FROM symptom_alias")
    v = [(int(r[0]), r[1].strip(), float(r[2])) for r in rows if r[1] and r[1].strip()]
    v.sort(key=lambda t: (-len(t[1]), -t[2]))
    return v


def negated(text, idx):
    st = max(0, idx - 5)
    w = text[st:idx]
    cut = -1
    for i, ch in enumerate(w):
        if ch in PUNCT:
            cut = i
    if cut >= 0:
        w = w[cut + 1:]
    for d in DOUBLE_NEG:
        w = w.replace(d, "")
    return any(n in w for n in NEGATIONS)


def normalize(text, voc):
    if not text:
        return []
    taken = [False] * len(text)
    hits, deny = {}, {}
    for sid, tok, wt in voc:
        i = 0
        while True:
            idx = text.find(tok, i)
            if idx < 0:
                break
            end = idx + len(tok)
            if not any(taken[idx:end]):
                for k in range(idx, end):
                    taken[k] = True
                b = deny if negated(text, idx) else hits
                if sid not in b or wt > b[sid]:
                    b[sid] = wt
            i = idx + 1
    for sid in hits:
        deny.pop(sid, None)
    return sorted(hits)


def build():
    names, src = {}, {}
    for r in sql("SELECT id, name, data_source FROM illness WHERE status=1 AND deleted=0"):
        names[int(r[0])] = r[1]
        src[int(r[0])] = r[2]
    edges = collections.defaultdict(list)
    for r in sql("SELECT symptom_id, illness_id, weight FROM disease_symptom"):
        edges[int(r[0])].append((int(r[1]), float(r[2])))
    return names, src, edges


def rank(sids, edges, idf, src):
    if not sids:
        return []
    agg = collections.defaultdict(float)
    matched = collections.defaultdict(int)
    for sid in sids:
        f = idf.get(sid, 1.0)
        for iid, wt in edges.get(sid, ()):
            matched[iid] += 1
            agg[iid] += wt * f
    cur = sorted([i for i in agg if src.get(i) == "curated"], key=lambda i: -agg[i])
    imp = sorted([i for i in agg if src.get(i) != "curated" and matched[i] >= 2],
                 key=lambda i: -agg[i])
    return (cur + imp)[:3]


def evaluate(voc, cases, names, src, edges, idf):
    hit = rr = n = 0
    for c in cases:
        exp = c.get("expectDiseases") or []
        if not exp:
            continue
        top = rank(normalize(c["complaint"], voc), edges, idf, src)
        pos = 0
        for i, iid in enumerate(top, start=1):
            if names.get(iid) in exp:
                pos = i
                break
        n += 1
        hit += 1 if pos else 0
        rr += (1.0 / pos) if pos else 0.0
    return 100.0 * hit / n, hit, n, rr / n


def main():
    cases = json.load(io.open(CASES, encoding="utf-8"))
    names, src, edges = build()
    total = len(names)
    idf = {sid: math.log((total + 1) / (len(v) + 1)) + 1 for sid, v in edges.items()}

    lines = []
    lines.append("%-12s %-6s %8s %s" % ("词表", "条数", "Recall@3", "MRR"))
    for kind, label in (("name", "仅标准名"), ("manual", "人工别名"), ("all", "全部别名")):
        voc = vocab(kind)
        pc, h, n, mrr = evaluate(voc, cases, names, src, edges, idf)
        lines.append("%-12s %-6d %5.1f%% (%2d/%2d) %8.3f" % (label, len(voc), pc, h, n, mrr))

    text = "\n".join(lines)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(text)
    sys.stdout.buffer.write(text.encode("utf-8"))


main()
