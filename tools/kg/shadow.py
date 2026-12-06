# -*- coding: utf-8 -*-
"""量化：生成的导入别名有多少条在「影子覆盖」人工别名。

判据与 SymptomNormalizer 的松散匹配一致：导入别名 G 能在某条人工别名 C
上做「C 是 G 的 前缀+夹字+后缀」的松散命中（夹字 <=3 且全在 GAP_ALLOWED 里）。
这类别名会让患者那句原话归一到导入症状，人工症状从此拿不到它。
"""
import subprocess
import sys

DB = "mediquery"
MAX_GAP = 3
GAP_ALLOWED = ("了着过得的地个只些点儿一两三四几半里外上下中内前后边"
               "是有很太都也还就又再才刚一直点儿种样么之其该把被让给对从向于"
               "长出起月日天周年")


def sql(q):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "-N", DB, "-e", q],
                       capture_output=True)
    return [l.rstrip("\r") for l in p.stdout.decode("utf-8", "replace").split("\n") if l.strip("\r")]


def shadows(g, c):
    """g 是否通过 前缀+夹字+后缀 覆盖了 c"""
    if g == c or len(g) <= len(c):
        return False
    for prefix_len in range(len(c) - 1, 0, -1):
        prefix, suffix = c[:prefix_len], c[prefix_len:]
        if not (g.startswith(prefix) and g.endswith(suffix)):
            continue
        gap = g[prefix_len:len(g) - len(suffix)]
        if 1 <= len(gap) <= MAX_GAP and all(ch in GAP_ALLOWED for ch in gap):
            return True
    return False


curated = []
for row in sql("SELECT a.alias FROM symptom_alias a WHERE a.symptom_id < 100000"):
    curated.append(row)

gen = []
for row in sql("SELECT a.symptom_id, a.alias FROM symptom_alias a WHERE a.symptom_id >= 100000"):
    parts = row.split("\t")
    if len(parts) == 2:
        gen.append((parts[0], parts[1]))

hits = []
for sid, g in gen:
    for c in curated:
        if shadows(g, c):
            hits.append((sid, g, c))
            break

lines = ["curated_aliases=%d generated_aliases=%d shadowing=%d"
         % (len(curated), len(gen), len(hits))]
for sid, g, c in hits[:40]:
    lines.append("  symptom=%s  gen=%-14s  shadows curated=%s" % (sid, g, c))
sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8"))
