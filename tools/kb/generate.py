# -*- coding: utf-8 -*-
"""知识库 SQL 生成器（增量模式）。

用法：
    py generate.py            # 校验 + 生成 SQL 到 ../out/*.sql
    py generate.py --check    # 只校验，不写文件

三个输入文件（symptoms / diseases_resp / diseases_digest / diseases_misc）
都是普通 Python 模块，import 进来就是数据。生成前先跑 schema.validate，
一条错都不许过 —— 因为这里产出的 SQL 会被 Flyway 之外的人手工执行，
挂到不存在的症状上不会有任何报错，只会在检索时静默少一条边。

## 为什么是「增量」

第一版我按「新数据自成一套 id」写，生成出来的 SQL 直接 INSERT symptom(id=1..)
—— 会撞上 seed-knowledge.sql 已经占用的 1-53。更麻烦的是：

  - 50 个症状名与老数据重名（发热、咳嗽、头痛…），双份会让同一条边挂两次；
  - 4 个疾病名与老数据重名（病毒性感冒、偏头痛、骨折、湿疹），
    老的 disease_symptom 边挂老 id、新的挂新 id，检索时同一病出现两次；
  - symptom_alias 的 `uk_alias` 是全局唯一，新旧相同的口语说法直接主键冲突。

所以本文件先解析 seed.sql 与 seed-knowledge.sql 里已占用的 id 与名字，
新数据只补「老数据没有的那部分」，重名的复用老 id。
"""
from __future__ import annotations

import argparse
import io
import re
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

import diseases_digest
import diseases_misc
import diseases_resp
from schema import Alias, Disease, Symptom, validate
from symptoms import ALIASES, SYMPTOMS

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / 'out'
DB = HERE.parent.parent / 'backend' / 'src' / 'main' / 'resources' / 'db'

SEED = DB / 'seed.sql'
SEED_KNOWLEDGE = DB / 'seed-knowledge.sql'
# 上一次生成的增量文件。存在就必须一起读进来，否则第二次跑会把同一批
# 症状/别名/边再生成一遍（撞 uk_alias、uk_disease_symptom，或静默出重复边）。
SEED_EXTRA = DB / 'seed-knowledge-extra.sql'

# 科室表。原 10 个来自 seed.sql 的 illness_category，新增 8 个是因为
# TriageRuleEngine.DEPARTMENT_HINTS 早就会推荐它们 —— 表里没这几个科室，
# disease_department 就挂不上去，问诊时「建议挂哪个科」只能空着。
DEPARTMENTS: Dict[str, str] = {
    # ---- 原有 10 个（seed.sql 已建，这里只用于校验名字合法）----
    '急诊科': '急危重症首诊',
    '内科': '未分化症状与常见内科病',
    '外科': '创伤与需手术处理的疾病',
    '妇产科': '女性生殖系统疾病与孕产',
    '儿科': '十四岁以下儿童疾病',
    '皮肤科': '皮肤黏膜疾病',
    '肝病科': '肝脏疾病',
    '传染科': '法定传染病',
    '耳鼻喉科': '耳鼻咽喉疾病',
    '口腔科': '牙与口腔疾病',
    # ---- 新增 8 个 ----
    '呼吸内科': '气管支气管肺与胸膜疾病',
    '消化内科': '食管胃肠肝胆胰内科疾病',
    '心内科': '心脏与大血管疾病',
    '神经内科': '脑与周围神经疾病',
    '骨科': '骨关节与运动系统损伤',
    '泌尿外科': '泌尿系与男性生殖系统外科疾病',
    '眼科': '眼与附属器疾病',
    '心理科': '情绪与精神行为问题',
}

# 药品表。键是药名，值是 (keyword, effect, interaction, contraindication,
# usage_dosage, type)。type: 0 西药 / 1 中药 / 2 中成药。
# 只收录知识库里真的能被某条疾病-用药边引用的药 —— 空挂的药除了让
# 药品数看起来大，对问诊没有任何帮助。
MEDICINES: Dict[str, tuple] = {
    '布洛芬': (
        '解热镇痛 非甾体抗炎',
        '缓解轻中度疼痛（头痛、牙痛、关节痛、痛经）与退热',
        '与阿司匹林、华法林合用增加出血风险；与利尿剂、降压药合用减弱后者疗效',
        '活动性消化道溃疡、严重心衰、妊娠晚期、对非甾体抗炎药过敏者禁用',
        '口服，成人一次 0.2-0.4g，每 4-6 小时一次；24 小时不超过 1.2g，连续使用不超过 3 天',
        0,
    ),
    '对乙酰氨基酚': (
        '解热镇痛 退烧药',
        '用于感冒发热、头痛、关节痛，对胃肠道刺激较小',
        '与含对乙酰氨基酚的复方感冒药同服易过量；长期饮酒者肝毒性风险升高',
        '严重肝功能不全者禁用；每日总量不超过 2g',
        '口服，成人一次 0.5g，每 4-6 小时一次；24 小时不超过 2g',
        0,
    ),
    '阿莫西林': (
        '青霉素类 抗生素 抗菌',
        '敏感细菌引起的呼吸道、泌尿道、皮肤软组织感染',
        '与别嘌醇合用皮疹发生率升高；可能减弱口服避孕药效果',
        '青霉素过敏者禁用；传染性单核细胞增多症患者禁用',
        '口服，成人一次 0.5g，每 6-8 小时一次，疗程遵医嘱',
        0,
    ),
    '头孢克肟': (
        '头孢菌素 抗生素 抗菌',
        '敏感菌引起的支气管炎、尿路感染、中耳炎',
        '与强利尿剂合用可能增加肾毒性',
        '对头孢菌素过敏者禁用；用药期间及停药后一周内避免饮酒',
        '口服，成人一次 100mg，一日两次，疗程遵医嘱',
        0,
    ),
    '阿奇霉素': (
        '大环内酯类 抗生素',
        '支原体、衣原体及部分细菌引起的呼吸道感染',
        '与含铝镁抗酸药同服降低吸收，需间隔两小时',
        '对大环内酯类过敏者禁用；肝功能不全者慎用',
        '口服，成人首日 0.5g，之后一日 0.25g，总疗程 3-5 天',
        0,
    ),
    '奥美拉唑': (
        '质子泵抑制剂 抑酸 护胃',
        '胃食管反流、消化性溃疡、应激性溃疡的抑酸治疗',
        '可降低氯吡格雷活性；长期使用可能影响钙与维生素 B12 吸收',
        '对本品过敏者禁用；长期使用需评估必要性',
        '口服，一次 20mg，一日一次，早餐前服用',
        0,
    ),
    '蒙脱石散': (
        '止泻 肠道黏膜保护',
        '急慢性腹泻的对症处理',
        '与其他口服药同服需间隔一小时以上，否则影响吸收',
        '肠梗阻患者禁用',
        '口服，成人一次 3g，一日三次，倒入半杯温水中混匀服用',
        0,
    ),
    '口服补液盐': (
        '补液 电解质',
        '腹泻、呕吐导致的轻中度脱水与电解质丢失',
        '与牛奶同服可加重腹泻',
        '少尿或无尿、严重心肾功能不全者慎用',
        '按说明书用温水冲服，少量多次饮用',
        0,
    ),
    '氯雷他定': (
        '抗组胺 抗过敏',
        '过敏性鼻炎、荨麻疹等过敏性疾病引起的瘙痒与风团',
        '与酮康唑等肝酶抑制剂合用可升高血药浓度',
        '对本品过敏者禁用；严重肝功能不全者需减量',
        '口服，成人一次 10mg，一日一次',
        0,
    ),
    '999感冒灵颗粒': (
        '感冒 解热镇痛 中成药',
        '感冒引起的头痛、发热、鼻塞、流涕、咽痛',
        '含对乙酰氨基酚，不可与其他含该成分的感冒药同服，否则过量伤肝',
        '严重肝肾功能不全者禁用；服药期间不得饮酒',
        '开水冲服，一次一袋，一日三次',
        2,
    ),
    '999皮炎平': (
        '外用 糖皮质激素 抗炎止痒',
        '湿疹、接触性皮炎、神经性皮炎引起的红斑与瘙痒',
        '不宜大面积长期使用；面部、腋下、腹股沟等薄嫩皮肤处慎用',
        '皮肤破溃感染处禁用；对本品过敏者禁用',
        '外用，薄涂于患处，一日二至三次',
        0,
    ),
    '开塞露': (
        '通便 润滑',
        '便秘的对症处理，尤其粪便干硬嵌顿时',
        '长期使用会降低排便反射敏感性',
        '肠梗阻、不明原因腹痛者禁用',
        '外用，一次一支，挤入直肠，保留数分钟后排便',
        0,
    ),
    '三九胃泰颗粒': (
        '中成药 胃药 理气止痛',
        '慢性胃炎、胃溃疡引起的上腹疼痛、反酸、嗳气',
        '不宜与滋补性中药同服',
        '孕妇慎用；服药期间忌食辛辣生冷',
        '开水冲服，一次一袋，一日两次',
        2,
    ),
    '甲硝唑片': (
        '硝基咪唑类 抗菌 抗原虫',
        '牙周炎、滴虫性阴道炎、厌氧菌感染',
        '与酒精同用可致双硫仑样反应，用药期间及停药后三天内禁酒',
        '妊娠早期、哺乳期慎用；对硝基咪唑类过敏者禁用',
        '口服，一次 0.2g，一日三次，疗程遵医嘱',
        0,
    ),
    '二甲双胍': (
        '双胍类 降糖',
        '2 型糖尿病的一线用药，尤其超重患者',
        '与造影剂同用需暂停；可能加重肾功能不全者的乳酸酸中毒风险',
        '严重肾功能不全、急性感染、缺氧状态者禁用',
        '口服，一次 0.5g，一日二至三次，随餐服用',
        0,
    ),
    '硝酸甘油': (
        '硝酸酯类 扩张冠状动脉',
        '心绞痛发作时舌下含服缓解胸痛',
        '与西地那非等磷酸二酯酶抑制剂同用可致严重低血压，属绝对禁忌',
        '严重低血压、肥厚型梗阻性心肌病者禁用',
        '舌下含服，一次 0.5mg，五分钟可重复一次，最多三次，不缓解立即就医',
        0,
    ),
    '沙丁胺醇气雾剂': (
        '支气管扩张剂',
        '支气管哮喘、慢阻肺急性发作时的喘息缓解',
        '频繁使用提示病情控制不佳，需调整控制药物',
        '对本品过敏者禁用；甲亢、心律失常者慎用',
        '吸入，一次一至两揿，必要时使用，一日不超过八揿',
        0,
    ),
    '炉甘石洗剂': (
        '外用 止痒 收敛',
        '荨麻疹、湿疹、痱子引起的瘙痒',
        '不宜用于有渗出的皮损与破损皮肤',
        '对本品过敏者禁用',
        '外用，摇匀后涂于患处，一日二至三次',
        0,
    ),
    '妇科千金片': (
        '中成药 清热除湿 妇科',
        '盆腔炎、附件炎引起的下腹疼痛与白带异常',
        '不宜与寒凉食物同服',
        '孕妇禁用；月经期慎用',
        '口服，一次 6 片，一日三次',
        2,
    ),
    '坦索罗辛': (
        'α受体阻滞剂 改善排尿',
        '良性前列腺增生引起的排尿困难、尿频',
        '与降压药合用可能加重体位性低血压',
        '对本品过敏者禁用；体位性低血压患者慎用',
        '口服，一次 0.2mg，一日一次，睡前服用',
        0,
    ),
    '别嘌醇': (
        '降尿酸',
        '痛风缓解期的长期降尿酸治疗',
        '急性发作期不宜新启用；与硫唑嘌呤合用显著增加毒性',
        '对本品过敏、严重肝肾功能不全者禁用',
        '口服，一次 0.1g，一日一次，从小剂量起始',
        0,
    ),
}


def parse_edges(sql: str, table: str) -> Set[Tuple[int, int]]:
    """抠出某张边表的 (第一列 id, 第二列 id) 集合，用于跳过已存在的边。

    为什么必须做：`disease_symptom` 有 `uk_disease_symptom(illness_id, symptom_id)`，
    `disease_department` 有 `uk_disease_department(illness_id, department)`。
    4 个重名疾病（病毒性感冒/偏头痛/骨折/湿疹）复用了老 illness id，
    而它们的新边里必然有「鼻塞」「头痛」这种老边已经挂过的组合 ——
    不跳过就整条 INSERT 失败，一条都进不去。
    """
    pattern = re.compile(
        r'INSERT\s+INTO\s+`?' + table + r'`?\s*\([^)]*\)\s*VALUES',
        re.IGNORECASE,
    )
    edges: Set[Tuple[int, int]] = set()
    for block in pattern.finditer(sql):
        body = scan_until_semicolon(sql, block.end())
        for m in re.finditer(r'\(([^()]*)\)', body):
            cols = split_values(m.group(1))
            if len(cols) < 2:
                continue
            first, second = cols[0].strip(), cols[1].strip()
            if first.isdigit() and second.isdigit():
                edges.add((int(first), int(second)))
    return edges


def parse_edge_flags(sql: str, table: str = 'disease_symptom'
                     ) -> Dict[Tuple[int, int], Tuple[float, int, int]]:
    """抠出边表已有的 (第一列, 第二列) -> (weight, is_cardinal, is_red_flag)。

    为什么要连标记一起读：追加数据时经常不是「加一条新边」，而是
    「这条边早就有，但红旗标记标错了」。只做 `if pair in taken: continue`
    会把这些修正全部丢掉 —— 数据源里改好了，SQL 里一点没变。

    同时把文件里已有的 UPDATE 也吸收进来，否则每次生成都会重复吐同一批
    UPDATE（标记又被打回原值 → 又算出差异），文件就永远不幂等。
    """
    pattern = re.compile(
        r'INSERT\s+INTO\s+`?' + table + r'`?\s*\([^)]*\)\s*VALUES',
        re.IGNORECASE,
    )
    flags: Dict[Tuple[int, int], Tuple[float, int, int]] = {}
    for block in pattern.finditer(sql):
        body = scan_until_semicolon(sql, block.end())
        for m in re.finditer(r'\(([^()]*)\)', body):
            cols = split_values(m.group(1))
            if len(cols) < 5:
                continue
            first, second = cols[0].strip(), cols[1].strip()
            if not (first.isdigit() and second.isdigit()):
                continue
            try:
                weight = float(cols[2].strip())
                cardinal = int(cols[3].strip())
                red_flag = int(cols[4].strip())
            except ValueError:
                continue
            flags[(int(first), int(second))] = (weight, cardinal, red_flag)

    update = re.compile(
        r'UPDATE\s+`?' + table + r'`?\s+SET\s+`?weight`?\s*=\s*([\d.]+)\s*,\s*'
        r'`?is_cardinal`?\s*=\s*(\d+)\s*,\s*`?is_red_flag`?\s*=\s*(\d+)\s+'
        r'WHERE\s+`?illness_id`?\s*=\s*(\d+)\s+AND\s+`?symptom_id`?\s*=\s*(\d+)',
        re.IGNORECASE,
    )
    for m in update.finditer(sql):
        flags[(int(m.group(4)), int(m.group(5)))] = (
            float(m.group(1)), int(m.group(2)), int(m.group(3)))
    return flags


def parse_department_edges(sql: str) -> Set[Tuple[int, str]]:
    """disease_department 的第二列是科室名（字符串），单独引。"""
    pattern = re.compile(
        r'INSERT\s+INTO\s+`?disease_department`?\s*\([^)]*\)\s*VALUES',
        re.IGNORECASE,
    )
    edges: Set[Tuple[int, str]] = set()
    for block in pattern.finditer(sql):
        body = scan_until_semicolon(sql, block.end())
        for m in re.finditer(r'\(([^()]*)\)', body):
            cols = split_values(m.group(1))
            if len(cols) < 2:
                continue
            first = cols[0].strip()
            if first.isdigit():
                edges.add((int(first), unquote(cols[1])))
    return edges


def parse_insert_rows(sql: str, table: str, name_col: int = 1) -> List[Tuple[int, str]]:
    """从 SQL 里抠出某张表 INSERT 语句的 (id, name) 列表。

    `name_col` 是名字在 VALUES 元组里的列下标（0 起）。不同表的布局不一样：
        illness_category  (id, name, ...)          -> name_col=1
        illness           (id, category_id, name,…) -> name_col=2
        symptom           (id, name, ...)           -> name_col=1
        medicine          (id, name, ...)           -> name_col=1

    第一版一律按 name_col=1 取，结果 `illness` 取到的是 category_id 之后的
    那个位置——它其实是 name，但被当成数字列跳过了，于是「已存在的 10 个病」
    解析成空，生成器以为 86 个病全新，重复插入 4 个重名的病。
    不写 SQL 解析器，但要写对列号。
    """
    pattern = re.compile(
        r'INSERT\s+INTO\s+`?' + table + r'`?\s*\([^)]*\)\s*VALUES',
        re.IGNORECASE,
    )
    rows: List[Tuple[int, str]] = []
    for block in pattern.finditer(sql):
        body = scan_until_semicolon(sql, block.end())
        for m in re.finditer(r'\(([^()]*)\)', body):
            cols = split_values(m.group(1))
            if len(cols) <= name_col:
                continue
            raw_id = cols[0].strip()
            if not raw_id.isdigit():
                continue
            rows.append((int(raw_id), unquote(cols[name_col])))
    return rows


def scan_until_semicolon(sql: str, start: int) -> str:
    """从 start 往后取到「引号外的第一个分号」为止。

    第一版用正则 `(.*?);` 懒匹配，遇到 `medicine` 表就废了 —— 用法说明里
    有「成人一次0.5g,每6-8小时一次;儿童按体重…」这种**字符串内部的分号**，
    懒匹配在它那里就收尾，整个药品块被截成半条记录，解析结果 0 条，
    于是生成器以为 7 个药全要新建，与新数据里重名的布洛芬/阿莫西林撞主键。
    """
    out: List[str] = []
    in_quote = False
    i = start
    while i < len(sql):
        ch = sql[i]
        if in_quote:
            if ch == "'":
                if i + 1 < len(sql) and sql[i + 1] == "'":
                    out.append("''")
                    i += 2
                    continue
                in_quote = False
            out.append(ch)
        else:
            if ch == "'":
                in_quote = True
                out.append(ch)
            elif ch == ';':
                break
            else:
                out.append(ch)
        i += 1
    return ''.join(out)


def split_values(body: str) -> List[str]:
    """按逗号切 VALUES 元组，但跳过字符串里的逗号。

    知识库里「口服，一次 0.2-0.4g，每 4-6 小时一次」这种说明本身带中文逗号，
    英文逗号也可能出现在药品规格里 —— 不能简单 split(',')。
    同时处理 '' 形式的转义单引号。
    """
    parts: List[str] = []
    buf: List[str] = []
    in_quote = False
    i = 0
    while i < len(body):
        ch = body[i]
        if in_quote:
            if ch == "'":
                # 两个连着的单引号是转义，不是结束
                if i + 1 < len(body) and body[i + 1] == "'":
                    buf.append("''")
                    i += 2
                    continue
                in_quote = False
                buf.append(ch)
            else:
                buf.append(ch)
        else:
            if ch == "'":
                in_quote = True
                buf.append(ch)
            elif ch == ',':
                parts.append(''.join(buf))
                buf = []
            else:
                buf.append(ch)
        i += 1
    if buf:
        parts.append(''.join(buf))
    return [p.strip() for p in parts]


def unquote(value: str) -> str:
    v = value.strip()
    if len(v) >= 2 and v[0] == "'" and v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return v


def parse_alias_strings(sql: str) -> Set[str]:
    """symptom_alias 的 INSERT 是 (symptom_id, '别名', 权重)，
    别名在第二列、是字符串 —— 与上面 (id, name) 的布局不同，单独引。"""
    pattern = re.compile(
        r'INSERT\s+INTO\s+`?symptom_alias`?\s*\([^)]*\)\s*VALUES(.*?);',
        re.IGNORECASE | re.DOTALL,
    )
    found: Set[str] = set()
    for block in pattern.finditer(sql):
        for m in re.finditer(r"\(\s*\d+\s*,\s*'((?:[^']|'')*)'", block.group(1)):
            found.add(m.group(1).replace("''", "'"))
    return found


def load_existing() -> Dict[str, object]:
    """读已有的 seed（含上一次生成的增量文件），返回已占用的 id 与名字。"""
    seed = SEED.read_text(encoding='utf-8')
    knowledge = SEED_KNOWLEDGE.read_text(encoding='utf-8')
    extra = SEED_EXTRA.read_text(encoding='utf-8') if SEED_EXTRA.exists() else ''
    # 症状、别名、边都可能分布在「手工版」和「增量版」两个文件里，
    # 拼起来才算完整的历史。
    merged = knowledge + '\n' + extra

    departments = parse_insert_rows(seed, 'illness_category', name_col=1) \
        + parse_insert_rows(extra, 'illness_category', name_col=1)
    illnesses = parse_insert_rows(seed, 'illness', name_col=2) \
        + parse_insert_rows(extra, 'illness', name_col=2)
    medicines = parse_insert_rows(seed, 'medicine', name_col=1) \
        + parse_insert_rows(extra, 'medicine', name_col=1)
    symptoms = parse_insert_rows(merged, 'symptom', name_col=1)

    return {
        'departments': dict(departments),
        'illnesses': dict(illnesses),
        'medicines': dict(medicines),
        'symptoms': dict(symptoms),
        'aliases': parse_alias_strings(merged),
        # 边要连 seed.sql 一起看：illness_medicine_rel 的 12 条老边在 seed.sql 里，
        # seed-knowledge.sql 只是 UPDATE 它们、没有 INSERT。漏了 seed.sql 就
        # 会把 (1,2)、(1,7)、(4,7) 这些已有边再插一遍。
        'edges_sql': seed + '\n' + merged,
    }


def load_diseases() -> List[Disease]:
    """合并三组病种。顺序固定（呼吸 / 消化泌尿妇科 / 其余），
    这样生成的 SQL 每次都是同一个顺序，diff 才有意义。"""
    return list(diseases_resp.DISEASES) + list(diseases_digest.DISEASES) + list(diseases_misc.DISEASES)


def sql_str(value: str) -> str:
    """转义单引号与反斜杠。MySQL 默认会把 \ 当转义符，
    知识库里的用法说明带「0.2g」这类内容不会碰，但药名与说明里出现
    英文撇号或反斜杠的概率不为零，漏一次整条 INSERT 就炸。"""
    return "'" + str(value).replace("\\", "\\\\").replace("'", "''") + "'"


def emit_departments(existing: Dict[str, object]) -> List[str]:
    """只插原有 10 个之外的新科室。

    illness_category 的列是 (id, name, info, sort_order) —— 不是 status，
    这里第一次写错过，被 SQL 报错抓出来。
    """
    old = existing['departments']
    lines = [
        '-- 新增科室。原有 10 个在 seed.sql 里（id 1-10），这里接着排。',
        'INSERT INTO `illness_category` (`id`, `name`, `info`, `sort_order`) VALUES',
    ]
    rows = []
    next_id = max(old) + 1 if old else 1
    for name, info in DEPARTMENTS.items():
        if name in old.values():
            continue
        rows.append('(%d, %s, %s, %d)' % (next_id, sql_str(name), sql_str(info), next_id))
        next_id += 1
    if not rows:
        return ['-- 科室无新增']
    return lines + [',\n'.join(rows) + ';']


def emit_symptoms(existing: Dict[str, object], symptom_ids: Dict[str, int]) -> List[str]:
    old = existing['symptoms']
    old_names = set(old.values())
    lines = [
        '-- 新增症状。与 seed-knowledge.sql 重名的复用老 id，不重复插入。',
        'INSERT INTO `symptom` (`id`, `name`, `body_part`, `category`, `description`, `status`) VALUES',
    ]
    rows = []
    next_id = max(old) + 1 if old else 1
    for sym in SYMPTOMS.values():
        if sym.name in old_names:
            continue
        rows.append(
            '(%d, %s, %s, %s, %s, 1)' % (
                next_id, sql_str(sym.name), sql_str(sym.body_part),
                sql_str(sym.category), sql_str(sym.description),
            )
        )
        next_id += 1
    if not rows:
        return ['-- 症状无新增']
    return lines + [',\n'.join(rows) + ';']


def emit_aliases(
    aliases: List[Alias], symptom_ids: Dict[str, int], existing_aliases: Set[str],
) -> List[str]:
    """只插老文件里没有的别名。

    `uk_alias` 是全局唯一索引 —— 老的 144 条里已经有「拉不出来」「嗓子疼」
    这类说法，新表再写一遍就是主键冲突，整条 INSERT 失败。
    """
    lines = [
        '-- 新增口语别名。已存在于 seed-knowledge.sql 的说法不重复插入（uk_alias 全局唯一）。',
        'INSERT INTO `symptom_alias` (`symptom_id`, `alias`, `weight`) VALUES',
    ]
    rows = []
    seen = set(existing_aliases)
    for a in aliases:
        if a.alias in seen:
            continue
        seen.add(a.alias)
        rows.append(
            '(%d, %s, %.2f)' % (symptom_ids[a.symptom], sql_str(a.alias), a.weight)
        )
    if not rows:
        return ['-- 别名无新增']
    return lines + [',\n'.join(rows) + ';']


def emit_illnesses(existing: Dict[str, object], diseases: List[Disease],
                   illness_ids: Dict[str, int], dept_ids: Dict[str, int]) -> List[str]:
    old_names = set(existing['illnesses'].values())
    lines = [
        '-- 新增疾病。与 seed.sql 重名的（病毒性感冒/偏头痛/骨折/湿疹）复用老 id，',
        '-- 否则同一个病会出现两次：老 id 挂着老的文字、新 id 挂着新的边。',
        'INSERT INTO `illness` (`id`, `category_id`, `name`, `cause`, `symptom`, `special_symptom`, `status`) VALUES',
    ]
    rows = []
    for d in diseases:
        if d.name in old_names:
            continue
        rows.append(
            '(%d, %d, %s, %s, %s, %s, 1)' % (
                illness_ids[d.name], dept_ids[d.department], sql_str(d.name),
                sql_str(d.cause), sql_str(d.symptom_text), sql_str(d.special),
            )
        )
    if not rows:
        return ['-- 疾病无新增']
    return lines + [',\n'.join(rows) + ';']


def emit_disease_symptoms(diseases: List[Disease], illness_ids: Dict[str, int],
                          symptom_ids: Dict[str, int],
                          existing_flags: Dict[Tuple[int, int], Tuple[float, int, int]] = None
                          ) -> List[str]:
    """出疾病-症状边：新组合出 INSERT，标记不同的老组合出 UPDATE。

    `existing_flags` 来自 seed-knowledge.sql 与 seed-knowledge-extra.sql 里
    已有的边。4 个重名疾病（病毒性感冒/偏头痛/骨折/湿疹）会复用老 illness id，
    新边里必然有「鼻塞」「头痛」这种老边已经挂过的组合 —— 不跳过就整条 INSERT
    撞 uk_disease_symptom(illness_id, symptom_id)，一条都进不去。

    但只跳过是不够的：这次修红旗漏报，改的全是**已有边**的 is_red_flag
    （比如溃疡性结肠炎的「便血」本来 weight 0.85、cardinal 1、flag 0，
    要改成 flag 1）。这些组合在 `existing_flags` 里全都有，纯 INSERT 会把
    13 处修正全部丢掉，评测里的红旗召回一条都不会变好。
    """
    existing_flags = existing_flags or {}
    lines = [
        '-- 疾病-症状边。weight 是该症状对本病的判别力，不是发生率：',
        '-- 发热在感冒里很常见但很多病都发热，所以权重压低；',
        '-- 畏光只在偏头痛里出现，权重就该高。',
    ]
    rows = []
    updates = []
    for d in diseases:
        for sym_name, weight, cardinal, red_flag in d.symptoms:
            pair = (illness_ids[d.name], symptom_ids[sym_name])
            want = (float(weight), 1 if cardinal else 0, 1 if red_flag else 0)
            have = existing_flags.get(pair)
            if have is None:
                rows.append('(%d, %d, %.2f, %d, %d)' % (
                    pair[0], pair[1], want[0], want[1], want[2]))
                continue
            if have == want:
                continue
            updates.append(
                'UPDATE `disease_symptom` SET `weight` = %.2f, `is_cardinal` = %d, '
                '`is_red_flag` = %d WHERE `illness_id` = %d AND `symptom_id` = %d;'
                % (want[0], want[1], want[2], pair[0], pair[1])
            )

    parts = []
    if rows:
        parts.append('\n'.join(
            lines + [
                'INSERT INTO `disease_symptom` (`illness_id`, `symptom_id`, `weight`, `is_cardinal`, `is_red_flag`) VALUES',
                ',\n'.join(rows) + ';',
            ]))
    if updates:
        parts.append('\n'.join(
            ['-- 已有边的标记修正（红旗/权重/核心症状），只改不算新增。'] + updates))
    if not parts:
        parts.append('-- 疾病-症状边：本轮没有新增组合，也没有需要修正的标记')
    return parts


def emit_disease_departments(diseases: List[Disease], illness_ids: Dict[str, int],
                             taken: Set[Tuple[int, str]] = frozenset()) -> List[str]:
    """出疾病-科室边，跳过 `taken` 里已存在的 (illness_id, department)。

    老数据里 10 条疾病各有一条首选科室边，复用的 4 个重名疾病会与它撞
    uk_disease_department(illness_id, department)。
    """
    lines = [
        '-- 疾病-科室边。priority 越小越优先，reason 会被原样喂给模型，',
        '-- 所以写人话，不要写「1」「A」这种。',
        'INSERT INTO `disease_department` (`illness_id`, `department`, `priority`, `reason`) VALUES',
    ]
    rows = []
    for d in diseases:
        for dept, priority, reason in d.departments:
            pair = (illness_ids[d.name], dept)
            if pair in taken:
                continue
            rows.append(
                '(%d, %s, %d, %s)' % (pair[0], sql_str(dept), priority, sql_str(reason))
            )
    if not rows:
        return ['-- 疾病-科室边：本轮没有新增组合，整个 INSERT 省掉']
    return lines + [',\n'.join(rows) + ';']


def emit_medicines(existing: Dict[str, object], medicine_ids: Dict[str, int]) -> List[str]:
    old_names = set(existing['medicines'].values())
    lines = [
        '-- 新增药品。只收录真的被某条疾病-用药边引用过的药。',
        'INSERT INTO `medicine` (`id`, `name`, `keyword`, `effect`, `interaction`, `contraindication`, `usage_dosage`, `type`, `status`) VALUES',
    ]
    rows = []
    for name, spec in MEDICINES.items():
        if name in old_names:
            continue
        keyword, effect, interaction, contraindication, usage, mtype = spec
        rows.append(
            '(%d, %s, %s, %s, %s, %s, %s, %d, 1)' % (
                medicine_ids[name], sql_str(name), sql_str(keyword), sql_str(effect),
                sql_str(interaction), sql_str(contraindication), sql_str(usage), mtype,
            )
        )
    if not rows:
        return ['-- 药品无新增']
    return lines + [',\n'.join(rows) + ';']


def emit_rel(diseases: List[Disease], illness_ids: Dict[str, int],
             medicine_ids: Dict[str, int],
             taken: frozenset = frozenset()) -> List[str]:
    """疾病-用药边。

    taken 里是 seed-knowledge.sql 已经写过的 (illness_id, medicine_id)。
    illness_medicine_rel 没有 (illness_id, medicine_id) 唯一键，重复 INSERT
    不会报错，而是静默多出一行同一药边 —— 模型拿到的用药提示就会重复一遍。
    所以这里必须显式跳过。
    """
    lines = [
        '-- 疾病-用药边，带适应症与治疗线数。',
        '-- 没有适应症说明的药一条都不写 —— 模型照着念就是在给错误的用药暗示。',
        'INSERT INTO `illness_medicine_rel` (`illness_id`, `medicine_id`, `indication`, `line_of_treatment`, `evidence_level`) VALUES',
    ]
    rows = []
    for d in diseases:
        for name, indication, line, evidence in d.medicines:
            key = (illness_ids[d.name], medicine_ids[name])
            if key in taken:
                continue
            rows.append(
                '(%d, %d, %s, %d, %d)' % (
                    key[0], key[1], sql_str(indication), line, evidence,
                )
            )
    if not rows:
        return ['-- 用药边无新增']
    return lines + [',\n'.join(rows) + ';']



HEADER = """-- ============================================================
-- 知识库扩充数据（由 tools/kb/generate.py 生成，不要手改）
--
-- 生成命令：
--   cd tools/kb && py generate.py
--
-- 执行顺序：seed.sql -> seed-knowledge.sql -> 本文件
--
-- 本文件是**增量**的：与老数据重名的症状/疾病/科室/药品复用老 id，
-- 只插入老数据里没有的那些。直接重复插入会撞主键与 uk_alias。
-- ============================================================
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true', help='只校验，不写文件')
    args = parser.parse_args()

    diseases = load_diseases()
    problems = validate(SYMPTOMS, ALIASES, diseases, DEPARTMENTS, MEDICINES)
    if problems:
        sys.stdout.buffer.write(('校验失败 %d 条：\n' % len(problems)).encode('utf-8'))
        for p in problems:
            sys.stdout.buffer.write(('  - %s\n' % p).encode('utf-8'))
        return 1

    existing = load_existing()

    # ---- id 分配：老数据占用的复用，其余接着往后排 ----
    old_symptoms = existing['symptoms']
    old_symptom_names = set(old_symptoms.values())
    symptom_ids: Dict[str, int] = {}
    next_sym = max(old_symptoms) + 1 if old_symptoms else 1
    for name in SYMPTOMS:
        old_id = next((i for i, n in old_symptoms.items() if n == name), None)
        if old_id is not None:
            symptom_ids[name] = old_id
        else:
            symptom_ids[name] = next_sym
            next_sym += 1

    old_departments = existing['departments']
    old_dept_names = set(old_departments.values())
    dept_ids: Dict[str, int] = {}
    next_dept = max(old_departments) + 1 if old_departments else 1
    for name in DEPARTMENTS:
        old_id = next((i for i, n in old_departments.items() if n == name), None)
        if old_id is not None:
            dept_ids[name] = old_id
        else:
            dept_ids[name] = next_dept
            next_dept += 1

    old_illnesses = existing['illnesses']
    old_illness_names = set(old_illnesses.values())
    illness_ids: Dict[str, int] = {}
    next_ill = max(old_illnesses) + 1 if old_illnesses else 1
    for d in diseases:
        old_id = next((i for i, n in old_illnesses.items() if n == d.name), None)
        if old_id is not None:
            illness_ids[d.name] = old_id
        else:
            illness_ids[d.name] = next_ill
            next_ill += 1

    old_medicines = existing['medicines']
    old_medicine_names = set(old_medicines.values())
    medicine_ids: Dict[str, int] = {}
    next_med = max(old_medicines) + 1 if old_medicines else 1
    for name in MEDICINES:
        old_id = next((i for i, n in old_medicines.items() if n == name), None)
        if old_id is not None:
            medicine_ids[name] = old_id
        else:
            medicine_ids[name] = next_med
            next_med += 1

    new_ill = [d for d in diseases if d.name not in old_illness_names]
    new_sym = [s for s in SYMPTOMS if s not in old_symptom_names]
    new_dep = [d for d in DEPARTMENTS if d not in old_dept_names]
    new_med = [m for m in MEDICINES if m not in old_medicine_names]
    new_alias = [a for a in ALIASES if a.alias not in existing['aliases']]

    summary = (
        'total   diseases=%(dis)d symptoms=%(sym)d aliases=%(ali)d departments=%(dep)d medicines=%(med)d\n'
        '  edges disease_symptom=%(ds)d disease_department=%(dd)d rel=%(rel)d\n'
        'new     diseases=%(ndis)d symptoms=%(nsym)d aliases=%(nali)d departments=%(ndep)d medicines=%(nmed)d'
    ) % {
        'dis': len(diseases), 'sym': len(SYMPTOMS), 'ali': len(ALIASES),
        'dep': len(DEPARTMENTS), 'med': len(MEDICINES),
        'ds': sum(len(d.symptoms) for d in diseases),
        'dd': sum(len(d.departments) for d in diseases),
        'rel': sum(len(d.medicines) for d in diseases),
        'ndis': len(new_ill), 'nsym': len(new_sym), 'nali': len(new_alias),
        'ndep': len(new_dep), 'nmed': len(new_med),
    }
    sys.stdout.buffer.write((summary + '\n').encode('utf-8'))

    if args.check:
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    parts = [HEADER]
    parts.append('\n'.join(emit_departments(existing)))
    parts.append('\n'.join(emit_symptoms(existing, symptom_ids)))
    parts.append('\n'.join(emit_aliases(ALIASES, symptom_ids, existing['aliases'])))
    parts.append('\n'.join(emit_illnesses(existing, diseases, illness_ids, dept_ids)))
    knowledge_sql = existing['edges_sql']
    taken_depts = parse_department_edges(knowledge_sql)
    taken_rel = parse_edges(knowledge_sql, 'illness_medicine_rel')
    edge_flags = parse_edge_flags(knowledge_sql, 'disease_symptom')
    parts.append('\n'.join(emit_disease_symptoms(diseases, illness_ids, symptom_ids, edge_flags)))
    parts.append('\n'.join(emit_disease_departments(diseases, illness_ids, taken_depts)))
    parts.append('\n'.join(emit_medicines(existing, medicine_ids)))
    parts.append('\n'.join(emit_rel(diseases, illness_ids, medicine_ids, taken_rel)))

    target = OUT / 'seed-knowledge-extra.sql'
    # 只有 UPDATE 没有 INSERT 时也要写文件 —— 这次修红旗漏报改的全是
    # 已有边的标记，如果按「没有新增行就不写」早退，13 处修正会静默丢掉。
    pending_updates = sum(
        1 for d in diseases
        for sym_name, weight, cardinal, red_flag in d.symptoms
        if (illness_ids[d.name], symptom_ids[sym_name]) in edge_flags
        and edge_flags[(illness_ids[d.name], symptom_ids[sym_name])]
        != (float(weight), 1 if cardinal else 0, 1 if red_flag else 0)
    )
    nothing_new = not any((new_ill, new_sym, new_alias, new_dep, new_med)) and not pending_updates
    if pending_updates:
        sys.stdout.buffer.write(
            ('updates disease_symptom=%d（已有边的标记修正）\n' % pending_updates).encode('utf-8'))
    if nothing_new:
        # 一条新增都没有时不要产出文件。否则 out/ 里会出现一个只剩注释的
        # 28 行空壳，下一次很容易被 cp 覆盖掉真正有数据的那个。
        if target.exists():
            target.unlink()
        sys.stdout.buffer.write('no new rows, nothing written\n'.encode('utf-8'))
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    with io.open(target, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n\n'.join(parts) + '\n')
    sys.stdout.buffer.write(('written: %s\n' % target).encode('utf-8'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
