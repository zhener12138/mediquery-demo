# -*- coding: utf-8 -*-
"""找出「别名挂错症状」：别名指向泛症状，但它本身是某个具体症状名的片段。

真实病例（2026-12-06）：
  「手腕疼」挂在 26 局部疼痛 上，而 158 手腕疼痛 就在库里 ——
  于是「手腕疼，抱孩子多了就加重」只命中泛症状，腱鞘炎的核心边永远拿不到分。
  「右下腹，按下去更疼」同理：离散说出来的「右下腹」没有别名，
  只有「右下腹疼」，患者用逗号断开就漏。

判据：alias 是某个 symptom.name 的前缀或子串（长度 >= 2），
      且 alias 当前挂的症状名不是那个 symptom。
输出按泛症状分组，供人工确认后改挂。
"""
import subprocess
import sys

DB = "mediquery"


def sql(q):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "-N", DB, "-e", q],
                       capture_output=True)
    return [l.rstrip("\r") for l in p.stdout.decode("utf-8", "replace").split("\n")
            if l.strip("\r")]


def main():
    rows = sql("SELECT s.id, s.name FROM symptom s WHERE s.status = 1")
    syms = []
    for r in rows:
        p = r.split("\t")
        if len(p) == 2:
            syms.append({"id": int(p[0]), "name": p[1]})

    alias_rows = sql("SELECT a.symptom_id, a.alias, s.name FROM symptom_alias a "
                     "JOIN symptom s ON s.id = a.symptom_id")
    aliases = []
    for r in alias_rows:
        p = r.split("\t")
        if len(p) == 3:
            aliases.append({"sid": int(p[0]), "alias": p[1], "holder": p[2]})

    by_name = {s["name"]: s for s in syms}
    out = ["symptoms=%d aliases=%d" % (len(syms), len(aliases)), ""]

    # 泛症状：名字以「局部」「疼痛」「不适」这类构词、且被大量疾病共用
    generic = {"局部疼痛", "局部肿胀", "腹痛", "疼痛", "不适", "乏力", "发热"}

    moved = 0
    for a in aliases:
        if a["holder"] not in generic:
            continue
        # 别名是某个更具体症状名的片段？
        cands = [s for s in syms
                 if s["id"] != a["sid"] and len(a["alias"]) >= 2
                 and a["alias"] in s["name"] and s["name"] != a["holder"]]
        # 只认「别名 + 少量后缀 == 症状名」这种真前后缀关系，避免把
        # 「肚子疼」乱接到「肚子疼伴有腹泻」这类长名字上
        cands = [s for s in cands if len(s["name"]) - len(a["alias"]) <= 2]
        if not cands:
            continue
        cands.sort(key=lambda s: len(s["name"]))
        best = cands[0]
        out.append("  %-6s(%d) -> %-8s(%d)   候选=%s" %
                   (a["alias"], a["sid"], best["name"], best["id"],
                    ",".join("%s(%d)" % (c["name"], c["id"]) for c in cands)))
        moved += 1

    out.insert(1, "可改挂别名=%d" % moved)
    io = __import__("io")
    io.open(r"E:\JavaAIProject\_kg\alias_remap.txt", "w", encoding="utf-8",
            newline="\n").write("\n".join(out))
    sys.stdout.buffer.write(("\n".join(out[:40]) + "\n").encode("utf-8"))


main()
