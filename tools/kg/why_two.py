# -*- coding: utf-8 -*-
"""诊断两条召回失败的用例：c37（喉咙异物感+声哑）与口语5（停经+恶心）。

对每条主诉输出：归一命中了哪些症状、这些症状被哪些 curated 疾病引用或
导入疾病引用、以及 curated 疾病里有没有本该命中的病。
"""
import subprocess
import sys

sys.path.insert(0, r"E:\JavaAIProject\_kg")
from why_oral import normalize, load_vocab, sql  # noqa: E402

CASES = [
    ("c37", "喉咙里像有东西堵着，声音也哑了", ["急性咽炎", "急性喉炎", "扁桃体炎"]),
    ("口语5", "两个多月没来例假了，最近老想吐", ["月经失调", "异位妊娠", "原发性痛经"]),
]


def main():
    vocab = load_vocab()
    out = ["vocab=%d" % len(vocab)]
    for cid, text, expect in CASES:
        hits = normalize(text, vocab)
        out.append("")
        out.append("=== %s  %s" % (cid, text))
        out.append("  归一命中：")
        for sid, h in sorted(hits.items()):
            out.append("    %6d %-16s matched=%-16s w=%.2f" %
                       (sid, h["name"], h["matched"], h["weight"]))
        # 期望病的边
        out.append("  期望病的边：")
        rows = sql("SELECT i.id, i.name, i.data_source, ds.symptom_id, s.name, ds.weight "
                   "FROM illness i JOIN disease_symptom ds ON ds.illness_id=i.id "
                   "JOIN symptom s ON s.id=ds.symptom_id "
                   "WHERE i.name IN (%s)" %
                   ",".join("'%s'" % n for n in expect))
        for r in rows:
            p = r.split("\t")
            if len(p) == 6:
                mark = " <hit>" if int(p[3]) in hits else ""
                out.append("    %s %-8s %-18s %-14s w=%s%s" %
                           (p[0], p[2], p[1], p[4], p[5], mark))
        # 实际榜首病的边
        if hits:
            ids = ",".join(str(i) for i in hits)
            top = sql("SELECT i.id, i.name, i.data_source, COUNT(*) FROM disease_symptom ds "
                      "JOIN illness i ON i.id=ds.illness_id WHERE ds.symptom_id IN (%s) "
                      "GROUP BY i.id, i.name, i.data_source ORDER BY COUNT(*) DESC, i.id LIMIT 3" % ids)
            out.append("  候选（按命中数）：")
            for r in top:
                out.append("    %s" % r.replace("\t", "  "))
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))


main()
