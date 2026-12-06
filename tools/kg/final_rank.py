# -*- coding: utf-8 -*-
"""在「已灌入 8826 病 + 2033 条口语别名」的真实临时库上，
定稿分层排序的具体形式。

四个候选（都基于 idf 加权分）：

W1 硬分层  人工层有任何候选就只用人工层，导入层只在人工层空时兜底
W2 拼接    人工层全部 + 导入层(命中>=2)，合起来取前 3
W3 限额    人工层最多占 2 个位置，剩下 1 个留给导入层(命中>=2)
W4 拼接@   同 W2，但导入层要求命中>=2 且分数不低于人工层第 1 名的一半

评测口径与 RetrievalEvalTest 一致：Recall@3 / MRR / 科室一致（榜首）。
另外单列「91 条库里没有的病」子集的表现 —— 那才是扩库的意义所在。
"""
import io
import json
import math
import subprocess
import sys
import collections

DB = "mediquery_kgtest"
CASES = r"E:\JavaAIProject\mediquery-demo\backend\src\test\resources\eval\retrieval-cases.json"
OUT = r"E:\JavaAIProject\_kg\final_rank.txt"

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


def load_vocab():
    rows = sql("SELECT s.id, s.name, 1.00 FROM symptom s WHERE s.status=1 "
               "UNION ALL SELECT a.symptom_id, a.alias, a.weight FROM symptom_alias a "
               "JOIN symptom s ON s.id=a.symptom_id WHERE s.status=1")
    v = [((int(r[0])), r[1].strip(), float(r[2])) for r in rows if r[1] and r[1].strip()]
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


def normalize(text, vocab):
    if not text:
        return []
    taken = [False] * len(text)
    hits, deny = {}, {}
    for sid, tok, w in vocab:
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
                if sid not in b or w > b[sid]:
                    b[sid] = w
            i = idx + 1
    for sid in hits:
        deny.pop(sid, None)
    return sorted(hits)


def build():
    names, src, dept = {}, {}, {}
    for r in sql("SELECT id, name, data_source, category_id FROM illness WHERE status=1 AND deleted=0"):
        i = int(r[0])
        names[i] = r[1]
        src[i] = r[2]
        dept[i] = int(r[3])
    edges = collections.defaultdict(list)
    for r in sql("SELECT symptom_id, illness_id, weight FROM disease_symptom"):
        edges[int(r[0])].append((int(r[1]), float(r[2])))
    dmap = collections.defaultdict(list)
    for r in sql("SELECT illness_id, department FROM disease_department ORDER BY priority ASC"):
        dmap[int(r[0])].append(r[1])
    return names, src, dept, edges, dmap


def rank(w, sids, edges, idf, src):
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

    if w == "W1":
        return (cur if cur else imp)[:3]
    if w == "W2":
        return (cur + imp)[:3]
    if w == "W3":
        return (cur[:2] + imp)[:3]
    # W4
    if cur and imp:
        floor = agg[cur[0]] * 0.5
        imp = [i for i in imp if agg[i] >= floor]
    return (cur + imp)[:3]


def coverage(dmap, iid):
    ds = dmap.get(iid) or []
    return ds[0] if ds else None


def evaluate(w, vocab, cases, names, src, edges, idf, dmap):
    hit = rr = dept_ok = n = badge = 0
    new_hit = new_n = 0
    for c in cases:
        exp = c.get("expectDiseases") or []
        if not exp:
            continue
        top = rank(w, normalize(c["complaint"], vocab), edges, idf, src)
        pos = 0
        for i, iid in enumerate(top, start=1):
            if names.get(iid) in exp:
                pos = i
                break
        depts = c.get("expectDepartments") or []
        top_dept = coverage(dmap, top[0]) if top else None
        n += 1
        hit += 1 if pos else 0
        rr += (1.0 / pos) if pos else 0.0
        dept_ok += 1 if (depts and top_dept in depts) else 0
        badge += 1 if (depts and top_dept) else 0
        if c.get("note") and "扩展" in c["note"]:
            new_n += 1
            new_hit += 1 if pos else 0
    return (100.0 * hit / n, hit, n, rr / n,
            100.0 * dept_ok / badge if badge else 0.0, dept_ok, badge)


def main():
    cases = json.load(io.open(CASES, encoding="utf-8"))
    vocab = load_vocab()
    names, src, _dept, edges, dmap = build()
    total = len(names)
    idf = {sid: math.log((total + 1) / (len(v) + 1)) + 1 for sid, v in edges.items()}

    lines = ["语料：%d 病（人工 %d / 导入 %d）" % (
        total, sum(1 for v in src.values() if v == "curated"),
        sum(1 for v in src.values() if v != "curated")), ""]
    lines.append("%-4s %-20s %8s %s" % ("方案", "Recall@3", "MRR", "科室一致"))
    for w in ("W1", "W2", "W3", "W4"):
        pc, h, n, mrr, dc, dh, db = evaluate(w, vocab, cases, names, src, edges, idf, dmap)
        lines.append("%-4s %5.1f%% (%2d/%2d) %10.3f   %5.1f%% (%2d/%2d)"
                     % (w, pc, h, n, mrr, dc, dh, db))

    text = "\n".join(lines)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(text)
    sys.stdout.buffer.write(text.encode("utf-8"))


main()
