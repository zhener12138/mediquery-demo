# -*- coding: utf-8 -*-
"""把两轮审计都判 BAD 的别名删掉：先写一份可重放的 SQL 修正块，再打到线上库。

为什么按 (symptom_id, alias) 而不是 id 删：
seed-kg.sql 里的 `INSERT INTO symptom_alias (symptom_id, alias, weight)` **不带 id**，
重建时自增 id 跟线上库对不上，用 id 删等于删别的行。
(symptom_id, alias) 才是自然键，两个库都能对上。
"""
import io
import json
import subprocess

ROOT = r"E:\JavaAIProject"
DB = "mediquery"
AUDIT2 = ROOT + r"\_kg\alias_audit2.json"
SEED = ROOT + r"\mediquery-demo\backend\src\main\resources\db\seed-kg.sql"
CHUNK = 60


def sql(q, db=DB, quiet=True):
    args = ["mysql", "-uroot", "-p123456", "--default-character-set=utf8mb4", "-N", "-B"]
    if not quiet:
        args = ["mysql", "-uroot", "-p123456", "--default-character-set=utf8mb4", "-v"]
    args += ["-e", q, db]
    p = subprocess.run(args, capture_output=True)
    rows = []
    for line in p.stdout.decode("utf-8", "replace").split("\n"):
        line = line.rstrip("\r")
        if line.strip():
            rows.append(line.split("\t"))
    return rows, p.stderr.decode("utf-8", "replace")


def esc(s):
    return s.replace("\\", "\\\\").replace("'", "''")


def main():
    d = json.load(io.open(AUDIT2, encoding="utf-8"))
    bad = [r for r in d["results"] if r["verdict2"] == "BAD"]
    print("confirmed_bad=%d" % len(bad))

    # 取每条的 symptom_id（审计结果里只有症状名，这里回查一次）
    names = sorted({r["symptom"] for r in bad})
    id_of = {}
    for start in range(0, len(names), 200):
        chunk = names[start:start + 200]
        cond = " OR ".join("name='%s'" % esc(n) for n in chunk)
        for row in sql("SELECT name, id FROM symptom WHERE %s" % cond)[0]:
            id_of[row[0]] = int(row[1])
    missing = [n for n in names if n not in id_of]
    print("symptom names resolved=%d missing=%d" % (len(id_of), len(missing)))

    pairs = []
    for r in bad:
        sid = id_of.get(r["symptom"])
        if sid is None:
            continue
        pairs.append((sid, r["alias"]))
    print("pairs=%d" % len(pairs))

    # —— 可重放的修正块（追加到 seed-kg.sql）——
    blocks = []
    for start in range(0, len(pairs), CHUNK):
        chunk = pairs[start:start + CHUNK]
        conds = " OR ".join("(symptom_id=%d AND alias='%s')" % (sid, esc(a)) for sid, a in chunk)
        blocks.append("DELETE FROM `symptom_alias` WHERE %s;" % conds)
    header = [
        "",
        "-- ============================================================",
        "-- 知识库修正（第三轮·LLM 别名错挂清理，2026-12-06）",
        "--",
        "-- 背景：C 方案用 LLM 批量生成口语别名时，把大量说法挂到了完全无关的症状上，",
        "-- 例如「乳房无缘无故流水 → 发育性骨盆异常」「拉黑便 → 肺泡炎症」",
        "-- 「眼皮耷拉 → 痰呈粘液脓性」。这些别名会把患者直接导到错误的疾病上，",
        "-- 比「召不回」严重得多。",
        "--",
        "-- 做法：两轮 LLM 对照审计（第一轮严口径、第二轮宽口径），两轮都判错挂的共 %d 条，"
        % len(pairs),
        "-- 按 (symptom_id, alias) 自然键删除 —— 不用 id，因为本文件的 alias 是自增的，",
        "-- 重建时 id 与线上库对不上。审计原文见 _kg/alias_audit.json / alias_audit2.json。",
        "-- ============================================================",
    ]
    with io.open(SEED, "a", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(header) + "\n")
        f.write("\n".join(blocks) + "\n")
    print("appended %d delete statements to seed-kg.sql" % len(blocks))

    # —— 打到线上库 ——
    before = int(sql("SELECT COUNT(*) FROM symptom_alias")[0][0][0])
    for i, stmt in enumerate(blocks):
        _, err = sql(stmt)
        if err.strip() and "Warning" not in err:
            print("  stmt %d stderr: %s" % (i, err.strip()[:200]))
    after_rows, err = sql("SELECT COUNT(*) FROM symptom_alias")
    after = int(after_rows[0][0][0])
    print("aliases: %d -> %d (deleted=%d, intended=%d)" % (before, after, before - after, len(pairs)))


if __name__ == "__main__":
    main()
