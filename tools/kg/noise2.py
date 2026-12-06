# -*- coding: utf-8 -*-
"""人工复核用：列出「高频但完全不像症状」的候选，用于定黑名单。

判据：可用性通过（长度 2..12、无标点省略号、无数字字母），
且不含任何症状语素，且出现次数 >= 10。
"""
import io
import json
import sys
import collections
import re
from pathlib import Path

BASE = Path(r"E:\JavaAIProject\_kg")
BAD = re.compile(r"[，。、；：\u2026]")

# 症状语素（体征/感觉/部位/数量变化/病理名词），只用于粗筛
MORPH = set(
    "痛疼热烧冷寒咳嗽痰喘吐泻便秘尿血汗痒肿溃瘢疹斑红黄晕乏瘦渴饥饱"
    "胀闷闭塞流涕喷嚏哑嘶聋盲糊视耳鼻咽喉牙齿龈舌唇腭腮颌颈肩背腰腹"
    "胸肺心肝脾胃肾肠胆胰脑脊髓骨肌皮膜腺脉管淋巴"
    "僵麻抖颤抽痉挛瘫哮啰音鸣音杂音悸慌烦躁焦虑抑郁幻觉妄想记忆"
    "脱屑痂疱鳞屑紫绀瘿瘤结块囊脓液溢泌浊沉渣浮"
    "食饮餐吞咽返呃嗳酸腐臭腥"
    "大小便次数多增减高低快慢轻重久短缓急"
    "睡醒梦困疲力神志意识清昏晕倒"
    "发冷发作反复持续间歇"
    "部侧双侧单体全"
    "常异不无未"
    "出血水肿充血缺血梗死坏死化脓感"
)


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


def usable(s):
    if not s or len(s) < 2 or len(s) > 12:
        return False
    if "..." in s or "\u2026" in s:
        return False
    if BAD.search(s):
        return False
    if re.search(r"[0-9A-Za-z]", s):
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

    no_morph = [(s, c) for s, c in counter.items()
                if c >= 10 and not (set(s) & MORPH)]
    no_morph.sort(key=lambda x: -x[1])
    out = ["异常候选（次数>=10 且不含症状语素）=%d" % len(no_morph)]
    for s, c in no_morph:
        out.append("  %-20s %d" % (s, c))
    io.open(BASE / "noise2.txt", "w", encoding="utf-8", newline="\n").write("\n".join(out))
    sys.stdout.buffer.write("\n".join(out).encode("utf-8"))


main()
