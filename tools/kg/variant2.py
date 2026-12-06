# -*- coding: utf-8 -*-
"""两个补充实验，为 Java 侧改造定稿。

实验 1：给 72 条同名（人工精修）疾病补数据集症状边。
        现在这些病一条数据集边都没拿到（import_kg 按名字跳过），
        但它们在数据集里是有症状列表的。
        判断：补上之后召回变好，还是被稀释。

实验 2：在分层方案上比较三种次要排序键
        V3 = 导入层只按 SUM(weight*idf)
        V5 = 导入层只按覆盖度 matched/own
        V7 = 导入层只按命中数 matched
        （主层「人工精修优先」三种都一样）

分层口径与 variant_eval.py 一致：id < 200000 是人工精修层。
"""
import io
import json
import math
import subprocess
import sys
import collections

DB = "mediquery_kgtest"
CASES = r"E:\JavaAIProject\mediquery-demo\backend\src\test\resources\eval\retrieval-cases.json"
OUT = r"E:\JavaAIProject\_kg\variant2.txt"
CURATED_MAX_ID = 200000

NEGATIONS = ["没有", "没", "不", "无", "否认", "未", "从未"]
DOUBLE_NEG = ["不排除", "无法排除", "不能排除", "难以排除", "不否认", "未排除"]
PUNCT = "，。、；！？,.!?;：\n\r "


def sql(q, db=DB):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "-N", "-B", "-e", q, db],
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
    v = []
    for r in rows:
        if r[1] and r[1].strip():
            v.append((int(r[0]), r[1].strip(), float(r[2])))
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
    names = {}
    for r in sql("SELECT id, name FROM illness WHERE status=1 AND deleted=0"):
        names[int(r[0])] = r[1]
    edges = collections.defaultdict(list)
    for r in sql("SELECT symptom_id, illness_id, weight FROM disease_symptom"):
        edges[int(r[0])].append((int(r[1]), float(r[2])))
    own = collections.Counter()
    for r in sql("SELECT illness_id, COUNT(*) FROM disease_symptom GROUP BY illness_id"):
        own[int(r[0])] = int(r[1])
    return names, edges, own


def usable(s):
    if not s:
        return False
    if not (2 <= len(s) <= 12):
        return False
    if "..." in s or "\u2026" in s:
        return False
    if any(c in s for c in "，。、；："):
        return False
    if any(c.isdigit() for c in s):
        return False
    return True


def backfill_same_name_edges():
    """给同名（id<200000）疾病补数据集症状边。

    只补「症状名在库里已有」的边 —— 新症状不在这里造，
    因为新症状名需要走 import_kg 的完整过滤，不能绕过。
    """
    raw = io.open(r"E:\JavaAIProject\_kg\medical_full.json", "rb").read().decode("utf-8", "replace")
    by = {}
    for line in raw.split("\n"):
        line = line.strip().rstrip(",")
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        if isinstance(o, dict) and o.get("name"):
            by.setdefault(o["name"].strip(), o)

    curated = {int(r[0]): r[1] for r in sql(
        "SELECT id, name FROM illness WHERE id < %d" % CURATED_MAX_ID)}
    sym_id = {}
    for r in sql("SELECT id, name FROM symptom"):
        sym_id[r[1].strip()] = int(r[0])
    have = set(tuple(map(int, r)) for r in sql("SELECT illness_id, symptom_id FROM disease_symptom"))

    rows = []
    for iid, nm in curated.items():
        rec = by.get(nm)
        if not rec:
            continue
        for s in (rec.get("symptom") or []):
            s = (s or "").strip()
            if not usable(s):
                continue
            sid = sym_id.get(s)
            if sid is None or (iid, sid) in have:
                continue
            have.add((iid, sid))
            rows.append((iid, sid))

    CHUNK = 200
    for st in range(0, len(rows), CHUNK):
        part = rows[st:st + CHUNK]
        vals = ",".join("(" + str(a) + "," + str(b) + ",1.00,0,0)" for a, b in part)
        sql("INSERT INTO disease_symptom (illness_id, symptom_id, weight, is_cardinal, is_red_flag) VALUES " + vals)
    return len(rows)


def rank(variant, sids, edges, idf, own):
    if not sids:
        return []
    agg = collections.defaultdict(float)
    matched = collections.defaultdict(int)
    for sid in sids:
        f = idf.get(sid, 1.0)
        for iid, w in edges.get(sid, ()):
            matched[iid] += 1
            agg[iid] += w * f

    def cov(i):
        return matched[i] / max(own.get(i, 1), 1)

    first = sorted([i for i in agg if i < CURATED_MAX_ID], key=lambda i: -agg[i])
    cand = [i for i in agg if i >= CURATED_MAX_ID and matched[i] >= 2]
    if variant == "V3":
        second = sorted(cand, key=lambda i: -agg[i])
    elif variant == "V5":
        second = sorted(cand, key=lambda i: (-cov(i), -agg[i]))
    else:
        second = sorted(cand, key=lambda i: (-matched[i], -agg[i]))
    return (first + second)[:3]


def evaluate(vocab, cases, names, edges, own):
    total = len(names)
    idf = {sid: math.log((total + 1) / (len(v) + 1)) + 1 for sid, v in edges.items()}
    res = {}
    for v in ("V3", "V5", "V7"):
        hit, rr, n = 0, 0.0, 0
        for c in cases:
            exp = c.get("expectDiseases") or []
            if not exp:
                continue
            top = rank(v, normalize(c["complaint"], vocab), edges, idf, own)
            pos = 0
            for i, iid in enumerate(top, start=1):
                if names.get(iid) in exp:
                    pos = i
                    break
            n += 1
            hit += 1 if pos else 0
            rr += (1.0 / pos) if pos else 0.0
        res[v] = (100.0 * hit / n, hit, n, rr / n)
    return res


def main():
    cases = json.load(io.open(CASES, encoding="utf-8"))
    vocab = load_vocab()

    names, edges, own = build()
    before = evaluate(vocab, cases, names, edges, own)

    added = backfill_same_name_edges()
    names, edges, own = build()
    after = evaluate(vocab, cases, names, edges, own)

    lines = ["同名病补数据集边：新增 %d 条边" % added, ""]
    lines.append("%-10s %-6s %-22s %8s" % ("阶段", "变体", "Recall@3", "MRR"))
    for label, r in (("补边前", before), ("补边后", after)):
        for v in ("V3", "V5", "V7"):
            pc, h, n, mrr = r[v]
            lines.append("%-10s %-6s %5.1f%% (%2d/%2d) %10.3f" % (label, v, pc, h, n, mrr))
    text = "\n".join(lines)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(text)
    sys.stdout.buffer.write(text.encode("utf-8"))


main()
