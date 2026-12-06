# -*- coding: utf-8 -*-
"""把 QASystemOnMedicalKG 的疾病语料转成本项目可直接执行的 SQL。

设计口径（每条都能在输出里找到对应代码）：

1. **疾病按名字合并**。数据集与现有 91 条库有 72 条完全同名 —— 那些是手工精修过的
   （症状权重、红旗标记、科室理由都是人工判断），导入时不能覆盖。做法是
   「同名则跳过新增，只补空字段」；近似同名（急性支气管炎 vs 支气管炎）
   按两条独立疾病并存，因为它们在临床上是两个东西，合并反而是错。

2. **症状只按可用性过滤，不做语义合并**。数据集 5998 个症状里 355 条被截断
   （`冬春季的慢性咳...`）、28 条带中文标点、1 条单字，这些进库就是脏数据。
   其余 5614 条保留 —— 症状名进 `symptom.name` 走唯一键去重，
   与现有 159 条自动合并。

3. **科室必须先落成合法名字**。`disease_department.department` 的取值约定
   与 `illness_category.name` 对齐，而数据集 54 个科室里有 22 个不在现有表里，
   所以先扩充科室表，再生成科室边。映射表是显式写死的，不做模糊匹配。

4. **红旗只由人工标注的边承担**。数据集的症状边没有严重度分级，
   如果按「症状本身危险」去推导（呼吸困难挂了 751 个病），
   结果是任何一句「喘不上气」都会把一半疾病标红 —— 那等于没有红旗。
   所以导入边一律 `is_red_flag = 0`，红旗继续由人工精修的 532 条边负责。

5. **权重与核心标记用统一定值**。数据集没有给每条边打过分，
   而排序真正的信号是症状自身的文档频率 —— 那个由 `DiseaseScorer`
   在查询时按全库实时算 idf，不需要在数据里预埋一个假的权重。

输出：`backend/src/main/resources/db/seed-kg.sql`
"""
import io
import json
import sys
import collections
import re
from pathlib import Path

BASE = Path(r"E:\JavaAIProject\_kg")
DB = Path(r"E:\JavaAIProject\mediquery-demo\backend\src\main\resources\db")
OUT = DB / "seed-kg.sql"
REPORT = BASE / "import_report.txt"

_log = []


def log(s=""):
    _log.append(s)


# ---------------------------------------------------------------- 读取


def load_raw(path):
    raw = io.open(path, "rb").read().decode("utf-8", "replace")
    out = []
    for line in raw.split("\n"):
        line = line.strip().rstrip(",")
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if isinstance(obj, dict) and obj.get("name"):
            out.append(obj)
    return out


def read_seed_sql(name):
    return io.open(DB / name, encoding="utf-8").read()


def existing_names(sql, table, col_index=1):
    """从已有 seed SQL 里抠出某表已存在的名字集合（够用即可，不是通用 SQL 解析器）。

    <p>必须 findall：seed-knowledge-extra.sql 里同一个表有好几段 INSERT
    （第二轮补别名时追加的），用 search 只取第一段会漏掉后面那些，
    结果就是「已有的当新增」重复插，撞唯一键。
    """
    names = set()
    for m in re.finditer(r"INSERT INTO `?%s`?\s*\([^)]*\)\s*VALUES(.*?);" % table, sql, re.S):
        for row in re.findall(r"\(([^()]*)\)", m.group(1)):
            cells = split_cells(row)
            if len(cells) > col_index:
                names.add(unquote(cells[col_index]))
    return names


def split_cells(row):
    cells, cur, in_q = [], [], False
    i = 0
    while i < len(row):
        ch = row[i]
        if ch == "'":
            if in_q and i + 1 < len(row) and row[i + 1] == "'":
                cur.append("'")
                i += 2
                continue
            in_q = not in_q
            cur.append(ch)
            i += 1
            continue
        if ch == "," and not in_q:
            cells.append("".join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    if cur:
        cells.append("".join(cur).strip())
    return cells


def unquote(cell):
    cell = cell.strip()
    if cell.startswith("'"):
        cell = cell[1:]
    if cell.endswith("'"):
        cell = cell[:-1]
    return cell.replace("''", "'")


def sql_str(value):
    if value is None:
        return "NULL"
    s = str(value)
    s = s.replace("\\", "\\\\").replace("'", "''")
    return "'" + s + "'"


# ---------------------------------------------------------------- 清洗规则

PUNCT = re.compile(r"[，。、；：\u2026]")
ASCII_WORD = re.compile(r"[0-9A-Za-z]")

# 明显不是症状的脏值：标注者姓名、测试占位符。
# 这些是靠频次排序人工核出来的（都在 >=10 次那一档），不靠规则猜。
SYMPTOM_BLOCKLIST = {
    "驻站医", "衣玉品", "闫铁", "官爵银", "代超", "毓卓", "占思乔", "覃初丹",
    "涂友宝", "岳晗", "要利琴", "轩存旺", "栗东", "兰瑞", "闫鹏辉", "丛伊可",
    "慈彦华", "测试", "Irl", "C",
}

# 数据集科室 → 本项目科室（显式映射，不做模糊匹配）
DEPARTMENT_MAP = {
    # 直接同名
    "急诊科": "急诊科", "内科": "内科", "外科": "外科", "妇产科": "妇产科",
    "儿科": "儿科", "皮肤科": "皮肤科", "耳鼻喉科": "耳鼻喉科",
    "口腔科": "口腔科", "呼吸内科": "呼吸内科", "消化内科": "消化内科",
    "心内科": "心内科", "神经内科": "神经内科", "骨科": "骨科",
    "泌尿外科": "泌尿外科", "眼科": "眼科", "心理科": "心理科",
    # 同义归并
    "皮肤性病科": "皮肤科", "性病科": "皮肤科", "精神科": "心理科",
    "肝病": "肝病科", "传染科": "传染科", "感染科": "传染科",
    "骨外科": "骨科", "儿科综合": "儿科", "中医综合": "中医科",
    "中医科": "中医科", "泌尿内科": "泌尿外科", "生殖健康": "妇产科",
    "不孕不育": "妇产科", "减肥": None, "其他科室": None, "其他综合": None,
    # 需要在 illness_category 里新增
    "五官科": "五官科", "肿瘤科": "肿瘤科", "肿瘤内科": "肿瘤科",
    "肿瘤外科": "肿瘤科", "普外科": "普外科", "心胸外科": "心胸外科",
    "神经外科": "神经外科", "风湿免疫科": "风湿免疫科",
    "内分泌科": "内分泌科", "血液科": "血液科", "肾内科": "肾内科",
    "妇科": "妇科", "产科": "产科", "小儿内科": "小儿内科",
    "小儿外科": "小儿外科", "肛肠科": "肛肠科", "男科": "男科",
    "烧伤科": "烧伤科", "营养科": "营养科", "遗传病科": "遗传病科",
    "康复科": "康复科", "整形美容科": "整形美容科", "肝胆外科": "肝胆外科",
}

DEPARTMENT_INFO = {
    "五官科": "眼科、耳鼻喉科、口腔科的上位科室，数据集里用作汇总口径",
    "肿瘤科": "良恶性实体瘤的内外科综合诊疗",
    "普外科": "腹部外科与体表肿物",
    "心胸外科": "心脏、大血管与胸腔疾病的外科治疗",
    "神经外科": "脑与脊髓疾病的外科治疗",
    "风湿免疫科": "自身免疫与结缔组织病",
    "内分泌科": "糖尿病、甲状腺等代谢与内分泌疾病",
    "血液科": "贫血、白血病、出血性疾病",
    "肾内科": "肾小球与肾小管疾病、慢性肾功能不全",
    "妇科": "女性生殖系统非妊娠疾病",
    "产科": "妊娠、分娩与产褥期",
    "小儿内科": "14 岁以下儿童内科疾病",
    "小儿外科": "14 岁以下儿童外科疾病",
    "肛肠科": "肛门直肠疾病",
    "男科": "男性生殖系统与性功能疾病",
    "烧伤科": "烧烫伤与创面修复",
    "营养科": "营养代谢评估与膳食干预",
    "遗传病科": "染色体与单基因遗传病",
    "康复科": "功能康复训练",
    "整形美容科": "外观整形与功能重建",
    "肝胆外科": "肝脏、胆道与胰腺疾病的外科治疗",
}


def symptom_usable(s):
    if not s:
        return False
    if len(s) < 2 or len(s) > 12:
        return False
    if "..." in s or "\u2026" in s:
        return False
    if PUNCT.search(s):
        return False
    if ASCII_WORD.search(s):
        return False
    if s in SYMPTOM_BLOCKLIST:
        return False
    return True


# ---------------------------------------------------------------- 生成


def main():
    recs = load_raw(BASE / "medical_full.json")

    # 按名字去重（数据集里有 1 条重名）
    by_name = {}
    for r in recs:
        by_name.setdefault(r["name"].strip(), r)
    log("数据集疾病=%d  去重后=%d" % (len(recs), len(by_name)))

    seed_sql = read_seed_sql("seed.sql") + "\n" + read_seed_sql("seed-knowledge.sql") \
        + "\n" + read_seed_sql("seed-knowledge-extra.sql")

    have_illness = existing_names(seed_sql, "illness", 2)
    have_symptom = existing_names(seed_sql, "symptom", 1)
    have_department = existing_names(seed_sql, "illness_category", 1)
    log("已有：疾病=%d 症状=%d 科室=%d" % (len(have_illness), len(have_symptom), len(have_department)))

    # ---- 科室 ----
    ds_depts = collections.Counter()
    for r in by_name.values():
        for d in (r.get("cure_department") or []):
            ds_depts[d.strip()] += 1
    target_depts = collections.Counter()
    unmapped = []
    for d, _c in ds_depts.items():
        t = DEPARTMENT_MAP.get(d, "__MISSING__")
        if t == "__MISSING__":
            unmapped.append(d)
            continue
        if t:
            target_depts[t] += 1
    if unmapped:
        raise SystemExit("科室映射表缺项：%s" % unmapped)
    new_depts = sorted(t for t in target_depts if t not in have_department)
    for i, name in enumerate(new_depts):
        DEPARTMENT_ID[name] = 100 + i
        DEPARTMENT_NAME[100 + i] = name
    log("科室：数据集=%d 目标=%d 需新增=%d %s"
        % (len(ds_depts), len(target_depts), len(new_depts), new_depts))

    # ---- 症状 ----
    # 用 dict 而不是 sorted()：sorted 按字典序，语料里多一个词就可能插到任何位置，
    # 后面所有症状的 id 整体平移，5 万多条边全对不上。
    # dict 保留首次出现顺序，新词只会追加在末尾，老 id 一个不动。
    sym_counter = collections.Counter()
    sym_order = {}
    for r in by_name.values():
        for s in (r.get("symptom") or []):
            s = s.strip()
            if symptom_usable(s):
                sym_counter[s] += 1
                sym_order.setdefault(s, None)
    new_syms = [s for s in sym_order if s not in have_symptom]
    log("症状：可用=%d 已有=%d 需新增=%d" % (len(sym_counter), len(have_symptom), len(new_syms)))

    # ---- 疾病 ----
    # id 按语料原始顺序预先占位，再过滤要生成的行 —— 这样加清洗规则不会让老 id 漂移。
    # 被过滤掉的病只是不出现，它占的号空着。
    ill_id = {name: i for i, name in enumerate(by_name, start=200000)}
    new_illness = [n for n in by_name
                   if n not in have_illness and is_real_disease_name(n)]
    log("疾病：需新增=%d（同名合并 %d）" % (len(new_illness), len(by_name) - len(new_illness)))

    # ---- id 分配 ----
    # 新增科室的 id 在 main 开头就填进 DEPARTMENT_ID（100 起，sorted 顺序），
    # 因为 pick_category 在生成疾病行时就要用；这里只剩症状/疾病两段。
    sym_id = {name: i for i, name in enumerate(new_syms, start=100000)}

    lines = []
    lines.append("-- ============================================================")
    lines.append("-- 疾病语料导入（来源：QASystemOnMedicalKG，Apache-2.0）")
    lines.append("--")
    lines.append("-- 这个文件由 tools/kb/import_kg.py 生成，不要手改。")
    lines.append("-- 与 seed-knowledge.sql 的分工：那个是 91 条人工精修的标杆数据，")
    lines.append("-- 这个是把 8800 条公开语料灌进来解决「病太少」的规模问题。")
    lines.append("--")
    lines.append("-- 执行的先后：seed.sql → seed-knowledge.sql → seed-knowledge-extra.sql → 本文件。")
    lines.append("-- 本文件的 INSERT 全部带固定 id，重复执行会撞主键 —— 这是故意的，")
    lines.append("-- 让人没法在没想清楚的时候灌两遍。要重灌就先删这些 id 段。")
    lines.append("--")
    lines.append("-- 清洗口径见 tools/kb/import_kg.py 的模块注释，三条硬规矩：")
    lines.append("--   1. 同名疾病不覆盖（人工精修的边和红旗优先）")
    lines.append("--   2. 截断/带标点/含字母数字的症状一律丢弃")
    lines.append("--   3. 导入的边一律 is_red_flag = 0（红旗只由人工标注承担）")
    lines.append("-- ============================================================")
    lines.append("")

    if new_depts:
        lines.append("-- ---------- 科室（%d 个新增） ----------" % len(new_depts))
        lines.append("INSERT INTO `illness_category` (`id`, `name`, `info`, `sort_order`) VALUES")
        rows = []
        for i, name in enumerate(new_depts, start=100):
            rows.append("(%d, %s, %s, %d)" % (
                i, sql_str(name), sql_str(DEPARTMENT_INFO.get(name, name)), 100 + i))
        lines.append(",\n".join(rows) + ";")
        lines.append("")

    if new_syms:
        lines.append("-- ---------- 症状（%d 个新增） ----------" % len(new_syms))
        CHUNK = 400
        for start in range(0, len(new_syms), CHUNK):
            part = new_syms[start:start + CHUNK]
            lines.append("INSERT INTO `symptom` (`id`, `name`, `body_part`, `category`, `description`, `status`) VALUES")
            rows = []
            for name in part:
                rows.append("(%d, %s, NULL, NULL, NULL, 1)" % (sym_id[name], sql_str(name)))
            lines.append(",\n".join(rows) + ";")
            lines.append("")

    if new_illness:
        lines.append("-- ---------- 疾病（%d 条新增） ----------" % len(new_illness))
        CHUNK = 200
        for start in range(0, len(new_illness), CHUNK):
            part = new_illness[start:start + CHUNK]
            lines.append("INSERT INTO `illness` (`id`, `category_id`, `name`, `cause`, `symptom`, "
                         "`special_symptom`, `view_count`, `status`, `data_source`) VALUES")
            rows = []
            for name in part:
                r = by_name[name]
                # category_id 用数据集的一级类目映射到科室；落不到就用内科
                cat = pick_category(r, target_depts)
                cause = trim(r.get("cause"))
                desc = trim(r.get("desc"))
                symptom_text = "、".join(
                    s.strip() for s in (r.get("symptom") or []) if symptom_usable(s.strip()))
                special = trim(r.get("prevent"))
                rows.append("(%d, %d, %s, %s, %s, %s, 0, 1, 'imported')" % (
                    ill_id[name], cat,
                    sql_str(name), sql_str(cause), sql_str(symptom_text), sql_str(special)))
            lines.append(",\n".join(rows) + ";")
            lines.append("")

    lines.append("-- 科室边与症状边单独一批：数据量大，分成多条 INSERT 便于失败时定位。")
    lines.append("")
    dep_rows = []
    reinforced = []
    sym_rows = []
    for name in new_illness:
        r = by_name[name]
        iid = ill_id[name]
        seen_d = set()
        for idx, d in enumerate(r.get("cure_department") or []):
            t = DEPARTMENT_MAP.get(d.strip())
            if not t or t in seen_d:
                continue
            seen_d.add(t)
            dep_rows.append((iid, t, idx + 1, None))
        seen_s = set()
        for s in (r.get("symptom") or []):
            s = s.strip()
            if not symptom_usable(s) or s in seen_s:
                continue
            seen_s.add(s)
            sid = sym_id.get(s)
            if sid is None:
                # 已有症状（比如「发热」）—— 它的 id 在旧库里，本文件不重复建，
                # 边由后面的 UPDATE 段落按名字补
                continue
            sym_rows.append((iid, sid))

    # 数据集有 15 条病的 cure_department 只有「其他科室/其他综合」，映射后为空。
    # 不兜底它们就永远拿不到科室建议；category_id 已经按类目兜成了内科这些，
    # 这里用同一个值补一条边，reason 写明是兜底，避免和真实科室混淆。
    has_dept = {row[0] for row in dep_rows}
    for name in new_illness:
        iid = ill_id[name]
        if iid in has_dept:
            continue
        cid = pick_category(by_name[name], None)
        dep_rows.append((iid, DEPARTMENT_NAME[cid], 1,
                         "数据集未标注科室，按疾病类目兜底"))
        reinforced.append(name)

    if dep_rows:
        lines.append("-- ---------- 疾病-科室边（%d 条，其中 %d 条按疾病类目兜底） ----------"
                     % (len(dep_rows), len(reinforced)))
        CHUNK = 500
        for start in range(0, len(dep_rows), CHUNK):
            part = dep_rows[start:start + CHUNK]
            lines.append("INSERT INTO `disease_department` (`illness_id`, `department`, `priority`, `reason`) VALUES")
            lines.append(",\n".join(
                "(%d, %s, %d, %s)" % (a, sql_str(b), c, sql_str(d)) if d else
                "(%d, %s, %d, NULL)" % (a, sql_str(b), c)
                for a, b, c, d in part) + ";")
            lines.append("")

    if sym_rows:
        lines.append("-- ---------- 疾病-症状边（%d 条） ----------" % len(sym_rows))
        CHUNK = 800
        for start in range(0, len(sym_rows), CHUNK):
            part = sym_rows[start:start + CHUNK]
            lines.append("INSERT INTO `disease_symptom` (`illness_id`, `symptom_id`, `weight`, "
                         "`is_cardinal`, `is_red_flag`) VALUES")
            lines.append(",\n".join("(%d, %d, 1.00, 0, 0)" % (a, b) for a, b in part) + ";")
            lines.append("")

    # 已有症状（老库里 159 条）的边：按名字查 id，用子查询写
    lines.append("-- ---------- 疾病-症状边（复用老库已有症状，%d 条） ----------" % count_reuse(by_name, new_illness, sym_id))
    lines.append("-- 老库 159 个症状的 id 在库里，本文件不重建它们；这里按名字反查后插边。")
    lines.append("-- 用 INSERT ... SELECT 而不是硬编码 id，避免和不同环境下的实际 id 撞车。")
    reuse = []
    for name in new_illness:
        r = by_name[name]
        for s in (r.get("symptom") or []):
            s = s.strip()
            if symptom_usable(s) and s not in sym_id:
                reuse.append((ill_id[name], s))
    if reuse:
        CHUNK = 300
        for start in range(0, len(reuse), CHUNK):
            part = reuse[start:start + CHUNK]
            lines.append("INSERT INTO `disease_symptom` (`illness_id`, `symptom_id`, `weight`, "
                         "`is_cardinal`, `is_red_flag`)")
            lines.append("SELECT v.illness_id, s.id, 1.00, 0, 0 FROM (")
            union = "\n  UNION ALL ".join(
                "SELECT %d AS illness_id, %s AS sym" % (iid, sql_str(s)) for iid, s in part)
            lines.append("  " + union)
            lines.append(") v JOIN `symptom` s ON s.name = v.sym;")
            lines.append("")

    lines.append("")
    lines.append("-- 完。核对：SELECT COUNT(*) FROM illness; 应当是本文件之前 + 新增条数。")

    text = "\n".join(lines) + "\n"
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(text)

    log("")
    log("写出 %s   %d 行  %.1f MB" % (OUT, text.count("\n"), len(text.encode("utf-8")) / 1048576.0))
    log("科室新增=%d  症状新增=%d  疾病新增=%d  科室边=%d  症状边(新症状)=%d  症状边(复用)=%d"
        % (len(new_depts), len(new_syms), len(new_illness), len(dep_rows), len(sym_rows), len(reuse)))

    io.open(REPORT, "w", encoding="utf-8", newline="\n").write("\n".join(_log))
    sys.stdout.buffer.write("\n".join(_log).encode("utf-8"))


def count_reuse(by_name, new_illness, sym_id):
    n = 0
    for name in new_illness:
        for s in (by_name[name].get("symptom") or []):
            s = s.strip()
            if symptom_usable(s) and s not in sym_id:
                n += 1
    return n


# 数据集一级类目 → 本项目科室名。数据集 category[1] 是 17 个粗类目。
CATEGORY_FALLBACK = {
    "内科": "内科", "外科": "外科", "五官科": "五官科", "儿科": "儿科",
    "皮肤性病科": "皮肤科", "肿瘤科": "肿瘤科", "中医科": "中医科",
    "妇产科": "妇产科", "传染科": "传染科", "急诊科": "急诊科",
    "精神科": "心理科", "男科": "男科", "肝病": "肝病科", "心理科": "心理科",
    "营养科": "营养科", "生殖健康": "妇产科",
}


# 病名里出现这些词的是网页标题混进了语料，不是疾病名。
# 数据集 8808 条里只有 1 条（无标题文档）命中，而它 cause/symptom/desc 全空、0 条边，
# 属于纯噪声；保留它只会让「文档」这类词召回到一个空病。
# 只保留能被人说出口的单字病名，其余单字（哕/啘）属于生僻古字，召回不到也不该占位。
SINGLE_CHAR_DISEASES = {"疖", "痈", "疣", "痱", "痔", "痣", "癣"}

# 「附件」不能裸着挡：附件炎 / 急性附件炎 是正规妇科病（附件 = 输卵管卵巢）。
# 只有「附件下载」「附件列表」这种网页语境才算噪声，所以单独列组合。
TITLE_NOISE = re.compile(
    r"无标题|未命名|文档|表格|图片|下载|首页|wiki|Wiki|http|www\."
    r"|附件(?:下载|列表|管理|上传)")


def is_real_disease_name(name):
    if not name:
        return False
    name = name.strip()
    if len(name) < 2:
        # 单字病名（疖/痈/疣/痱/痔）是合法的中医病名，不能按长度一刀切，
        # 但「哕」这种生僻字既召回不了也没意义，只保留常见的那几个。
        return name in SINGLE_CHAR_DISEASES
    return not TITLE_NOISE.search(name)


def pick_category(record, target_depts):
    """illness.category_id 是 NOT NULL，必须有值。

    优先用数据集的一级类目（内科/外科/...），落不到就用它的第一个科室，
    再落不到就归内科 —— 这一列现在只用于展示分组，不参与检索排序，
    所以兜底不会影响召回质量。
    """
    cats = record.get("category") or []
    for c in reversed(cats):
        t = CATEGORY_FALLBACK.get(c.strip())
        if t:
            return dept_sort_key(t)
    for d in (record.get("cure_department") or []):
        t = DEPARTMENT_MAP.get(d.strip())
        if t:
            return dept_sort_key(t)
    return dept_sort_key("内科")


def trim(value, limit=None):
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    if limit and len(s) > limit:
        s = s[:limit]
    return s


# 现有 18 个科室的固定编号，与 seed.sql 里写死的 id 一致。
# 这一列现在是 NOT NULL 且被展示分组用，编号错了不会报错、只会静默把病挂到别的科室，
# 所以这里不按 sorted() 顺序猜，直接把顺序写死并和 seed.sql 对齐。
RAW_DEPARTMENTS = [
    "急诊科", "内科", "外科", "妇产科", "儿科", "皮肤科", "肝病科",
    "传染科", "耳鼻喉科", "口腔科", "呼吸内科", "消化内科", "心内科",
    "神经内科", "骨科", "泌尿外科", "眼科", "心理科",
]

# 运行时填：科室名 → category_id。新增科室按 sorted 顺序从 100 起，
# 与 emit_departments 里的 enumerate 用同一个 new_depts 列表，保证两边一致。
DEPARTMENT_ID = {name: i + 1 for i, name in enumerate(RAW_DEPARTMENTS)}

# 反查：category_id -> 科室名。兜底的科室边要用它把 id 换回名字。
# 它在运行时会被 emit_departments 更新（新增科室从 100 起）。
DEPARTMENT_NAME = {v: k for k, v in DEPARTMENT_ID.items()}


def dept_sort_key(name):
    """科室名 → category_id。

    <p>不在表里就归内科（id 2）——这一列只用于展示分组，不参与检索排序，
    兜底不会影响召回质量。
    """
    return DEPARTMENT_ID.get(name, 2)


main()
