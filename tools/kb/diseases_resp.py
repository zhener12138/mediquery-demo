# -*- coding: utf-8 -*-
"""病种定义 · 第一组：呼吸系统 / 感染 / 耳鼻喉。

写作口径（三个文件共用）
------------------------
1. **症状边要有判别力**。给「病毒性感冒」挂一条 `发热 0.40` 没问题，因为发热很泛；
   给「偏头痛」挂 `头痛 0.45` 则是灾难 —— 头痛是所有头痛类疾病的共同点，挂上去等于没区分。
   判别力强的边给 0.85 以上，共同症状压到 0.50 以下甚至不挂。

2. **红旗边要克制**。`is_red_flag` 会让疾病进入「需要立即就医」列表。
   只有真的意味着「可能马上要出事」的症状才标红旗，不是「比较严重」就标。
   误标的代价比漏标大 —— 每次都在喊狼来了，用户就不看了。

3. **不用抗生素解决病毒感染**。这是知识库最容易写歪的地方：
   感冒挂阿莫西林、腹泻挂诺氟沙星，写起来自然，但会把错误暗示送进模型嘴里。
   所以每条用药边都必须写得出 indication，写不出来的宁可不挂。

4. **cause / symptom_text / special 三段文本不能空**。图谱召回为空时，
   全文索引要能靠这三列把人捞回来（`ft_illness` 索引建在 name/cause/symptom 上，
   special_symptom 不在索引里，所以关键信息不要只写在 special 里）。
"""
from __future__ import annotations

from typing import List

from schema import Disease

DISEASES: List[Disease] = [
    # ==================== 呼吸系统 ====================
    Disease(
        name='病毒性感冒',
        department='呼吸内科',
        cause='鼻病毒、冠状病毒、腺病毒等呼吸道病毒感染引起，飞沫和接触传播',
        symptom_text='鼻塞、流涕、打喷嚏、咽喉疼痛、咳嗽、发热、头痛、全身酸痛乏力',
        special='多数 5-7 天自愈；抗生素对病毒无效',
        symptoms=[
            ('鼻塞', 0.85, True, False),
            ('流涕', 0.85, True, False),
            ('打喷嚏', 0.75, False, False),
            ('咽痛', 0.70, False, False),
            ('咳嗽', 0.60, False, False),
            ('发热', 0.60, False, False),
            ('头痛', 0.45, False, False),
            ('肌肉酸痛', 0.50, False, False),
            ('乏力', 0.40, False, False),
            ('呼吸困难', 0.10, False, True),
        ],
        departments=[
            ('呼吸内科', 1, '呼吸道病毒感染由呼吸内科评估'),
            ('内科', 2, '基层内科也可处理普通感冒'),
            ('急诊科', 3, '出现呼吸困难等危险信号时去急诊'),
        ],
        medicines=[
            ('999感冒灵颗粒', '普通感冒引起的头痛、发热、鼻塞、流涕、咽痛的对症缓解', 2, 1),
            ('布洛芬', '体温超过 38.5℃ 或明显头痛、肌肉酸痛时短期退热镇痛', 2, 1),
        ],
    ),
    Disease(
        name='流行性感冒',
        department='呼吸内科',
        cause='甲型或乙型流感病毒感染，传染性强，冬春季高发',
        symptom_text='突发高热、畏寒、头痛、全身肌肉酸痛、乏力、咳嗽、咽痛',
        special='起病急、全身症状重而呼吸道症状相对轻；高危人群可致重症肺炎',
        symptoms=[
            ('发热', 0.90, True, False),
            ('畏寒', 0.80, False, False),
            ('肌肉酸痛', 0.85, True, False),
            ('乏力', 0.75, False, False),
            ('头痛', 0.65, False, False),
            ('咳嗽', 0.55, False, False),
            ('咽痛', 0.50, False, False),
            ('呼吸困难', 0.30, False, True),
        ],
        departments=[
            ('呼吸内科', 1, '流感诊断与抗病毒治疗由呼吸内科负责'),
            ('急诊科', 2, '高热不退或出现呼吸困难时去急诊'),
        ],
        medicines=[
            ('布洛芬', '流感引起的高热与全身肌肉酸痛短期对症处理', 2, 1),
        ],
    ),
    Disease(
        name='急性支气管炎',
        department='呼吸内科',
        cause='病毒或细菌感染、冷空气与烟雾刺激导致支气管黏膜炎症',
        symptom_text='咳嗽、咳痰、黄痰、胸骨后不适、低热、夜间咳嗽加重',
        special='咳嗽多持续 2-3 周；黄痰不必然等于细菌感染，需医生判断',
        symptoms=[
            ('咳嗽', 0.90, True, False),
            ('咳痰', 0.85, True, False),
            ('胸痛', 0.35, False, False),
            ('发热', 0.40, False, False),
            ('喘息', 0.30, False, False),
            ('呼吸困难', 0.25, False, True),
        ],
        departments=[
            ('呼吸内科', 1, '支气管炎需听诊与必要时的胸片评估'),
            ('内科', 2, '基层内科可处理轻症'),
        ],
        medicines=[
            ('布洛芬', '伴发热或胸骨后疼痛时短期对症', 2, 1),
        ],
    ),
    Disease(
        name='社区获得性肺炎',
        department='呼吸内科',
        cause='肺炎链球菌、支原体、病毒等病原体感染肺实质',
        symptom_text='发热、咳嗽、咳脓性痰、胸痛、呼吸困难、乏力',
        special='需要胸片或 CT 确认；老年人可能不发热而仅表现为意识改变',
        symptoms=[
            ('发热', 0.85, True, False),
            ('咳嗽', 0.85, True, False),
            ('咳痰', 0.75, False, False),
            ('胸痛', 0.60, False, False),
            ('呼吸困难', 0.70, False, True),
            ('乏力', 0.45, False, False),
            ('意识模糊', 0.40, False, True),
        ],
        departments=[
            ('呼吸内科', 1, '肺炎需要影像学确认与抗感染治疗'),
            ('急诊科', 2, '高热伴呼吸困难或意识改变时立即急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='支气管哮喘',
        department='呼吸内科',
        cause='气道慢性炎症伴高反应性，过敏原、冷空气、运动可诱发',
        symptom_text='反复发作的喘息、憋气、胸闷、咳嗽，夜间及清晨加重',
        special='发作时双肺可闻哮鸣音；严重发作可致呼吸衰竭',
        symptoms=[
            ('喘息', 0.90, True, False),
            ('憋气', 0.80, True, False),
            ('呼吸困难', 0.75, False, True),
            ('胸闷', 0.55, False, False),
            ('咳嗽', 0.55, False, False),
            ('干咳', 0.50, False, False),
        ],
        departments=[
            ('呼吸内科', 1, '哮喘需要肺功能检查与吸入药物规范管理'),
            ('急诊科', 2, '严重发作、说话断续时立即急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='慢性阻塞性肺疾病急性加重',
        department='呼吸内科',
        cause='长期吸烟或有害颗粒暴露导致气流受限，感染诱发急性加重',
        symptom_text='慢性咳嗽、咳痰、活动后气短、喘息，加重时痰量增多变脓',
        special='吸烟史是关键线索；确诊需肺功能检查',
        symptoms=[
            ('呼吸困难', 0.85, True, False),
            ('咳嗽', 0.80, True, False),
            ('咳痰', 0.75, False, False),
            ('喘息', 0.60, False, False),
            ('憋气', 0.70, False, False),
            ('乏力', 0.40, False, False),
        ],
        departments=[
            ('呼吸内科', 1, '慢阻肺需肺功能评估与长期吸入治疗'),
            ('急诊科', 2, '气促明显加重、口唇发紫时急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='肺结核',
        department='传染科',
        cause='结核分枝杆菌感染，经呼吸道飞沫传播',
        symptom_text='咳嗽咳痰超过两周、低热、盗汗、乏力、体重下降、痰中带血',
        special='有传染性，需呼吸道隔离与规范抗结核治疗；咳嗽两周以上应排查',
        symptoms=[
            ('咳嗽', 0.80, True, False),
            ('咳痰', 0.60, False, False),
            ('盗汗', 0.85, True, False),
            ('体重下降', 0.80, True, False),
            ('乏力', 0.60, False, False),
            ('发热', 0.55, False, False),
            ('咳血', 0.60, False, True),
        ],
        departments=[
            ('传染科', 1, '肺结核需传染病专科规范治疗与隔离管理'),
            ('呼吸内科', 2, '呼吸科可完成初筛与影像评估'),
        ],
        medicines=[],
    ),
    Disease(
        name='支气管扩张',
        department='呼吸内科',
        cause='气道反复感染与炎症导致支气管壁破坏、永久性扩张',
        symptom_text='长期反复咳嗽、大量脓痰、反复咯血、反复肺部感染',
        special='痰量多且晨起明显；高分辨率 CT 可确诊',
        symptoms=[
            ('咳嗽', 0.85, True, False),
            ('咳痰', 0.85, True, False),
            ('咳血', 0.70, False, True),
            ('发热', 0.40, False, False),
            ('呼吸困难', 0.45, False, False),
        ],
        departments=[
            ('呼吸内科', 1, '支扩需要 CT 评估范围并管理痰液引流'),
        ],
        medicines=[],
    ),
    Disease(
        name='肺栓塞',
        department='急诊科',
        cause='血栓阻塞肺动脉，多源于下肢深静脉血栓脱落',
        symptom_text='突发呼吸困难、胸痛、咳血、心悸、晕厥、下肢单侧肿胀',
        special='高危致命，需立即就医；长期卧床、手术后、长途旅行是高危因素',
        symptoms=[
            ('呼吸困难', 0.90, True, True),
            ('胸痛', 0.80, True, True),
            ('心悸', 0.65, False, False),
            ('咳血', 0.50, False, False),
            ('大汗', 0.55, False, False),
            ('水肿', 0.40, False, False),
            ('意识模糊', 0.40, False, True),
        ],
        departments=[
            ('急诊科', 1, '肺栓塞是致命急症，必须急诊处理'),
            ('呼吸内科', 2, '确诊后由呼吸科或血管外科继续管理'),
        ],
        medicines=[],
    ),

    # ==================== 耳鼻喉 ====================
    Disease(
        name='扁桃体炎',
        department='耳鼻喉科',
        cause='A 组链球菌或病毒感染引起扁桃体急性炎症',
        symptom_text='咽痛明显、吞咽困难、发热、扁桃体充血肿大、可有脓点、头痛',
        special='链球菌感染需足疗程抗生素；反复发作可考虑手术评估',
        symptoms=[
            ('咽痛', 0.90, True, False),
            ('吞咽困难', 0.80, True, False),
            ('发热', 0.70, False, False),
            ('扁桃体肿大', 0.85, True, False),
            ('扁桃体脓点', 0.80, False, False),
            ('头痛', 0.35, False, False),
            ('乏力', 0.40, False, False),
            ('呼吸困难', 0.20, False, True),
        ],
        departments=[
            ('耳鼻喉科', 1, '扁桃体炎需咽部检查与病原判断'),
            ('内科', 2, '轻症可在内科就诊'),
            ('急诊科', 3, '出现呼吸困难或张口困难时急诊'),
        ],
        medicines=[
            ('阿莫西林', '确诊为链球菌性扁桃体炎时，需足疗程抗感染治疗；病毒性咽痛不需要抗生素',
             1, 2),
            ('布洛芬', '咽痛明显或发热时短期止痛退热', 2, 1),
        ],
    ),
    Disease(
        name='急性咽炎',
        department='耳鼻喉科',
        cause='病毒或细菌感染、粉尘与烟酒刺激导致咽黏膜炎症',
        symptom_text='咽干、咽痛、灼热感、声音嘶哑、低热',
        special='多为病毒感染，自限性；持续超过两周需排查其他病变',
        symptoms=[
            ('咽痛', 0.85, True, False),
            ('咽干', 0.80, True, False),
            ('声音嘶哑', 0.60, False, False),
            ('发热', 0.40, False, False),
        ],
        departments=[
            ('耳鼻喉科', 1, '咽炎需咽部检查排除其他病变'),
            ('内科', 2, '轻症可内科就诊'),
        ],
        medicines=[
            ('999感冒灵颗粒', '咽痛伴低热、鼻塞等感冒样症状时的对症缓解', 2, 1),
        ],
    ),
    Disease(
        name='急性喉炎',
        department='耳鼻喉科',
        cause='病毒或细菌感染、用声过度导致喉黏膜急性炎症',
        symptom_text='声音嘶哑、犬吠样咳嗽、喉痛、发热，儿童可致吸气性喉鸣',
        special='儿童出现吸气性喉鸣与呼吸困难属急症',
        symptoms=[
            ('声音嘶哑', 0.90, True, False),
            ('犬吠样咳嗽', 0.95, True, True),
            ('咳嗽', 0.65, False, False),
            ('咽痛', 0.55, False, False),
            ('发热', 0.45, False, False),
            ('喉头水肿', 0.50, False, True),
            ('呼吸困难', 0.45, False, True),
        ],
        departments=[
            ('耳鼻喉科', 1, '喉炎需喉镜检查声带'),
            ('急诊科', 2, '出现吸气性喉鸣或呼吸困难时立即急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='过敏性鼻炎',
        department='耳鼻喉科',
        cause='接触花粉、尘螨、动物皮屑等过敏原后 IgE 介导的鼻黏膜炎症',
        symptom_text='阵发性打喷嚏、清水样流涕、鼻塞、鼻痒、眼痒，季节性发作',
        special='无发热、无脓涕；与感冒区别在于病程长、与接触过敏原相关',
        symptoms=[
            ('打喷嚏', 0.90, True, False),
            ('流涕', 0.85, True, False),
            ('鼻塞', 0.80, False, False),
            ('鼻痒', 0.85, False, False),
            ('眼痒', 0.65, False, False),
            ('流泪', 0.45, False, False),
        ],
        departments=[
            ('耳鼻喉科', 1, '过敏性鼻炎需过敏原检测与规范用药'),
        ],
        medicines=[],
    ),
    Disease(
        name='急性鼻窦炎',
        department='耳鼻喉科',
        cause='病毒或细菌感染导致鼻窦黏膜炎症、窦口阻塞',
        symptom_text='鼻塞、脓性流涕、面部胀痛、头痛、嗅觉减退、发热',
        special='脓涕加面部压痛超过 10 天提示细菌感染',
        symptoms=[
            ('鼻塞', 0.85, True, False),
            ('流涕', 0.80, True, False),
            ('头痛', 0.65, False, False),
            ('嗅觉减退', 0.60, False, False),
            ('发热', 0.45, False, False),
            ('牙痛', 0.30, False, False),
        ],
        departments=[
            ('耳鼻喉科', 1, '鼻窦炎需鼻内镜与必要时的影像评估'),
        ],
        medicines=[],
    ),
    Disease(
        name='急性中耳炎',
        department='耳鼻喉科',
        cause='经咽鼓管蔓延的细菌或病毒感染，儿童多见',
        symptom_text='耳痛、听力下降、耳闷、发热，婴幼儿表现为哭闹抓耳',
        special='鼓膜穿孔后可有耳道流脓，疼痛反而缓解',
        symptoms=[
            ('耳痛', 0.90, True, False),
            ('听力下降', 0.75, True, False),
            ('耳闷', 0.70, False, False),
            ('发热', 0.55, False, False),
        ],
        departments=[
            ('耳鼻喉科', 1, '中耳炎需耳镜检查鼓膜'),
        ],
        medicines=[
            ('阿莫西林', '急性中耳炎确诊细菌感染时的一线抗感染用药，需医生处方', 1, 2),
        ],
    ),
    Disease(
        name='良性阵发性位置性眩晕',
        department='神经内科',
        cause='耳石脱落进入半规管，头位变化时诱发眩晕',
        symptom_text='体位改变时突发眩晕、视物旋转、恶心、眼球震颤，持续数十秒',
        special='眩晕与头部转动明确相关、持续时间短是重要线索',
        symptoms=[
            ('眩晕', 0.95, True, False),
            ('视物旋转', 0.85, True, False),
            ('恶心', 0.60, False, False),
            ('呕吐', 0.45, False, False),
            ('头晕', 0.50, False, False),
        ],
        departments=[
            ('神经内科', 1, '眩晕需鉴别中枢与周围性，神经内科评估'),
            ('耳鼻喉科', 2, '耳石复位由耳鼻喉科或神经内科完成'),
        ],
        medicines=[],
    ),

    # ==================== 感染科 ====================
    Disease(
        name='水痘',
        department='传染科',
        cause='水痘-带状疱疹病毒初次感染，传染性极强',
        symptom_text='发热、皮肤分批出现丘疹、水疱、结痂，伴瘙痒',
        special='同一部位同时可见丘疹、水疱、结痂是特征；需隔离至全部结痂',
        symptoms=[
            ('发热', 0.70, False, False),
            ('水疱', 0.90, True, False),
            ('丘疹', 0.75, False, False),
            ('结痂', 0.70, False, False),
            ('皮肤瘙痒', 0.70, False, False),
        ],
        departments=[
            ('传染科', 1, '水痘需隔离管理'),
            ('皮肤科', 2, '皮损明显时皮肤科协助'),
            ('儿科', 3, '儿童患者可就诊儿科'),
        ],
        medicines=[],
    ),
    Disease(
        name='带状疱疹',
        department='皮肤科',
        cause='潜伏的水痘-带状疱疹病毒再激活，沿神经节分布',
        symptom_text='单侧沿神经节段分布的成簇水疱、剧烈神经痛、灼热感',
        special='皮疹出现前可先有疼痛，易误诊为心绞痛或胆囊炎；72 小时内抗病毒效果最好',
        symptoms=[
            ('水疱', 0.85, True, False),
            ('局部疼痛', 0.85, True, False),
            ('皮肤红斑', 0.70, False, False),
            ('发热', 0.30, False, False),
            ('乏力', 0.35, False, False),
        ],
        departments=[
            ('皮肤科', 1, '带状疱疹需尽早抗病毒治疗'),
            ('神经内科', 2, '遗留神经痛时神经内科协助'),
        ],
        medicines=[],
    ),
    Disease(
        name='手足口病',
        department='儿科',
        cause='肠道病毒感染，5 岁以下儿童多见，接触传播',
        symptom_text='发热、口腔疱疹溃疡、手、足、臀部斑丘疹或疱疹',
        special='多数一周自愈；持续高热、肢体抖动、精神差提示重症',
        symptoms=[
            ('发热', 0.75, False, False),
            # 口腔溃疡是手足口病的「也会有」，不是判别点 ——
            # 判别点是手、足、臀部的皮疹。给到 0.55 是为了让它
            # 压不过真正的口腔溃疡，又不至于完全不参与。
            ('口腔溃疡', 0.55, False, False),
            ('丘疹', 0.70, False, False),
            ('水疱', 0.70, False, False),
            ('咽痛', 0.40, False, False),
            ('食欲减退', 0.45, False, False),
        ],
        departments=[
            ('儿科', 1, '手足口病以儿童为主，儿科评估'),
            ('传染科', 2, '需报传染病管理'),
            ('皮肤科', 3, '皮损明显时协助'),
        ],
        medicines=[],
    ),
    Disease(
        name='急性胃肠炎',
        department='消化内科',
        cause='进食不洁食物后病毒或细菌感染，也可是毒素介导',
        symptom_text='恶心、呕吐、腹泻、腹痛、发热、食欲减退',
        special='关键是防脱水；血便、高热、剧烈腹痛提示侵袭性感染',
        symptoms=[
            ('腹泻', 0.90, True, False),
            ('恶心', 0.75, False, False),
            ('呕吐', 0.70, False, False),
            ('腹痛', 0.70, False, False),
            ('发热', 0.50, False, False),
            ('食欲减退', 0.50, False, False),
            ('口干', 0.45, False, False),
        ],
        departments=[
            ('消化内科', 1, '胃肠炎需评估脱水与病原'),
            ('内科', 2, '轻症可内科处理'),
            ('急诊科', 3, '频繁呕吐无法进水、尿量明显减少时急诊'),
        ],
        medicines=[],
    ),
]

# 快速自检：本文件里每个症状名都必须在 symptoms.py 里出现过
if __name__ == '__main__':
    import sys

    from symptoms import SYMPTOMS

    missing = []
    for d in DISEASES:
        for symptom_name, _w, _c, _r in d.symptoms:
            if symptom_name not in SYMPTOMS:
                missing.append((d.name, symptom_name))
    sys.stdout.buffer.write(('diseases=%d missing=%s' % (len(DISEASES), missing)).encode('utf-8'))
