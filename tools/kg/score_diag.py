# -*- coding: utf-8 -*-
"""诊断：为什么扩库后召回变差。

直接查库复刻 DiseaseScorer 的打分，把每个候选病的分数拆成
「命中了哪几个症状 / 各自 idf / 各自 weight / 这个病一共几个症状」，
用来判断到底是权重口径、还是「命中数越多分越高」在作怪。
"""
import io
import math
import sys
import subprocess

DB = "mediquery_kgtest"

# 复刻 SymptomNormalizer 的词表（名字 + 别名），只取需要的
CASES = {
    "失眠": ["睡不着", "失眠", "白天没精神"],
    "心悸": ["心慌", "手心出汗", "瘦"],
    "c37": ["喉咙", "声音哑", "堵"],
}


def sql(q):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "-N", "-B", "-e", q, DB],
                       capture_output=True)
    return [l.split("\t") for l in p.stdout.decode("utf-8", "replace").split("\n") if l]


def main():
    total = int(sql("SELECT COUNT(*) FROM illness WHERE status=1 AND deleted=0")[0][0])
    out = []
    out.append("total_diseases=%d  idf_base=log((n+1)/(df+1))+1" % total)

    # 找出这些说法归一到的症状
    for label, words in CASES.items():
        out.append("")
        out.append("=" * 100)
        out.append("CASE %s  words=%s" % (label, words))
        ids = []
        for w in words:
            rows = sql("SELECT s.id, s.name, a.alias FROM symptom s "
                       "LEFT JOIN symptom_alias a ON a.symptom_id=s.id "
                       "WHERE s.name='%s' OR a.alias='%s' LIMIT 3" % (w, w))
            out.append("  word=%-8s -> %s" % (w, rows))
            for r in rows:
                if len(r) >= 2 and r[0].isdigit():
                    ids.append(int(r[0]))
        ids = sorted(set(ids))
        if not ids:
            out.append("  (no symptom matched)")
            continue

        inlist = ",".join(str(i) for i in ids)
        # df
        dfs = sql("SELECT symptom_id, COUNT(*) FROM disease_symptom "
                  "WHERE symptom_id IN (%s) GROUP BY symptom_id" % inlist)
        df = {int(r[0]): int(r[1]) for r in dfs}
        idf = {k: math.log((total + 1) / (v + 1)) + 1 for k, v in df.items()}
        out.append("  symptom ids=%s  df=%s" % (ids, df))
        out.append("  idf=%s" % {k: round(v, 2) for k, v in idf.items()})

        # 每个病命中的边及其分数贡献
        rows = sql(
            "SELECT ds.illness_id, i.name, ds.symptom_id, s.name, ds.weight, "
            "(SELECT COUNT(*) FROM disease_symptom x WHERE x.illness_id=ds.illness_id) AS n "
            "FROM disease_symptom ds JOIN illness i ON i.id=ds.illness_id "
            "JOIN symptom s ON s.id=ds.symptom_id "
            "WHERE ds.symptom_id IN (%s) AND i.status=1 AND i.deleted=0" % inlist)
        agg = {}
        for r in rows:
            iid, name, sid, sname, w, n = int(r[0]), r[1], int(r[2]), r[3], float(r[4]), int(r[5])
            a = agg.setdefault(iid, {"name": name, "n": n, "parts": [], "sum": 0.0})
            contrib = w * idf[sid]
            a["sum"] += contrib
            a["parts"].append("%s(w=%.2f,idf=%.2f,+%.2f)" % (sname, w, idf[sid], contrib))
        ranked = sorted(agg.items(), key=lambda kv: -kv[1]["sum"])[:6]
        out.append("  --- top6 by raw SUM(weight*idf) ---")
        for iid, a in ranked:
            out.append("    %-10s sum=%6.2f  matched=%d  ownSymptoms=%d  %s"
                       % (a["name"][:10], a["sum"], len(a["parts"]), a["n"], " ".join(a["parts"])))
        out.append("  --- top6 by sum/sqrt(matched) ---")
        ranked2 = sorted(agg.items(), key=lambda kv: -(kv[1]["sum"] / math.sqrt(len(kv[1]["parts"]))))[:6]
        for iid, a in ranked2:
            out.append("    %-10s norm=%6.2f  matched=%d  ownSymptoms=%d"
                       % (a["name"][:10], a["sum"] / math.sqrt(len(a["parts"])), len(a["parts"]), a["n"]))

    text = "\n".join(out)
    io.open(r"E:\JavaAIProject\_kg\score_diag.txt", "w", encoding="utf-8", newline="\n").write(text)
    sys.stdout.buffer.write(text.encode("utf-8"))


main()
