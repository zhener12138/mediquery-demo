# -*- coding: utf-8 -*-
"""剩下的失败与科室不一致，逐条看清原因。"""
import io
import json
import math
import subprocess
import sys
import collections

DB = "mediquery_kgtest"
CASES = r"E:\JavaAIProject\mediquery-demo\backend\src\test\resources\eval\retrieval-cases.json"
OUT = r"E:\JavaAIProject\_kg\remaining.txt"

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


def main():
    cases = json.load(io.open(CASES, encoding="utf-8"))
    voc = load_vocab()

    names, src, cat = {}, {}, {}
    for r in sql("SELECT id, name, data_source, category_id FROM illness WHERE status=1 AND deleted=0"):
        i = int(r[0])
        names[i], src[i], cat[i] = r[1], r[2], int(r[3])
    edges = collections.defaultdict(list)
    for r in sql("SELECT symptom_id, illness_id, weight FROM disease_symptom"):
        edges[int(r[0])].append((int(r[1]), float(r[2])))
    dmap = collections.defaultdict(list)
    for r in sql("SELECT illness_id, department FROM disease_department ORDER BY illness_id, priority"):
        dmap[int(r[0])].append(r[1])
    catname = {int(r[0]): r[1] for r in sql("SELECT id, name FROM illness_category")}
    symname = {int(r[0]): r[1] for r in sql("SELECT id, name FROM symptom")}

    total = len(names)
    idf = {sid: math.log((total + 1) / (len(v) + 1)) + 1 for sid, v in edges.items()}

    lines = []
    for c in cases:
        exp = c.get("expectDiseases") or []
        if not exp:
            continue
        sids = normalize(c["complaint"], voc)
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
        top = (cur + imp)[:3]
        pos = 0
        for i, iid in enumerate(top, start=1):
            if names.get(iid) in exp:
                pos = i
                break
        depts = c.get("expectDepartments") or []
        top_dept = (dmap.get(top[0]) or [None])[0] if top else None
        dept_ok = bool(depts) and top_dept in depts

        if pos and dept_ok:
            continue
        lines.append("")
        lines.append("[%s] %s" % (c["id"], c["complaint"]))
        lines.append("   期望: %s / 科室 %s" % ("、".join(exp), "、".join(depts) or "-"))
        lines.append("   命中症状: %s" % "、".join(symname.get(s, str(s)) for s in sids[:12]) or "（空）")
        for i, iid in enumerate(top, start=1):
            flag = "✓" if names.get(iid) in exp else " "
            ds = dmap.get(iid) or []
            lines.append("   %s #%d %-16s [%s] score=%.2f matched=%d 科室=%s"
                         % (flag, i, names.get(iid), src.get(iid), agg[iid], matched[iid],
                            " / ".join(ds[:3]) or catname.get(cat.get(iid), "-")))
        if not top:
            lines.append("   （无任何候选）")

    text = "\n".join(lines)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(text)
    sys.stdout.buffer.write(("失败/科室不符用例数=%d\n" % text.count("\n[")).encode())
    sys.stdout.buffer.write(text.encode("utf-8"))


main()
