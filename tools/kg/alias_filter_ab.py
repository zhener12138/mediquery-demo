# -*- coding: utf-8 -*-
"""生成的别名里有一类「只有程度、没有实体」的脏数据，实测抓到了现行犯：

    「疼得厉害」被挂到了「脓肿」上。于是患者说「头疼得厉害」，
    归一化把它认成「疼得厉害 → 脓肿」，脓肿这个几乎没人得的病直接顶到第一。

同类还有「肿得厉害 / 胀得难受 / 老是疼 / 一直疼 / 痒得不行」——
这些短语描述的是**程度**，不是**部位或性质**，任何症状都能套用。
把它们当别名，等于给某个随机症状开了一个能偷走任何主诉的后门。

这里验证两件事，都用同一份 8826 病的库与同一套评测：
  R1 只剔除含程度补语的（得厉害/得难受/得不行/得要命/得很）
  R2 再剔除「程度副词 + 单个感觉词」的纯程度短语（很疼/特别痒/有点晕/老是疼）
"""
import io
import json
import math
import re
import subprocess
import sys
import collections

DB = "mediquery_kgtest"
CASES = r"E:\JavaAIProject\mediquery-demo\backend\src\test\resources\eval\retrieval-cases.json"
OUT = r"E:\JavaAIProject\_kg\alias_filter.txt"

NEGATIONS = ["没有", "没", "不", "无", "否认", "未", "从未"]
DOUBLE_NEG = ["不排除", "无法排除", "不能排除", "难以排除", "不否认", "未排除"]
PUNCT = "，。、；！？,.!?;：\n\r "

DEGREE = re.compile(r"得(厉害|难受|要命|不行|很|够呛)|得很")
ADVERB = re.compile(r"^(很|特别|非常|超级|有点|有些|比较|老是|总是|一直|老是|总是)")
FEEL = re.compile(r"^(疼|痛|痒|胀|麻|酸|累|乏|晕|烧|肿|咳|喘|吐|拉|病|热|冷|干|堵|闷)$")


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
    rows = sql("SELECT id, name, 1.00, 0 FROM symptom WHERE status=1 "
               "UNION ALL SELECT symptom_id, alias, weight, 1 FROM symptom_alias")
    v = []
    for r in rows:
        a = r[1].strip()
        if not a:
            continue
        gen = r[3] == "1" and abs(float(r[2]) - 0.85) < 1e-9
        if kind in ("R1", "R2") and gen and DEGREE.search(a):
            continue
        if kind == "R2" and gen and ADVERB.match(a) and FEEL.match(a[len(ADVERB.match(a).group(0)):] if ADVERB.match(a) else ""):
            continue
        v.append((int(r[0]), a, float(r[2])))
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

    lines = ["%-6s %-6s %-8s %s" % ("过滤", "词表", "Recall@3", "MRR")]
    for kind, label in (("all", "不过滤"), ("R1", "剔程度补语"), ("R2", "再剔纯程度短语")):
        voc = vocab(kind)
        pc, h, n, mrr = evaluate(voc, cases, names, src, edges, idf)
        lines.append("%-6s %-6d %5.1f%% (%2d/%2d) %8.3f" % (label, len(voc), pc, h, n, mrr))

    text = "\n".join(lines)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(text)
    sys.stdout.buffer.write(text.encode("utf-8"))


main()
