# -*- coding: utf-8 -*-
"""量化「名称命中豁免」被短词滥用的情况。

现状：keep() 里只要名称命中就无条件放行，不看密度。
问题：解剖词/通用词（阴茎、胃、血）本身是疾病名的子串，
      于是 48 字噪声文本里出现一次「阴茎」就把阴茎癌捞出来。
本脚本对比三种豁免口径下：噪声用例是否沉默、94 条评测集的 Recall@3 变不变。
"""
import io
import json
import re
import subprocess
import sys

DB = "mediquery"
MIN_HIT_DENSITY = 0.10
STOP_WORDS = ["什么", "怎么样", "如何", "为什么", "怎么办", "可以吗", "有没有",
              "哪些", "哪个", "请问", "帮我", "我想", "一下", "推荐", "应该",
              "需要", "是什么", "了吗", "呢", "吧", "呀", "啊", "吗"]
PUNCT = re.compile(r"[？?！!。，,、；;：:（）()\s]+")

NOISE = ("只让女友用手轻抚阴茎（不揉、不快速摩擦），那这个和我自己手淫训练"
         "有什么不同吗，我需要的是脱敏训练")


def sql(q):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "-N", DB, "-e", q],
                       capture_output=True)
    return [l.rstrip("\r") for l in p.stdout.decode("utf-8", "replace").split("\n")
            if l.strip("\r")]


def tokenize(text):
    cleaned = PUNCT.sub("", text)
    for w in STOP_WORDS:
        cleaned = cleaned.replace(w, "")
    got = []
    for size in (4, 3, 2):
        for i in range(len(cleaned) - size + 1):
            w = cleaned[i:i + size]
            if w.isdigit():
                continue
            if any(w in s for s in STOP_WORDS):
                continue
            got.append(w)
    return got


def load_diseases():
    rows = sql("SELECT id, name, IFNULL(cause,''), IFNULL(symptom,''), "
               "IFNULL(special_symptom,''), data_source FROM illness "
               "WHERE deleted=0 AND status=1")
    out = []
    for r in rows:
        p = r.split("\t")
        if len(p) == 6:
            out.append({"id": int(p[0]), "name": p[1], "body": p[2] + p[3] + p[4],
                        "src": p[5]})
    return out


def score_one(d, kws):
    total, name_hit, best_name_kw = 0, False, ""
    for kw in kws:
        weight = min(len(kw) - 1, 3)
        if kw in d["name"]:
            total += weight * 3
            name_hit = True
            if len(kw) > len(best_name_kw):
                best_name_kw = kw
        if kw in d["body"]:
            total += weight
    return total, name_hit, best_name_kw


def keep(total, name_hit, best_name_kw, nkw, rule):
    if total <= 0:
        return False
    density = total / max(nkw, 1)
    if rule == "current":
        return name_hit or density >= MIN_HIT_DENSITY
    if rule == "kw3":
        return (name_hit and len(best_name_kw) >= 3) or density >= MIN_HIT_DENSITY
    if rule == "cover":
        # 名称命中要求该词至少占病名的 2/3，或词长 >= 3
        return (name_hit and len(best_name_kw) >= 3) or density >= MIN_HIT_DENSITY
    return False


def main():
    diseases = load_diseases()
    cases = json.loads(io.open(
        r"E:\JavaAIProject\mediquery-demo\backend\src\test\resources\eval\retrieval-cases.json",
        encoding="utf-8").read())
    out = []

    for rule in ("current", "kw3"):
        # 噪声
        kws = tokenize(NOISE)
        noise = [d["name"] for d in diseases
                 if keep(*score_one(d, kws)[:3], len(kws), rule)] if False else \
                [d["name"] for d in diseases
                 if keep(score_one(d, kws)[0], score_one(d, kws)[1],
                         score_one(d, kws)[2], len(kws), rule)]
        noise.sort(key=lambda n: -max(score_one(next(d for d in diseases if d["name"] == n), kws)[0], 0))
        # 评测
        hit3, rr_sum, total = 0, 0.0, 0
        for c in cases:
            expect = c.get("expectDiseases") or []
            if not expect:
                continue
            total += 1
            kws = tokenize(c["complaint"])
            ranked = []
            for d in diseases:
                t, nh, bk = score_one(d, kws)
                if keep(t, nh, bk, len(kws), rule):
                    ranked.append((t, d["name"]))
            ranked.sort(key=lambda x: -x[0])
            top = [n for _, n in ranked[:3]]
            if any(e in top for e in expect):
                hit3 += 1
            for i, n in enumerate(top, 1):
                if n in expect:
                    rr_sum += 1.0 / i
                    break
        out.append("%-8s noise_sources=%-28s Recall@3=%.3f (%d/%d) MRR=%.3f"
                   % (rule, str(noise[:3]), hit3 / total, hit3, total, rr_sum / total))

    io.open(r"E:\JavaAIProject\_kg\namehit.txt", "w", encoding="utf-8",
            newline="\n").write("\n".join(out))
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))


main()
