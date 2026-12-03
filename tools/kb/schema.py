# -*- coding: utf-8 -*-
"""知识库数据生成器：共享的类型定义与校验。

为什么不直接手写 SQL
--------------------
手写几千行 INSERT 有三个必翻的点：
  1. 症状名写错一个字，`disease_symptom` 就挂到不存在的 symptom 上；
  2. 同一个口语说法（"嗓子疼"）被两个症状抢走，`uk_alias` 直接主键冲突；
  3. 科室名随手写（"消化科" vs "消化内科"），前端渲染出来的科室挂不上号。

这三件事 SQL 自己都发现不了 —— 它只会安静地插进去，或者安静地报个主键冲突。
所以数据用 Python 定义，生成前先做一遍引用校验，校验不过就不出 SQL。

这份文件只放「数据结构 + 校验」，具体病种在 diseases_*.py 里。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass(frozen=True)
class Symptom:
    """一条标准症状。

    name 是模型最终看到的名字，所以必须是一个**能独立成立**的医学表述：
    「上腹部疼痛」而不是「肚子上面那个地方疼」。
    """

    name: str
    body_part: str
    category: str
    description: str


@dataclass(frozen=True)
class Alias:
    """口语说法 → 标准症状。

    weight 的取法见 generate.py 顶部的说明，一句话：越接近标准名越高。
    """

    alias: str
    symptom: str
    weight: float


@dataclass
class Disease:
    """一个病种及其全部边。

    cause / symptom_text / special 三个自由文本字段仍然写给人看，
    同时被全文索引兜底（图谱召回为空时退回关键词检索）。

    注意 symptom_text 不是装饰：`RetrievalEvalTest.datasetReferencesRealEntities`
    会核对疾病名，而 `IllnessServiceTest` 会验全文索引能命中这三列。
    所以哪怕图谱边写全了，这三段文本也不能空着。
    """

    name: str
    department: str
    cause: str
    symptom_text: str
    special: str
    # (症状名, 权重, 是否核心, 是否红旗)
    symptoms: List[tuple] = field(default_factory=list)
    # [(科室名, 优先级, 理由)]
    departments: List[tuple] = field(default_factory=list)
    # (药品名, 适应症, 一线/二线/需评估, 证据等级)
    medicines: List[tuple] = field(default_factory=list)


def validate(symptoms: Dict[str, Symptom],
             aliases: List[Alias],
             diseases: List[Disease],
             departments: Dict[str, str],
             medicines: Dict[str, str]) -> List[str]:
    """生成前把能想到的引用错误全查一遍，返回错误信息列表。

    宁可在这里失败 20 次，也不要让一条挂错 symptom_id 的边进数据库 ——
    后者排查起来要连开三张表对着 id 看。
    """
    problems: List[str] = []

    # 1. 症状名唯一且被别名引用的症状真实存在
    for alias in aliases:
        if alias.symptom not in symptoms:
            problems.append('别名「%s」指向不存在的症状「%s」' % (alias.alias, alias.symptom))
        if not (0.0 < alias.weight <= 1.0):
            problems.append('别名「%s」权重 %s 越界' % (alias.alias, alias.weight))

    # 2. 同一个口语说法只能对应一个症状（uk_alias 是全局唯一）
    seen_alias: Dict[str, str] = {}
    for alias in aliases:
        previous = seen_alias.get(alias.alias)
        if previous is not None:
            problems.append('别名「%s」重复：%s 与 %s' % (alias.alias, previous, alias.symptom))
        seen_alias[alias.alias] = alias.symptom

    # 3. 症状自己的标准名也不能和别名撞车
    for name in symptoms:
        if name in seen_alias:
            problems.append('症状标准名「%s」与别名冲突' % name)

    # 4. 疾病名唯一
    seen_disease: Dict[str, int] = {}
    for disease in diseases:
        seen_disease[disease.name] = seen_disease.get(disease.name, 0) + 1
    for name, count in seen_disease.items():
        if count > 1:
            problems.append('疾病「%s」重复定义 %d 次' % (name, count))

    for disease in diseases:
        # 5. 主科室必须在科室表里
        if disease.department not in departments:
            problems.append('疾病「%s」的主科室「%s」不在科室表里' % (disease.name, disease.department))

        # 6. 疾病-症状边：症状必须存在，权重合法，且不能重复挂同一条边
        seen_pair = set()
        for symptom_name, weight, _cardinal, _red_flag in disease.symptoms:
            if symptom_name not in symptoms:
                problems.append('疾病「%s」挂了不存在的症状「%s」' % (disease.name, symptom_name))
            if (disease.name, symptom_name) in seen_pair:
                problems.append('疾病「%s」重复挂症状「%s」' % (disease.name, symptom_name))
            seen_pair.add((disease.name, symptom_name))
            if not (0.0 < weight <= 1.0):
                problems.append('疾病「%s」症状「%s」权重 %s 越界'
                                % (disease.name, symptom_name, weight))
        if not disease.symptoms:
            problems.append('疾病「%s」没有任何症状边' % disease.name)

        # 7. 科室边：科室必须存在、优先级合法、且不能重复
        seen_dept = set()
        for dept_name, priority, _reason in disease.departments:
            if dept_name not in departments:
                problems.append('疾病「%s」挂了不存在的科室「%s」' % (disease.name, dept_name))
            if dept_name in seen_dept:
                problems.append('疾病「%s」重复挂科室「%s」' % (disease.name, dept_name))
            seen_dept.add(dept_name)
            if priority < 1:
                problems.append('疾病「%s」科室「%s」优先级必须 >= 1'
                                % (disease.name, dept_name))

        # 8. 用药边：药品必须存在，且必须写得出适应症
        for medicine_name, indication, _line, _evidence in disease.medicines:
            if medicine_name not in medicines:
                problems.append('疾病「%s」挂了不存在的药品「%s」' % (disease.name, medicine_name))
            if not indication or not indication.strip():
                problems.append('疾病「%s」药品「%s」没写适应症'
                                % (disease.name, medicine_name))

    return problems
