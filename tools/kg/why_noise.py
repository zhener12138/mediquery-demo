# -*- coding: utf-8 -*-
"""诊断噪声用例：一段与疾病无关的咨询为什么召回到阴茎癌等疾病。

输出归一命中、密度计算（score / tokenCount）、以及候选病命中的边。
"""
import sys

sys.path.insert(0, r"E:\JavaAIProject\_kg")
from why_oral import normalize, load_vocab, sql  # noqa: E402

TEXT = ("只让女友用手轻抚阴茎（不揉、不快速摩擦），那这个和我自己手淫训练"
        "有什么不同吗，我需要的是脱敏训练")


def main():
    vocab = load_vocab()
    hits = normalize(TEXT, vocab)
    out = ["text_len=%d vocab=%d" % (len(TEXT), len(vocab)), "--- 归一命中 ---"]
    for sid, h in sorted(hits.items()):
        out.append("  %6d %-16s matched=%-12s w=%.2f" %
                   (sid, h["name"], h["matched"], h["weight"]))
    ids = ",".join(str(i) for i in hits) or "-1"
    rows = sql("SELECT ds.illness_id, i.name, i.data_source, s.name, ds.weight, ds.is_cardinal "
               "FROM disease_symptom ds JOIN illness i ON i.id=ds.illness_id "
               "JOIN symptom s ON s.id=ds.symptom_id "
               "WHERE i.deleted=0 AND i.status=1 AND ds.symptom_id IN (%s)" % ids)
    out.append("--- 候选（按层，含命中症状） ---")
    for r in rows[:30]:
        p = r.split("\t")
        if len(p) == 6:
            out.append("  %-8s %6s %-18s %-14s w=%s" % (p[2], p[0], p[1], p[3], p[4]))
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))


main()
