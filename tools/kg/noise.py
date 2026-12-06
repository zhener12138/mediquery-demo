# -*- coding: utf-8 -*-
"""症状噪声审计：找出「高频但不是症状」的条目，为黑名单提供依据。

判据（任一命中即视为可疑）：
- 只出现在 1 个病里（长尾，可能是打字错误）
- 含药名/人名/机构名特征字（片/丸/胶囊/注射液/医院/驻/医生）
- 不像体征：不含任何身体/感觉语素

输出 _kg\noise.txt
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


def load():
    raw = io.open(BASE / "medical_full.json", "rb").read().decode("utf-8", "replace")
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


BAD = re.compile(r"[，。、；：\u2026]")

DRUG_LIKE = re.compile(r"(片|丸|胶囊|颗粒|糖浆|注射液|软膏|凝胶|栓|滴眼液|喷雾|散|口服液)$")
INST_LIKE = re.compile(r"(医院|诊所|科室|驻站|中心|门诊)")


def usable(s):
    if not s or len(s) < 2 or len(s) > 12:
        return False
    if "..." in s or "\u2026" in s:
        return False
    if BAD.search(s):
        return False
    return True


def main():
    recs = load()
    counter = collections.Counter()
    for r in recs:
        for s in (r.get("symptom") or []):
            s = s.strip()
            if usable(s):
                counter[s] += 1

    log("可入库症状=%d" % len(counter))

    drug = [(s, c) for s, c in counter.items() if DRUG_LIKE.search(s)]
    inst = [(s, c) for s, c in counter.items() if INST_LIKE.search(s)]
    log("")
    log("### 药名样=%d" % len(drug))
    for s, c in sorted(drug, key=lambda x: -x[1])[:30]:
        log("  %-16s %d" % (s, c))
    log("### 机构名样=%d" % len(inst))
    for s, c in sorted(inst, key=lambda x: -x[1])[:20]:
        log("  %-16s %d" % (s, c))

    # 高频但可疑：出现次数 >=5 且不含常见症状语素
    BODY = "痛疼热烧冷寒咳嗽痰喘吐泻便秘尿血汗痒肿溃瘢疹斑红黄疸晕乏瘦渴饥饱"
    SUSPECT = "医保检验报告单位职业习惯饮食物品药物手术检查治疗复诊住"
    sus = []
    for s, c in counter.items():
        if c < 5:
            continue
        if any(ch in BODY for ch in s):
            continue
        if any(ch in SUSPECT for ch in s):
            sus.append((s, c))
    log("")
    log("### 高频但无可疑空缺语素（次数>=5 且不含症状系语素）=%d" % len(sus))
    for s, c in sorted(sus, key=lambda x: -x[1])[:40]:
        log("  %-20s %d" % (s, c))

    # 单次出现（长尾）
    once = [s for s, c in counter.items() if c == 1]
    log("")
    log("### 仅 1 个病引用=%d" % len(once))
    log("样例=%s" % json.dumps(once[:40], ensure_ascii=False))

    # 长度极短/极长的
    short = [s for s in counter if len(s) == 2]
    log("")
    log("### 2 字症状=%d  样例=%s" % (len(short), json.dumps(short[:40], ensure_ascii=False)))

    io.open(BASE / "noise.txt", "w", encoding="utf-8", newline="\n").write("\n".join(_buf))
    sys.stdout.buffer.write("\n".join(_buf).encode("utf-8"))


main()
