# -*- coding: utf-8 -*-
"""离线复刻检索链路，比较「导入语料」应该怎么参与排序。

背景：把 8800 条公开语料灌进库里之后，召回质量明显退化 ——
「我最近总睡不着」返回了 甲醇中毒 / 羰基镍中毒，而正确答案失眠障碍掉出前 3。
原因是三条结构性缺陷，这个脚本用数据逐条验证并比较几种改法：

  缺陷 1  导入边权重统一 1.00，人工精修边是 0.5~0.95
          → 任何导入疾病只要命中同一个症状，分数必然压过人工精修的那个病。
  缺陷 2  8800 个病里 88 个都挂「失眠」，且权重 idf 完全相同
          → 前 3 名是 88 个同分病里 id 最小的三个，等于随机。
  缺陷 3  数据集 49 个症状名与已有别名撞车（心悸 / 心慌）
          → 一句话同时命中两个症状，给挂了两条边的病翻倍加分。

比较的四种排法：
  V0  现状：SUM(weight * idf)
  V1  BM25 文档长度归一：按该病挂了几个症状做长度惩罚
  V2  V1 再要求「导入疾病至少命中 2 个不同症状」才进候选
  V3  分层：人工精修层（id < 200000）优先，该层空才看导入层

判据用现成的 94 条评测集，Recall@3 与 MRR 一起看。
"""
import io
import json
import math
import subprocess
import sys
import collections

DB = "mediquery_kgtest"
CASES = r"E:\JavaAIProject\mediquery-demo\backend\src\test\resources\eval\retrieval-cases.json"
OUT = r"E:\JavaAIProject\_kg\variant_eval.txt"

NEGATIONS = ["没有", "没", "不", "无", "否认", "未", "从未"]
DOUBLE_NEG = ["不排除", "无法排除", "不能排除", "难以排除", "不否认", "未排除"]
PUNCT = "，。、；！？,.!?;：\n\r "
NEG_WINDOW = 5
CURATED_MAX_ID = 200000


def sql(q):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "-N", "-B", "-e", q, DB],
                       capture_output=True)
    # 必须去掉行尾的 \r：mysql 在 Windows 上按 CRLF 输出，
    # 不去掉的话每个词表项都带着 \r，text.find(token) 永远找不到，
    # 整个复刻会静默变成「所有用例都 0 命中」。
    out = []
    for line in p.stdout.decode("utf-8", "replace").split("\n"):
        line = line.rstrip("\r")
        if line.strip():
            out.append(line.split("\t"))
    return out


def load_vocabulary():
    """名字权重 1.00，别名按表里的 weight。"""
    rows = sql("SELECT s.id, s.name, 1.00 FROM symptom s WHERE s.status=1 "
               "UNION ALL SELECT a.symptom_id, a.alias, a.weight FROM symptom_alias a "
               "JOIN symptom s ON s.id=a.symptom_id WHERE s.status=1")
    vocab = []
    for r in rows:
        sid, text, w = int(r[0]), r[1], float(r[2])
        if text and text.strip():
            vocab.append((sid, text.strip(), w))
    vocab.sort(key=lambda t: (-len(t[1]), -t[2]))
    return vocab


def is_negated(text, idx):
    start = max(0, idx - NEG_WINDOW)
    window = text[start:idx]
    cut = -1
    for i, ch in enumerate(window):
        if ch in PUNCT:
            cut = i
    if cut >= 0:
        window = window[cut + 1:]
    stripped = window
    for d in DOUBLE_NEG:
        stripped = stripped.replace(d, "")
    return any(n in stripped for n in NEGATIONS)


def normalize(text, vocab):
    if not text:
        return []
    taken = [False] * len(text)
    hits = {}
    denied = {}
    for sid, token, weight in vocab:
        start = 0
        matched = False
        while True:
            idx = text.find(token, start)
            if idx < 0:
                break
            end = idx + len(token)
            if not any(taken[idx:end]):
                for i in range(idx, end):
                    taken[i] = True
                matched = True
                bucket = denied if is_negated(text, idx) else hits
                if sid not in bucket or weight > bucket[sid]:
                    bucket[sid] = weight
            start = idx + 1
        # 精确没中就试松散：这个脚本只做精确，松散对结论影响见下
    for sid in hits:
        denied.pop(sid, None)
    return sorted(hits.keys())


def main():
    vocab = load_vocabulary()
    names = {int(r[0]): r[1] for r in sql("SELECT id, name FROM illness WHERE status=1 AND deleted=0")}
    total = len(names)

    edges = collections.defaultdict(list)   # symptom_id -> [(illness_id, weight)]
    own = collections.Counter()             # illness_id -> 该病挂了多少症状
    for r in sql("SELECT illness_id, symptom_id, weight FROM disease_symptom"):
        iid, sid, w = int(r[0]), int(r[1]), float(r[2])
        if iid in names:
            edges[sid].append((iid, w))
            own[iid] += 1
    df = {sid: len(v) for sid, v in edges.items()}
    idf = {sid: math.log((total + 1) / (d + 1)) + 1 for sid, d in df.items()}
    avgdl = (sum(own.values()) / len(own)) if own else 1.0

    cases = json.load(io.open(CASES, encoding="utf-8"))
    variants = ["V0", "V1", "V2", "V3", "V4", "V5", "V6"]

    res = {v: {"hit": 0, "rr": 0.0, "n": 0} for v in variants}
    lines = []
    lines.append("语料：%d 病 / %d 症状 / %d 边 / avgdl=%.2f" % (total, len(edges), sum(df.values()), avgdl))
    lines.append("")

    for c in cases:
        expect = c.get("expectDiseases") or []
        if not expect:
            continue
        sids = normalize(c["complaint"], vocab)
        per_variant = {}

        for v in variants:
            ranked = rank(v, sids, edges, idf, own, avgdl)
            per_variant[v] = ranked

            pos = 0
            for i, iid in enumerate(ranked[:5], start=1):
                if names.get(iid) in expect:
                    pos = i
                    break
            hit = pos > 0 and pos <= 3
            r = res[v]
            r["n"] += 1
            r["hit"] += 1 if hit else 0
            r["rr"] += (1.0 / pos) if pos else 0.0

        lines.append("%-5s %-3s %-46s" % (c["id"], len(sids), c["complaint"][:44]))
        lines.append("      期望 %s" % "/".join(expect))
        for v in variants:
            top = [names.get(x, "?" + str(x))[:14] for x in per_variant[v][:3]]
            ok = any(names.get(x) in expect for x in per_variant[v][:3])
            lines.append("      %s %s %s" % (v, "OK " if ok else ".. ", " | ".join(top)))
        lines.append("")

    lines.append("=" * 96)
    lines.append("%-4s %12s %8s" % ("变体", "Recall@3", "MRR"))
    for v in variants:
        r = res[v]
        lines.append("%-4s %6.1f%% (%2d/%2d)  %.3f" % (
            v, 100.0 * r["hit"] / r["n"], r["hit"], r["n"], r["rr"] / r["n"]))

    text = "\n".join(lines)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(text)
    sys.stdout.buffer.write("\n".join(lines[-6:]).encode("utf-8"))
    sys.stdout.buffer.write(("\nreport -> " + OUT).encode("utf-8"))


def rank(variant, sids, edges, idf, own, avgdl):
    if not sids:
        return []
    agg = {}
    matched = collections.defaultdict(int)
    for sid in sids:
        f = idf.get(sid, 1.0)
        for iid, w in edges.get(sid, ()):
            matched[iid] += 1
            agg[iid] = agg.get(iid, 0.0) + w * f

    if variant == "V0":
        key = lambda iid: agg[iid]
    elif variant == "V1":
        key = lambda iid: agg[iid] * bm25_norm(own[iid], avgdl)
    elif variant == "V2":
        key = lambda iid: (agg[iid] * bm25_norm(own[iid], avgdl)
                           if iid < CURATED_MAX_ID or matched[iid] >= 2 else -1)
    elif variant == "V4":
        # V3 的基础上，导入层内部也要求命中 >=2 才算候选
        pass
    elif variant == "V5":
        # 分层 + 导入层要求 2 命中 + 覆盖度（命中数/该病症状数）
        pass
    else:  # V6
        pass

    if variant == "V3":
        first = [i for i in agg if i < CURATED_MAX_ID]
        pool = first if first else list(agg)
        return sorted(pool, key=lambda i: -agg[i])[:5]

    if variant == "V4":
        first = sorted([i for i in agg if i < CURATED_MAX_ID], key=lambda i: -agg[i])
        second = sorted([i for i in agg if i >= CURATED_MAX_ID and matched[i] >= 2],
                        key=lambda i: -agg[i])
        return (first + second)[:5]

    if variant == "V5":
        def cov(i):
            return matched[i] / max(own.get(i, 1), 1)
        first = sorted([i for i in agg if i < CURATED_MAX_ID],
                       key=lambda i: (-agg[i], -cov(i)))
        second = sorted([i for i in agg if i >= CURATED_MAX_ID and matched[i] >= 2],
                        key=lambda i: (-cov(i), -agg[i]))
        return (first + second)[:5]

    if variant == "V6":
        # 只按覆盖度排，不区分层
        def cov2(i):
            return matched[i] / max(own.get(i, 1), 1)
        return sorted(agg, key=lambda i: (-cov2(i), -agg[i]))[:5]

    # V0/V1/V2 走通用路径：按 key 降序，V2 把不达标的（key<0）剔掉
    ranked = sorted(agg, key=key, reverse=True)
    return [i for i in ranked if not (variant == "V2" and key(i) < 0)][:5]


def bm25_norm(doclen, avgdl, k1=1.2, b=0.75):
    if doclen <= 0:
        return 0.0
    return (k1 + 1) / (1 + k1 * (1 - b + b * doclen / avgdl))


main()
