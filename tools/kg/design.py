# -*- coding: utf-8 -*-
"""设计决策用：症状清洗口径、科室映射候选、药品字段可用性。

跑在截断版 medical.json（4335 条）上足够做口径决策；最终导入用完整版。
输出 _kg\design.txt
"""
import io
import json
import sys
import collections
import re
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


BAD_CHARS = re.compile(r"[，。、；：\u2026]")


def classify_symptom(s):
    """返回 (是否保留, 原因)"""
    if not s:
        return False, "empty"
    if "\u2026" in s or "..." in s:
        return False, "truncated"
    if BAD_CHARS.search(s):
        return False, "punct"
    if len(s) < 2:
        return False, "single"
    if len(s) > 12:
        return False, "too_long"
    return True, "ok"


def main():
    recs = load(BASE / "medical.json")
    log("records=%d" % len(recs))

    # ---------- 症状清洗口径 ----------
    counter = collections.Counter()
    for r in recs:
        for s in (r.get("symptom") or []):
            counter[s.strip()] += 1

    reasons = collections.Counter()
    kept = []
    for s, c in counter.items():
        ok, why = classify_symptom(s)
        reasons[why] += 1
        if ok:
            kept.append((s, c))
    log("")
    log("### 症状清洗口径")
    log("去重总数=%d" % len(counter))
    for why, cnt in reasons.most_common():
        log("  %-10s %d" % (why, cnt))
    log("保留=%d" % len(kept))

    lens = collections.Counter(len(s) for s, _ in kept)
    log("保留项长度分布=%s" % sorted(lens.items()))
    log("保留项覆盖疾病数（至少有 2 个保留症状的疾病）=%d" % sum(
        1 for r in recs
        if sum(1 for s in (r.get("symptom") or []) if classify_symptom(s.strip())[0]) >= 2))
    log("保留项样例（按出现次数降序 Top40）=%s" % json.dumps(
        [s for s, _ in sorted(kept, key=lambda x: -x[1])[:40]], ensure_ascii=False))
    log("仅出现一次=%d" % sum(1 for _, c in kept if c == 1))

    # ---------- 科室映射候选 ----------
    deps = collections.Counter()
    for r in recs:
        for d in (r.get("cure_department") or []):
            deps[d.strip()] += 1
    log("")
    log("### 科室映射（数据集 -> 建议目标）")
    SUGGEST = {
        "内科": "内科", "外科": "外科", "妇产科": "妇产科", "儿科": "儿科",
        "皮肤科": "皮肤科", "皮肤性病科": "皮肤科", "耳鼻喉科": "耳鼻喉科",
        "口腔科": "口腔科", "眼科": "眼科", "急诊科": "急诊科", "传染科": "传染科",
        "感染科": "传染科", "肝病": "肝病科", "消化内科": "消化内科",
        "呼吸内科": "呼吸内科", "心内科": "心内科", "神经内科": "神经内科",
        "骨外科": "骨科", "骨科": "骨科", "泌尿外科": "泌尿外科",
        "心理科": "心理科", "精神科": "心理科",
        "五官科": "五官科",          # 需要新科室（眼科/耳鼻喉/口腔的上位）
        "肿瘤科": "肿瘤科", "肿瘤内科": "肿瘤科", "肿瘤外科": "肿瘤科",
        "普外科": "普外科", "心胸外科": "心胸外科", "神经外科": "神经外科",
        "风湿免疫科": "风湿免疫科", "内分泌科": "内分泌科", "血液科": "血液科",
        "肾内科": "肾内科", "妇科": "妇科", "产科": "产科",
        "小儿内科": "小儿内科", "小儿外科": "小儿外科", "儿科综合": "儿科",
        "肛肠科": "肛肠科", "男科": "男科", "性病科": "皮肤科",
        "烧伤科": "烧伤科", "康复科": "康复科", "中医科": "中医科",
        "中医综合": "中医科", "营养科": "营养科", "遗传病科": "遗传病科",
        "生殖健康": "妇产科", "不孕不育": "妇产科", "泌尿内科": "泌尿外科",
        "整形美容科": "整形美容科", "其他科室": None, "其他综合": None,
    }
    missing = [d for d in deps if d not in SUGGEST]
    log("数据集科室=%d  未覆盖映射=%d %s" % (len(deps), len(missing), json.dumps(missing, ensure_ascii=False)))
    targets = collections.Counter()
    for d, c in deps.items():
        t = SUGGEST.get(d)
        if t:
            targets[t] += c
    log("映射后目标科室=%d" % len(targets))
    for t, c in targets.most_common():
        log("  %-12s %d" % (t, c))
    new_ones = [t for t in targets if t not in (
        "急诊科", "内科", "外科", "妇产科", "儿科", "皮肤科", "肝病科", "传染科",
        "耳鼻喉科", "口腔科", "呼吸内科", "消化内科", "心内科", "神经内科",
        "骨科", "泌尿外科", "眼科", "心理科")]
    log("需要新建的科室=%d %s" % (len(new_ones), json.dumps(sorted(new_ones), ensure_ascii=False)))

    # ---------- 药品字段 ----------
    log("")
    log("### 药品")
    names = collections.Counter()
    detail = collections.Counter()
    for r in recs:
        for d in (r.get("recommand_drug") or []):
            names[d.strip()] += 1
        for d in (r.get("drug_detail") or []):
            detail[d.strip()] += 1
    log("recommand_drug 去重=%d  drug_detail 去重=%d" % (len(names), len(detail)))
    log("recommand 样例=%s" % json.dumps(list(names)[:20], ensure_ascii=False))
    log("detail 样例=%s" % json.dumps(list(detail)[:15], ensure_ascii=False))
    # detail 形如 "药名(厂家)"
    parsed = 0
    for s in detail:
        if "(" in s and s.endswith(")"):
            parsed += 1
    log("detail 可解析出「药名(厂家)」=%d / %d" % (parsed, len(detail)))

    # ---------- cause / special 长度 ----------
    log("")
    log("### 文本字段长度（决定 illness 表字段够不够）")
    for f in ("desc", "cause", "prevent", "cure_way", "check"):
        lens = [len(r.get(f) or "") for r in recs]
        lens = [x for x in lens if x]
        if lens:
            lens.sort()
            log("  %-10s n=%d  min=%d  p50=%d  p95=%d  max=%d"
                % (f, len(lens), lens[0], lens[len(lens) // 2],
                   lens[int(len(lens) * 0.95)], lens[-1]))

    io.open(BASE / "design.txt", "w", encoding="utf-8", newline="\n").write("\n".join(_buf))
    sys.stdout.buffer.write("\n".join(_buf).encode("utf-8"))


main()
