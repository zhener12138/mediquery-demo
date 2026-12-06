# -*- coding: utf-8 -*-
"""完整数据集（8807 病）的落地设计分析。

输出 _kg\full.txt，回答：
1. 规模真相（疾病/症状/科室/药品）
2. 症状清洗口径下的保留量与噪声
3. 科室映射到现有 18 个 + 需新建哪些
4. 与现有 91 条库的重叠
5. category 类目体系能否当第二分类轴
6. 字段长度是否撑得住现有表
"""
import io
import json
import sys
import collections
import re
import subprocess
from pathlib import Path

BASE = Path(r"E:\JavaAIProject\_kg")
_buf = []


def log(s=""):
    _buf.append(s)


def load(path):
    raw = io.open(path, "rb").read().decode("utf-8", "replace")
    out = []
    for line in raw.split("\n"):
        line = line.strip().rstrip(",")
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def mysql(sql):
    r = subprocess.run(["mysql", "-uroot", "-p123456", "-N", "-B", "-e", sql, "mediquery"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return [[c for c in line.split("\t")] for line in (r.stdout or "").split("\n") if line.strip()]


BAD = re.compile(r"[，。、；：\u2026]")


def sym_ok(s):
    """症状词是否可以入库（不含截断与标点，长度 2..12）。"""
    if not s or len(s) < 2 or len(s) > 12:
        return False, "len"
    if "..." in s or "\u2026" in s:
        return False, "trunc"
    if BAD.search(s):
        return False, "punct"
    return True, "ok"


def main():
    recs = load(BASE / "medical_full.json")
    log("### 1. 规模")
    log("疾病=%d  name 唯一=%d" % (len(recs), len(set(r.get("name") for r in recs if r.get("name")))))

    sym_counter = collections.Counter()
    sym_ok_cnt = collections.Counter()
    for r in recs:
        for s in (r.get("symptom") or []):
            s = s.strip()
            sym_counter[s] += 1
            if sym_ok(s)[0]:
                sym_ok_cnt[s] += 1
    reasons = collections.Counter()
    for s in sym_counter:
        reasons[sym_ok(s)[1]] += 1
    log("症状去重=%d  可入库=%d  噪声=%s"
        % (len(sym_counter), len(sym_ok_cnt),
           json.dumps({k: v for k, v in reasons.items() if k != "ok"}, ensure_ascii=False)))
    log("可入库症状中被 >=2 个病引用的=%d  仅 1 个病=%d"
        % (sum(1 for c in sym_ok_cnt.values() if c >= 2),
           sum(1 for c in sym_ok_cnt.values() if c == 1)))
    log("出现频次 Top30=%s" % json.dumps(
        [s for s, _ in sym_ok_cnt.most_common(30)], ensure_ascii=False))

    # 每病可入库症状数
    dist = collections.Counter()
    viable = 0
    for r in recs:
        n = sum(1 for s in (r.get("symptom") or []) if sym_ok(s.strip())[0])
        dist[min(n, 10)] += 1
        if n >= 2:
            viable += 1
    log("每病可入库症状数分布(>=10 归一)=%s" % sorted(dist.items()))
    log("有 >=2 个可用症状的疾病=%d / %d (%.1f%%)" % (viable, len(recs), 100.0 * viable / len(recs)))

    # 科室
    dep_counter = collections.Counter()
    for r in recs:
        for d in (r.get("cure_department") or []):
            dep_counter[d.strip()] += 1
    log("")
    log("### 2. 科室（%d 个）" % len(dep_counter))
    for d, c in dep_counter.most_common():
        log("  %-12s %d" % (d, c))

    # 与现有 18 个科室的重叠
    db_deps = set(row[0] for row in mysql("SELECT name FROM illness_category;"))
    log("")
    log("现有库科室=%d %s" % (len(db_deps), json.dumps(sorted(db_deps), ensure_ascii=False)))
    direct = [d for d in dep_counter if d in db_deps]
    log("数据集科室名能直接命中的=%d %s" % (len(direct), json.dumps(direct, ensure_ascii=False)))

    # 疾病名重叠
    db_names = set(row[0] for row in mysql("SELECT name FROM illness WHERE deleted=0;"))
    ds_names = set(r.get("name") for r in recs if r.get("name"))
    log("")
    log("### 3. 疾病名重叠")
    log("现有库=%d  数据集=%d  完全同名=%d" % (len(db_names), len(ds_names), len(db_names & ds_names)))
    near = []
    for n in db_names:
        if n in ds_names:
            continue
        hit = [d for d in ds_names if n in d or d in n]
        if hit:
            near.append((n, sorted(hit, key=len)[:2]))
    log("近似同名（互为子串）=%d" % len(near))
    for a, b in sorted(near)[:40]:
        log("  %s -> %s" % (a, json.dumps(b, ensure_ascii=False)))
    log("完全对不上的现有疾病=%d" % (len(db_names) - len(db_names & ds_names) - len(near)))

    # category 类目
    lvl2 = collections.Counter()
    lvl3 = collections.Counter()
    for r in recs:
        c = r.get("category") or []
        if len(c) >= 2:
            lvl2[c[1]] += 1
        if len(c) >= 3:
            lvl3[c[2]] += 1
    log("")
    log("### 4. category 类目体系")
    log("level2=%d" % len(lvl2))
    for k, v in lvl2.most_common():
        log("  %-12s %d" % (k, v))
    log("level3=%d" % len(lvl3))
    for k, v in lvl3.most_common():
        log("  %-14s %d" % (k, v))

    # 药品
    drugs = collections.Counter()
    for r in recs:
        for d in (r.get("recommand_drug") or []):
            drugs[d.strip()] += 1
    log("")
    log("### 5. 药品")
    log("recommand_drug 去重=%d  被 >=2 个病引用=%d"
        % (len(drugs), sum(1 for c in drugs.values() if c >= 2)))

    # 字段长度
    log("")
    log("### 6. 文本长度（现有列类型：cause/symptom/special 均 TEXT）")
    for f in ("desc", "cause", "prevent"):
        lens = sorted(len(r.get(f) or "") for r in recs if r.get(f))
        if lens:
            log("  %-8s n=%d p50=%d p95=%d p99=%d max=%d"
                % (f, len(lens), lens[len(lens) // 2], lens[int(len(lens) * .95)],
                   lens[int(len(lens) * .99)], lens[-1]))

    io.open(BASE / "full.txt", "w", encoding="utf-8", newline="\n").write("\n".join(_buf))
    sys.stdout.buffer.write("\n".join(_buf).encode("utf-8"))


main()
