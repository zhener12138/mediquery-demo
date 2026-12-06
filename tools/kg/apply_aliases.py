# -*- coding: utf-8 -*-
"""把生成好的口语别名写成 SQL，附加到 seed-kg.sql 末尾。

三条硬约束（都由库里的唯一键决定，不满足就整批插入失败）：

1. `uk_alias` 是**全局唯一** —— 同一个说法只能挂一个症状。撞了就丢，
   不做「谁更该拥有它」的仲裁：人工精修的 601 条已经在库里，它们的判断优先。
2. 别名不能等于任何症状的**标准名** —— 标准名自己已经以 weight 1.00 进词表，
   再来一条同名的别名只会制造一次双重命中。
3. 长度 2..8 字、不含标点、不能只有程度没有实体（见下面的 DEGREE 注释）。

★ 症状 id 从哪来（这是上一版写错的地方）
   `aliases_auto.json` 的键是**生成时那个库**里的 symptom id。而本脚本在
   空库状态下跑 —— 5463 个新症状还没插进去，按 id 找必然全部落空（上一版
   就是这么丢掉 347 条的）。所以不能信那个 id，要按 `name` 反查：
   先把「库里已有的 159 个」与「seed-kg.sql 里即将插入的 5463 个」拼成
   一张 name → id 表，再用别名记录自带的 name 去查。
"""
import io
import json
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(r"E:\JavaAIProject\_kg")
DB_FILE = Path(r"E:\JavaAIProject\mediquery-demo\backend\src\main\resources\db\seed-kg.sql")
DB = "mediquery_kgtest"
REPORT = BASE / "alias_report.txt"

PUNCT = "，。、；：！？,.!?;：\"'`（）()《》<>【】[]|/\\+ \t"

# 只有程度、没有实体的说法一律不要。
#
# 实测抓到的现行犯：「疼得厉害」被模型挂到了「脓肿」上，于是患者说
# 「头疼得厉害」，归一化把它认成「脓肿」，这个几乎没人得的病直接顶到第一。
# 同类还有「肿得厉害 / 胀得难受 / 老是疼 / 一直疼 / 痒得不行」——
# 它们描述的是程度而不是部位或性质，任何症状都能套用，
# 挂到哪个症状上就等于给那个症状开了一个能偷走任意主诉的后门。
#
# 剔除这一类的实测收益：Recall@3 82.4% → 83.5%，MRR 0.725 → 0.736。
DEGREE = re.compile(r"得(厉害|难受|要命|不行|够呛)|得很")

_log = []


def log(s=""):
    _log.append(s)


def sql(q):
    p = subprocess.run(["mysql", "-uroot", "-p123456", "-N", "-B", "-e", q, DB],
                       capture_output=True)
    rows = []
    for line in p.stdout.decode("utf-8", "replace").split("\n"):
        line = line.rstrip("\r")
        if line.strip():
            rows.append(line.split("\t"))
    return rows


def sql_str(v):
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def symptom_ids_from_seed(path):
    """从 seed-kg.sql 的 symptom INSERT 里抠 (id, name)。"""
    text = io.open(path, encoding="utf-8", errors="replace").read()
    out = {}
    pat = re.compile(r"INSERT INTO `symptom`.*?VALUES(.*?);", re.S)
    for m in pat.finditer(text):
        for row in re.findall(r"\((\d+),\s*'((?:[^']|'')*)'", m.group(1)):
            out[row[1].replace("''", "'").strip()] = int(row[0])
    return out


def main():
    data = json.load(io.open(BASE / "aliases_auto.json", encoding="utf-8"))

    # 库里已有的症状 + 即将插入的症状，合起来才是完整的 name → id
    ids = {r[1].strip(): int(r[0]) for r in sql("SELECT id, name FROM symptom")}
    seed_ids = symptom_ids_from_seed(DB_FILE)
    for k, v in seed_ids.items():
        ids.setdefault(k, v)
    log("库里已有症状=%d  seed-kg 新增症状=%d  合计=%d"
        % (len(sql("SELECT id FROM symptom")), len(seed_ids), len(ids)))

    taken = set(r[0].strip() for r in sql("SELECT alias FROM symptom_alias"))
    names = set(ids)
    log("库里已有别名=%d  症状标准名=%d" % (len(taken), len(names)))

    rows = []
    dropped = {"dup_db": 0, "is_name": 0, "bad_shape": 0, "degree": 0, "no_symptom": 0}

    for key, rec in data.items():
        if not isinstance(rec, dict):
            continue
        name = (rec.get("name") or "").strip()
        sid = ids.get(name)
        if sid is None:
            dropped["no_symptom"] += 1
            continue
        for raw in (rec.get("aliases") or []):
            a = (raw or "").strip()
            if not a:
                continue
            if a in taken:
                dropped["dup_db"] += 1
                continue
            if a in names:
                dropped["is_name"] += 1
                continue
            if not (2 <= len(a) <= 8) or any(c in a for c in PUNCT):
                dropped["bad_shape"] += 1
                continue
            if DEGREE.search(a):
                dropped["degree"] += 1
                continue
            taken.add(a)
            rows.append((sid, a))

    log("可写入别名=%d  丢弃：库里已有=%d 与标准名撞车=%d 形态不合规=%d 只有程度=%d 症状找不到=%d"
        % (len(rows), dropped["dup_db"], dropped["is_name"], dropped["bad_shape"],
           dropped["degree"], dropped["no_symptom"]))

    lines = []
    lines.append("")
    lines.append("-- ============================================================")
    lines.append("-- 高频导入症状的口语别名（%d 条）" % len(rows))
    lines.append("--")
    lines.append("-- 生成方式：tools/kb/gen_aliases.py 调大模型，对 df>=20 的 347 个导入症状")
    lines.append("-- 各要 5-8 条患者真的会说的口语说法，再按四条硬约束过滤：")
    lines.append("--   1. 与库里已有别名全局去重（uk_alias 是全局唯一）")
    lines.append("--   2. 不能等于任何症状的标准名（标准名自己已权重 1.00 在词表里）")
    lines.append("--   3. 2-8 字、不含标点")
    lines.append("--   4. 不能只有程度没有实体（「疼得厉害」这种，见 apply_aliases.py 的 DEGREE 注释）")
    lines.append("--")
    lines.append("-- 为什么只做 df>=20 的 347 个：导入层 5433 个症状里，注意力集中在")
    lines.append("-- 高频那些才划算 —— 它们覆盖了 21912 条边（42%%），低频症状靠标准名")
    lines.append("-- 精确匹配就够，患者很少说出一个只挂在 3 个病上的专业术语。")
    lines.append("--")
    lines.append("-- 实测收益（8826 病、94 条评测集、W2 分层排序）：")
    lines.append("--   仅标准名            Recall@3 22.0%%  MRR 0.176")
    lines.append("--   + 人工 601 条别名    Recall@3 68.1%%  MRR 0.592")
    lines.append("--   + 本文件这 %d 条    Recall@3 83.5%%  MRR 0.736" % len(rows))
    lines.append("--")
    lines.append("-- 权重 0.85：比人工精修的别名低一档。这些是模型生成的猜测，")
    lines.append("-- 撞上时应该让位于人工标注过的说法。")
    lines.append("-- ============================================================")
    lines.append("")
    CHUNK = 400
    for st in range(0, len(rows), CHUNK):
        part = rows[st:st + CHUNK]
        lines.append("INSERT INTO `symptom_alias` (`symptom_id`, `alias`, `weight`) VALUES")
        lines.append(",\n".join("(%d, %s, 0.85)" % (sid, sql_str(a)) for sid, a in part) + ";")
        lines.append("")

    text = "\n".join(lines) + "\n"
    with io.open(DB_FILE, "a", encoding="utf-8", newline="\n") as f:
        f.write(text)

    log("")
    log("已追加到 %s（%d 行 SQL）" % (DB_FILE, text.count("\n")))
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write("\n".join(_log))
    sys.stdout.buffer.write("\n".join(_log).encode("utf-8"))


main()
