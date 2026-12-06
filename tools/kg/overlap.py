# -*- coding: utf-8 -*-
"""分析「用 4335 条数据集替换现有 91 条知识库」的可行性。

回答四个问题：
1. 两边疾病名重叠多少（重叠的要保留人工精修的症状边，不能直接覆盖）
2. 数据集里有多少条能落到现有 18 个科室（落不上的要扩科室）
3. 症状归一化后，数据集新增多少症状、与现有 159 条重叠多少
4. ICD-10 中文类目（1585 条）能否作为分类轴心挂上去

只读，不改库。
"""
import io
import json
import sys
import collections
import csv
import re
import subprocess
from pathlib import Path

BASE = Path(r"E:\JavaAIProject\_kg")
OUT = BASE / "overlap.txt"
_buf = []


def log(s=""):
    _buf.append(s)


def load_records(path):
    raw = io.open(path, "rb").read().decode("utf-8", "replace")
    recs = []
    for line in raw.split("\n"):
        line = line.strip().rstrip(",")
        if not line:
            continue
        try:
            recs.append(json.loads(line))
        except Exception:
            pass
    return recs


def mysql(sql):
    r = subprocess.run(
        ["mysql", "-uroot", "-p123456", "-N", "-B", "-e", sql, "mediquery"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    rows = []
    for line in (r.stdout or "").split("\n"):
        if line.strip():
            rows.append(line.split("\t"))
    return rows


def main():
    recs = load_records(BASE / "medical.json")
    ds_names = [r["name"] for r in recs if r.get("name")]

    # ---------- 1. 与现有库的疾病名重叠 ----------
    db_names = [row[0] for row in mysql("SELECT name FROM illness WHERE deleted=0;")]
    log("### 1. 疾病名重叠")
    log("数据集合计=%d  现有库=%d" % (len(ds_names), len(db_names)))
    inter = set(ds_names) & set(db_names)
    log("完全同名=%d %s" % (len(inter), json.dumps(sorted(inter), ensure_ascii=False)))
    # 近似匹配：现有名是数据集名的子串或反之
    near = []
    for dbn in db_names:
        if dbn in inter:
            continue
        for dsn in ds_names:
            if dbn in dsn or dsn in dbn:
                near.append((dbn, dsn))
                break
    log("近似同名（互为子串）=%d" % len(near))
    for a, b in near[:40]:
        log("  %s  ->  %s" % (a, b))

    # ---------- 2. 科室覆盖 ----------
    db_deps = [row[0] for row in mysql("SELECT name FROM illness_category;")]
    log("")
    log("### 2. 科室")
    log("现有库科室=%d %s" % (len(db_deps), json.dumps(db_deps, ensure_ascii=False)))
    ds_deps = collections.Counter()
    for r in recs:
        for d in (r.get("cure_department") or []):
            ds_deps[d.strip()] += 1
    covered = [d for d in ds_deps if d in db_deps]
    uncovered = [d for d in ds_deps if d not in db_deps]
    log("数据集科室=%d，能直接落到现有科室的=%d" % (len(ds_deps), len(covered)))
    log("落不上的=%d %s" % (len(uncovered), json.dumps(
        [(d, ds_deps[d]) for d in uncovered], ensure_ascii=False)))
    # 多少疾病至少有一个科室落在现有表里
    with_cover = 0
    for r in recs:
        deps = [d.strip() for d in (r.get("cure_department") or [])]
        if any(d in db_deps for d in deps):
            with_cover += 1
    log("至少一个科室可落库的疾病=%d / %d (%.1f%%)"
        % (with_cover, len(recs), 100.0 * with_cover / len(recs)))

    # ---------- 3. 症状重叠 ----------
    db_syms = set(row[0] for row in mysql("SELECT name FROM symptom WHERE status=1;"))
    ds_syms = set()
    for r in recs:
        for s in (r.get("symptom") or []):
            ds_syms.add(s.strip())
    log("")
    log("### 3. 症状")
    log("数据集合计=%d  现有库=%d  重叠=%d"
        % (len(ds_syms), len(db_syms), len(ds_syms & db_syms)))
    log("数据集独有=%d" % len(ds_syms - db_syms))

    # ---------- 4. ICD-10 类目 ----------
    log("")
    log("### 4. ICD-10 中文类目")
    cat_rows = list(csv.DictReader(
        io.open(BASE / "icd10_catalog.csv", encoding="utf-8"), delimiter="\t"))
    dis_rows = list(csv.DictReader(
        io.open(BASE / "icd10_disease.csv", encoding="utf-8"), delimiter="\t"))
    log("catalog=%d  disease=%d" % (len(cat_rows), len(dis_rows)))
    lv = collections.Counter(r["level"] for r in cat_rows)
    log("层级分布=%s" % sorted(lv.items()))
    # ICD 疾病名与数据集重名率
    icd_names = set(r["disease"] for r in dis_rows)
    log("ICD 疾病名与数据集完全同名=%d" % len(icd_names & set(ds_names)))
    log("ICD 名称样例=%s" % json.dumps(list(icd_names)[:15], ensure_ascii=False))

    io.open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(_buf))
    sys.stdout.buffer.write("\n".join(_buf).encode("utf-8"))


main()
