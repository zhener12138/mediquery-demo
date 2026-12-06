# -*- coding: utf-8 -*-
"""勘察 QASystemOnMedicalKG 数据集与现有知识库的重叠情况，为 A 方案落地做决策依据。

只读，不写任何库。
"""
import io
import json
import sys
import collections
import re
from pathlib import Path

BASE = Path(r"E:\JavaAIProject\_kg")
OUT = BASE / "probe.txt"
_buf = []


def log(s):
    _buf.append(s)


def load_records(path):
    raw = io.open(path, "rb").read().decode("utf-8", "replace")
    recs = []
    bad = 0
    for line in raw.split("\n"):
        line = line.strip().rstrip(",")
        if not line:
            continue
        try:
            recs.append(json.loads(line))
        except Exception:
            bad += 1
    return recs, bad


def main():
    recs, bad = load_records(BASE / "medical.json")
    log("### 数据集")
    log("records=%d  unparsed_lines=%d" % (len(recs), bad))

    # 现有知识库快照（从 seed 与 extra 两个 SQL 里抠名字）
    known_illness = set()
    for f in ("seed.sql", "seed-knowledge.sql", "seed-knowledge-extra.sql"):
        p = Path(r"E:\JavaAIProject\mediquery-demo\backend\src\main\resources\db") / f
        if not p.exists():
            continue
        txt = io.open(p, encoding="utf-8").read()
        m = re.search(r"INSERT INTO `?illness`?\s*\([^)]*\)\s*VALUES(.*?);", txt, re.S)
        if m:
            for nm in re.findall(r"\('([^']+)'\)|,\s*'([^']+)'", m.group(1)):
                pass
    # 更稳的做法：直接查库，此处只统计数据集侧
    log("")

    names = [r.get("name") for r in recs if r.get("name")]
    log("### 疾病")
    log("with_name=%d  unique_names=%d" % (len(names), len(set(names))))
    dup = [k for k, v in collections.Counter(names).items() if v > 1]
    log("duplicate_names=%d %s" % (len(dup), json.dumps(dup[:10], ensure_ascii=False)))

    # 症状
    sym_counter = collections.Counter()
    for r in recs:
        for s in (r.get("symptom") or []):
            sym_counter[s.strip()] += 1
    log("")
    log("### 症状")
    log("unique_symptoms=%d" % len(sym_counter))
    # 噪声判定：单字、含省略号、明显非症状
    single = [s for s in sym_counter if len(s) == 1]
    ellipsis = [s for s in sym_counter if "..." in s or "…" in s]
    punct = [s for s in sym_counter if re.search(r"[，。、；：]", s)]
    log("single_char=%d %s" % (len(single), json.dumps(single[:20], ensure_ascii=False)))
    log("truncated=%d %s" % (len(ellipsis), json.dumps(ellipsis[:10], ensure_ascii=False)))
    log("with_punct=%d %s" % (len(punct), json.dumps(punct[:10], ensure_ascii=False)))
    log("appear_once=%d" % sum(1 for k, v in sym_counter.items() if v == 1))

    # 科室
    dep_counter = collections.Counter()
    for r in recs:
        for d in (r.get("cure_department") or []):
            dep_counter[d.strip()] += 1
    log("")
    log("### 科室（数据集）")
    log("unique=%d" % len(dep_counter))
    for name, cnt in dep_counter.most_common():
        log("  %-10s %d" % (name, cnt))

    # 分类层级
    lvl2 = collections.Counter()
    lvl3 = collections.Counter()
    for r in recs:
        c = r.get("category") or []
        if len(c) >= 2:
            lvl2[c[1]] += 1
        if len(c) >= 3:
            lvl3[c[2]] += 1
    log("")
    log("### 分类层级")
    log("level2=%d" % len(lvl2))
    for k, v in lvl2.most_common():
        log("  %-10s %d" % (k, v))
    log("level3=%d" % len(lvl3))
    for k, v in lvl3.most_common(40):
        log("  %-14s %d" % (k, v))

    # 字段完整度
    log("")
    log("### 字段完整度")
    for f in ("desc", "cause", "prevent", "symptom", "cure_department",
              "cure_way", "cure_lasttime", "cured_prob", "check",
              "recommand_drug", "common_drug", "easy_get", "get_way"):
        present = sum(1 for r in recs if r.get(f))
        log("  %-16s %d / %d (%.1f%%)" % (f, present, len(recs), 100.0 * present / len(recs)))

    io.open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(_buf))
    sys.stdout.buffer.write(("\n".join(_buf)).encode("utf-8"))


main()
