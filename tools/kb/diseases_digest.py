# -*- coding: utf-8 -*-
"""病种定义 · 第二组：消化系统 / 泌尿 / 妇科。

口径与本包内其他 diseases_*.py 一致，说明见 diseases_resp.py 头部。
本组特别注意两点：
  - 消化系统疾病互相之间的症状重叠极大（腹痛、恶心、反酸几乎人人都有），
    所以判别性强的边（如「黑便」「呕血」对胃溃疡出血）必须给足权重，
    而「腹痛」这类共同症状要压到 0.50 附近。
  - 妇科疾病不该只挂「下腹痛」，必须挂到月经相关的具体表现上，
    否则「来例假肚子疼」会被消化系统的病抢走。
"""
from __future__ import annotations

from typing import List

from schema import Disease

DISEASES: List[Disease] = [
    # ==================== 食管与胃 ====================
    Disease(
        name='胃食管反流病',
        department='消化内科',
        cause='食管下括约肌功能异常，胃内容物反流至食管',
        symptom_text='反酸、烧心、胸骨后灼痛、嗳气，餐后及平卧时加重',
        special='烧心与反酸是核心；长期反流可致食管炎与 Barrett 食管',
        symptoms=[
            ('反酸', 0.90, True, False),
            ('胸痛', 0.55, False, False),
            ('嗳气', 0.60, False, False),
            ('咽干', 0.35, False, False),
            ('咳嗽', 0.30, False, False),
        ],
        departments=[
            ('消化内科', 1, '反流病需胃镜与抑酸治疗评估'),
        ],
        medicines=[
            ('三九胃泰颗粒', '胃食管反流引起的反酸、烧心、上腹不适的辅助缓解', 3, 1),
        ],
    ),
    Disease(
        name='急性胃炎',
        department='消化内科',
        cause='应激、酒精、药物（如非甾体抗炎药）或不洁饮食损伤胃黏膜',
        symptom_text='上腹部疼痛、恶心、呕吐、食欲减退、嗳气',
        special='起病急、多有明确诱因；去除诱因后多可自行缓解',
        symptoms=[
            ('上腹部疼痛', 0.85, True, False),
            ('恶心', 0.75, True, False),
            ('呕吐', 0.65, False, False),
            ('食欲减退', 0.55, False, False),
            ('嗳气', 0.45, False, False),
            ('呕血', 0.25, False, True),
        ],
        departments=[
            ('消化内科', 1, '急性胃炎需评估出血风险与诱因'),
            ('内科', 2, '轻症可内科处理'),
        ],
        medicines=[],
    ),
    Disease(
        name='慢性胃炎',
        department='消化内科',
        cause='幽门螺杆菌感染、长期刺激导致胃黏膜慢性炎症',
        symptom_text='上腹部隐痛、餐后饱胀、嗳气、反酸、食欲减退',
        special='症状常与内镜所见不平行；幽门螺杆菌检测是关键',
        symptoms=[
            ('上腹部疼痛', 0.75, True, False),
            ('腹胀', 0.60, False, False),
            ('嗳气', 0.60, False, False),
            ('反酸', 0.50, False, False),
            ('食欲减退', 0.50, False, False),
            ('恶心', 0.40, False, False),
        ],
        departments=[
            ('消化内科', 1, '慢性胃炎需胃镜与幽门螺杆菌检测'),
        ],
        medicines=[
            ('三九胃泰颗粒', '慢性胃炎所致上腹隐痛、饱胀、嗳气的辅助缓解', 3, 1),
        ],
    ),
    Disease(
        name='消化性溃疡',
        department='消化内科',
        cause='幽门螺杆菌感染或非甾体抗炎药导致胃或十二指肠黏膜缺损',
        symptom_text='周期性上腹部疼痛，胃溃疡多在餐后痛、十二指肠溃疡多在空腹痛或夜间痛，伴反酸嗳气',
        special='疼痛与进食的时序关系是重要线索；可并发穿孔与出血',
        symptoms=[
            ('上腹部疼痛', 0.90, True, False),
            ('反酸', 0.70, False, False),
            ('嗳气', 0.55, False, False),
            ('恶心', 0.45, False, False),
            ('黑便', 0.55, False, True),
            ('呕血', 0.50, False, True),
            ('食欲减退', 0.50, False, False),
        ],
        departments=[
            ('消化内科', 1, '溃疡需胃镜确认并根除幽门螺杆菌'),
            ('急诊科', 2, '出现呕血或黑便时急诊'),
        ],
        medicines=[
            ('三九胃泰颗粒', '溃疡相关上腹疼痛与反酸的辅助缓解，不能替代抑酸与根除治疗', 3, 1),
        ],
    ),
    Disease(
        name='上消化道出血',
        department='急诊科',
        cause='消化性溃疡、食管胃底静脉破裂、急性胃黏膜病变等引起出血',
        symptom_text='呕血、黑便、头晕、乏力、心悸、皮肤苍白、血压下降',
        special='属急症；出血量大时可致休克，需立即就医',
        symptoms=[
            ('呕血', 0.90, True, True),
            ('黑便', 0.90, True, True),
            ('头晕', 0.60, False, False),
            ('乏力', 0.55, False, False),
            ('心悸', 0.55, False, False),
            ('皮肤苍白', 0.60, False, False),
            ('血压下降', 0.50, False, True),
            ('大汗', 0.45, False, False),
        ],
        departments=[
            ('急诊科', 1, '上消化道出血必须急诊处理'),
            ('消化内科', 2, '稳定后由消化内科行内镜止血'),
        ],
        medicines=[],
    ),
    Disease(
        name='胃癌',
        department='消化内科',
        cause='胃黏膜长期慢性炎症与基因突变累积，幽门螺杆菌是明确危险因素',
        symptom_text='上腹部隐痛、食欲减退、体重下降、乏力、黑便、餐后饱胀',
        special='早期常无症状；40 岁以上新发上腹症状伴体重下降应尽早胃镜',
        symptoms=[
            ('上腹部疼痛', 0.70, False, False),
            # 食欲减退、乏力在消化系统疾病里到处都是，当判别点会把
            # 一堆轻症都排到胃癌前面来。胃癌真正该露头的信号是
            # 体重下降与黑便。
            ('食欲减退', 0.45, False, False),
            ('体重下降', 0.85, True, False),
            ('乏力', 0.40, False, False),
            ('黑便', 0.50, False, True),
            ('呕吐', 0.40, False, False),
            ('腹胀', 0.45, False, False),
        ],
        departments=[
            ('消化内科', 1, '胃癌需胃镜活检确诊'),
            ('外科', 2, '可切除病例转外科手术'),
        ],
        medicines=[],
    ),

    # ==================== 肠道 ====================
    Disease(
        name='急性阑尾炎',
        department='外科',
        cause='阑尾腔阻塞继发细菌感染',
        symptom_text='转移性右下腹痛、麦氏点压痛、反跳痛、发热、恶心呕吐',
        special='典型表现为疼痛先在中上腹或脐周，数小时后固定于右下腹；属外科急症',
        symptoms=[
            ('右下腹疼痛', 0.95, True, True),
            ('腹痛', 0.60, False, False),
            ('麦氏点压痛', 0.90, True, True),
            ('反跳痛', 0.80, False, True),
            ('恶心', 0.60, False, False),
            ('呕吐', 0.50, False, False),
            ('发热', 0.55, False, False),
            ('食欲减退', 0.55, False, False),
        ],
        departments=[
            ('外科', 1, '阑尾炎需外科评估手术'),
            ('急诊科', 2, '急性腹痛首先到急诊除外急腹症'),
        ],
        medicines=[],
    ),
    Disease(
        name='肠易激综合征',
        department='消化内科',
        cause='脑肠轴调节异常、肠道菌群改变与心理应激共同作用，无器质性病变',
        symptom_text='反复腹痛伴排便习惯改变、腹泻或便秘交替、腹胀、排便后腹痛缓解',
        special='诊断前提是排除器质性疾病；无报警症状（消瘦、便血、贫血）',
        symptoms=[
            ('腹痛', 0.70, True, False),
            ('排便习惯改变', 0.85, True, False),
            ('腹泻', 0.60, False, False),
            ('便秘', 0.55, False, False),
            ('腹胀', 0.65, False, False),
            ('排便不尽感', 0.50, False, False),
        ],
        departments=[
            ('消化内科', 1, '肠易激需先排除器质性疾病'),
        ],
        medicines=[],
    ),
    Disease(
        name='溃疡性结肠炎',
        department='消化内科',
        cause='免疫介导的结直肠黏膜慢性炎症，病因未完全明确',
        symptom_text='反复粘液脓血便、腹痛、里急后重、腹泻、体重下降',
        special='血便是核心表现；病程超过 8 年需定期肠镜监测',
        symptoms=[
            ('腹泻', 0.80, True, False),
            ('便血', 0.85, True, True),
            ('粘液便', 0.85, True, False),
            ('里急后重', 0.75, False, False),
            ('腹痛', 0.65, False, False),
            ('体重下降', 0.55, False, False),
            ('发热', 0.40, False, False),
        ],
        departments=[
            ('消化内科', 1, '炎症性肠病需肠镜与长期规范治疗'),
        ],
        medicines=[],
    ),
    Disease(
        name='肠梗阻',
        department='外科',
        cause='术后粘连、肿瘤、疝嵌顿等导致肠内容物通过障碍',
        symptom_text='腹痛、腹胀、呕吐、停止排气排便',
        special='「痛、胀、吐、闭」是经典四联征；属外科急症',
        symptoms=[
            ('腹痛', 0.85, True, True),
            ('腹胀', 0.80, True, False),
            ('呕吐', 0.75, False, False),
            ('便秘', 0.60, False, False),
            ('停止排气排便', 0.85, True, True),
        ],
        departments=[
            ('外科', 1, '肠梗阻需外科评估是否手术'),
            ('急诊科', 2, '剧烈腹痛伴呕吐腹胀应即刻急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='结直肠癌',
        department='消化内科',
        cause='腺瘤性息肉恶变，年龄、饮食与遗传是危险因素',
        symptom_text='排便习惯改变、便血、粘液便、腹痛、体重下降、贫血乏力',
        special='40 岁以上新发排便习惯改变或便血应尽早肠镜；早期可无症状',
        symptoms=[
            ('排便习惯改变', 0.85, True, False),
            ('便血', 0.80, True, True),
            ('粘液便', 0.60, False, False),
            ('腹痛', 0.50, False, False),
            ('体重下降', 0.70, False, False),
            ('乏力', 0.50, False, False),
            ('腹部包块', 0.45, False, False),
        ],
        departments=[
            ('消化内科', 1, '结直肠癌需肠镜活检确诊'),
            ('外科', 2, '确诊后外科手术评估'),
        ],
        medicines=[],
    ),
    Disease(
        name='痔',
        department='外科',
        cause='肛垫下移与静脉丛曲张，长期便秘、久坐、妊娠是诱因',
        symptom_text='排便时无痛性鲜红色出血、肛门肿物脱出、肛门不适',
        special='血色鲜红、附着于粪便表面；与结直肠癌的暗红血便需区分',
        symptoms=[
            ('便血', 0.85, True, False),
            ('排便费力', 0.55, False, False),
            ('局部疼痛', 0.45, False, False),
            ('肛门肿物脱出', 0.85, True, False),
        ],
        departments=[
            ('外科', 1, '痔需肛门指检与必要时肠镜排除其他病变'),
        ],
        medicines=[],
    ),

    # ==================== 肝胆胰 ====================
    Disease(
        name='急性胆囊炎',
        department='外科',
        cause='胆囊结石阻塞胆囊管继发感染',
        symptom_text='右上腹持续疼痛、放射至右肩背、发热、恶心呕吐、墨菲征阳性',
        special='多在进食油腻后发作；属外科常见急症',
        symptoms=[
            ('腹痛', 0.80, True, False),
            ('肝区疼痛', 0.75, True, True),
            ('发热', 0.65, False, False),
            ('恶心', 0.60, False, False),
            ('呕吐', 0.55, False, False),
            ('食欲减退', 0.50, False, False),
        ],
        departments=[
            ('外科', 1, '胆囊炎需外科评估手术时机'),
            ('急诊科', 2, '持续右上腹痛伴发热应急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='胆总管结石',
        department='消化内科',
        cause='胆囊结石排入胆总管或原发性胆管结石',
        symptom_text='右上腹痛、皮肤黄染、尿色加深、发热寒战、恶心呕吐',
        special='腹痛、黄疸、发热构成夏科三联征；可继发化脓性胆管炎',
        symptoms=[
            ('肝区疼痛', 0.80, True, False),
            ('皮肤黄染', 0.90, True, False),
            ('尿色加深', 0.80, False, False),
            ('发热', 0.65, False, False),
            ('恶心', 0.55, False, False),
            ('呕吐', 0.50, False, False),
        ],
        departments=[
            ('消化内科', 1, '胆管结石首选内镜下取石'),
            ('外科', 2, '复杂病例外科处理'),
            ('急诊科', 3, '出现寒战高热提示胆管炎，需急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='脂肪肝',
        department='消化内科',
        cause='热量摄入过多、饮酒、代谢综合征导致肝细胞脂肪沉积',
        symptom_text='多数无症状，或右上腹隐痛、乏力、肝区不适',
        special='体检超声发现居多；控制体重是核心治疗',
        symptoms=[
            ('肝区疼痛', 0.45, False, False),
            ('乏力', 0.50, False, False),
            ('腹胀', 0.35, False, False),
        ],
        departments=[
            ('消化内科', 1, '脂肪肝需肝功能与影像评估'),
        ],
        medicines=[],
    ),
    Disease(
        name='急性胰腺炎',
        department='急诊科',
        cause='胆石症、酒精、高甘油三酯血症导致胰酶异常激活',
        symptom_text='突发剧烈上腹部疼痛、向腰背部放射、恶心呕吐、腹胀、发热',
        special='疼痛剧烈且弯腰蜷缩可稍缓解；属急症，重症可危及生命',
        symptoms=[
            ('上腹部疼痛', 0.90, True, True),
            ('腹痛', 0.80, False, False),
            ('恶心', 0.75, False, False),
            ('呕吐', 0.70, False, False),
            ('腹胀', 0.60, False, False),
            ('发热', 0.50, False, False),
            ('腰背痛', 0.45, False, False),
        ],
        departments=[
            ('急诊科', 1, '急性胰腺炎必须急诊，重症需监护'),
            ('消化内科', 2, '稳定后由消化内科继续治疗'),
        ],
        medicines=[],
    ),
    Disease(
        name='乙肝',
        department='肝病科',
        cause='乙型肝炎病毒经血液、母婴或性接触传播',
        symptom_text='乏力、食欲减退、肝区不适、皮肤黄染、尿色加深',
        special='可长期无症状；需定期查肝功能、病毒载量与肝脏超声',
        symptoms=[
            ('乏力', 0.70, True, False),
            ('食欲减退', 0.65, False, False),
            ('肝区疼痛', 0.60, False, False),
            ('皮肤黄染', 0.60, False, False),
            ('尿色加深', 0.55, False, False),
            ('恶心', 0.45, False, False),
        ],
        departments=[
            ('肝病科', 1, '乙肝需专科评估抗病毒指征'),
            ('传染科', 2, '传染病报备与随访'),
        ],
        medicines=[],
    ),
    Disease(
        name='肝硬化',
        department='肝病科',
        cause='慢性病毒性肝炎、酒精性肝病等导致弥漫性肝纤维化与假小叶形成',
        symptom_text='乏力、食欲减退、腹胀、皮肤黄染、下肢水肿、牙龈出血',
        special='失代偿期可并发腹水、食管静脉曲张出血与肝性脑病',
        symptoms=[
            ('乏力', 0.70, True, False),
            ('腹部膨隆', 0.90, True, True),
            ('腹胀', 0.65, False, False),
            ('食欲减退', 0.60, False, False),
            ('皮肤黄染', 0.70, False, False),
            ('水肿', 0.65, False, False),
            ('牙龈红肿出血', 0.40, False, False),
            ('意识模糊', 0.35, False, True),
        ],
        departments=[
            ('肝病科', 1, '肝硬化需专科长期管理并发症'),
            ('消化内科', 2, '消化科可处理静脉曲张出血'),
            ('急诊科', 3, '出现呕血或意识改变时急诊'),
        ],
        medicines=[],
    ),

    # ==================== 泌尿 ====================
    Disease(
        name='急性尿路感染',
        department='泌尿外科',
        cause='大肠埃希菌等细菌经尿道上行感染膀胱与尿道',
        symptom_text='尿频、尿急、尿痛、下腹部不适，可有血尿',
        special='女性多见；出现发热寒战提示上尿路感染',
        symptoms=[
            ('尿频', 0.90, True, False),
            ('尿急', 0.85, True, False),
            ('尿痛', 0.85, True, False),
            ('下腹部疼痛', 0.55, False, False),
            ('血尿', 0.50, False, False),
            ('发热', 0.40, False, False),
        ],
        departments=[
            ('泌尿外科', 1, '尿路感染需尿常规与必要时的培养'),
            ('内科', 2, '单纯性膀胱炎可内科处理'),
        ],
        medicines=[],
    ),
    Disease(
        name='急性肾盂肾炎',
        department='泌尿外科',
        cause='细菌上行至肾盂肾盏引起上尿路感染',
        symptom_text='高热、寒战、腰痛、尿频尿急尿痛、恶心呕吐',
        special='全身症状重；腰痛加高热是区别于膀胱炎的关键',
        symptoms=[
            ('发热', 0.85, True, False),
            ('畏寒', 0.70, False, False),
            ('腰痛', 0.80, True, False),
            ('尿频', 0.75, False, False),
            ('尿急', 0.70, False, False),
            ('尿痛', 0.70, False, False),
            ('恶心', 0.50, False, False),
            ('呕吐', 0.45, False, False),
        ],
        departments=[
            ('泌尿外科', 1, '肾盂肾炎需抗感染治疗与影像评估'),
            ('急诊科', 2, '高热寒战伴腰痛应尽快就诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='泌尿系结石',
        department='泌尿外科',
        cause='尿液中成石物质过饱和析出结晶，草酸钙结石最常见',
        symptom_text='突发腰腹部剧烈绞痛、向会阴部放射、血尿、恶心呕吐、尿频',
        special='绞痛程度剧烈、患者辗转不安是典型表现；结石小于 6mm 多可自行排出',
        symptoms=[
            ('腰痛', 0.85, True, True),
            ('腹痛', 0.75, False, False),
            ('血尿', 0.80, True, False),
            ('恶心', 0.55, False, False),
            ('呕吐', 0.50, False, False),
            ('尿频', 0.45, False, False),
            ('尿急', 0.40, False, False),
        ],
        departments=[
            ('泌尿外科', 1, '结石需影像定位与排石或碎石治疗'),
            ('急诊科', 2, '剧烈绞痛无法缓解时急诊止痛'),
        ],
        medicines=[],
    ),
    Disease(
        name='良性前列腺增生',
        department='泌尿外科',
        cause='年龄增长与雄激素作用导致前列腺组织增生压迫尿道',
        symptom_text='尿频、夜尿增多、尿急、排尿困难、尿线变细、排尿不尽感',
        special='中老年男性常见；尿潴留是急性并发症',
        symptoms=[
            ('尿频', 0.85, True, False),
            ('排尿困难', 0.85, True, False),
            ('尿急', 0.65, False, False),
            ('尿量减少', 0.45, False, False),
            ('下腹部疼痛', 0.35, False, False),
        ],
        departments=[
            ('泌尿外科', 1, '前列腺增生需排尿功能评估'),
        ],
        medicines=[],
    ),
    Disease(
        name='慢性肾脏病',
        department='内科',
        cause='糖尿病、高血压、肾小球肾炎等长期损害肾功能',
        symptom_text='乏力、水肿、食欲减退、尿量减少、皮肤瘙痒、皮肤苍白',
        special='早期可无症状；需查肌酐与尿蛋白',
        symptoms=[
            ('乏力', 0.65, True, False),
            ('水肿', 0.70, True, False),
            ('尿量减少', 0.60, False, False),
            ('食欲减退', 0.55, False, False),
            ('皮肤瘙痒', 0.50, False, False),
            ('皮肤苍白', 0.50, False, False),
            ('恶心', 0.40, False, False),
        ],
        departments=[
            ('内科', 1, '慢性肾脏病需肾功能评估与血压管理'),
            ('泌尿外科', 2, '合并梗阻因素时泌尿外科处理'),
        ],
        medicines=[],
    ),

    # ==================== 妇科 ====================
    Disease(
        name='原发性痛经',
        department='妇产科',
        cause='经期前列腺素分泌增多引起子宫过度收缩与缺血',
        symptom_text='经期下腹痉挛性疼痛、可放射至腰骶部、伴恶心、头痛、乏力',
        special='多见于青春期；疼痛与月经来潮时间高度相关',
        symptoms=[
            ('痛经', 0.95, True, False),
            ('下腹部疼痛', 0.80, False, False),
            ('腰背痛', 0.55, False, False),
            ('恶心', 0.45, False, False),
            ('头痛', 0.40, False, False),
            ('乏力', 0.40, False, False),
        ],
        departments=[
            ('妇产科', 1, '痛经需排除子宫内膜异位症等继发因素'),
        ],
        medicines=[
            ('布洛芬', '原发性痛经的短期止痛，经期开始时服用效果更好', 1, 2),
        ],
    ),
    Disease(
        name='月经失调',
        department='妇产科',
        cause='内分泌紊乱、多囊卵巢综合征、甲状腺疾病或体重剧烈变化',
        symptom_text='月经周期不规律、经量增多或减少、经期延长、闭经',
        special='需排除妊娠；持续异常需查激素与超声',
        symptoms=[
            ('月经不调', 0.95, True, False),
            ('阴道出血', 0.55, False, False),
            ('乏力', 0.35, False, False),
            ('情绪低落', 0.25, False, False),
        ],
        departments=[
            ('妇产科', 1, '月经失调需激素与超声评估'),
        ],
        medicines=[],
    ),
    Disease(
        name='盆腔炎',
        department='妇产科',
        cause='细菌经生殖道上行感染盆腔器官',
        symptom_text='下腹部持续疼痛、白带异常增多有味、发热、性交痛',
        special='可致输卵管粘连与不孕，需足疗程抗感染',
        symptoms=[
            ('下腹部疼痛', 0.90, True, True),
            ('白带异常', 0.80, True, False),
            ('发热', 0.60, False, False),
            ('阴道出血', 0.40, False, False),
            ('腰痛', 0.40, False, False),
        ],
        departments=[
            ('妇产科', 1, '盆腔炎需妇科检查与规范抗感染'),
            ('急诊科', 2, '高热伴剧烈下腹痛时急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='子宫内膜异位症',
        department='妇产科',
        cause='有活性的子宫内膜组织异位生长于盆腔，周期性出血致粘连',
        symptom_text='进行性加重的痛经、性交痛、慢性盆腔痛、不孕',
        special='痛经逐年加重是关键线索；确诊需腹腔镜',
        symptoms=[
            ('痛经', 0.90, True, False),
            ('下腹部疼痛', 0.75, False, False),
            ('腰背痛', 0.45, False, False),
            ('月经不调', 0.40, False, False),
        ],
        departments=[
            ('妇产科', 1, '内异症需妇科专科评估'),
        ],
        medicines=[
            ('布洛芬', '内异症相关痛经的短期止痛，不能阻止病情进展', 3, 1),
        ],
    ),
    Disease(
        name='异位妊娠',
        department='妇产科',
        cause='受精卵着床于子宫腔以外，最常见于输卵管',
        symptom_text='停经后突发下腹剧痛、阴道出血、头晕、晕厥、肛门坠胀',
        special='破裂出血可致休克，属妇科急症；育龄女性腹痛务必查尿妊娠',
        symptoms=[
            ('下腹部疼痛', 0.90, True, True),
            ('阴道出血', 0.80, True, False),
            ('头晕', 0.55, False, False),
            ('皮肤苍白', 0.50, False, False),
            ('大汗', 0.45, False, False),
            ('昏迷', 0.35, False, True),
        ],
        departments=[
            ('妇产科', 1, '异位妊娠需立即妇科处理'),
            ('急诊科', 2, '突发剧痛伴晕厥必须急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='细菌性阴道病',
        department='妇产科',
        cause='阴道内乳酸杆菌减少、厌氧菌过度增殖导致菌群失衡',
        symptom_text='白带增多、稀薄灰白、有鱼腥味，一般无瘙痒',
        special='鱼腥味在性交后或月经后更明显；不属于性传播疾病',
        symptoms=[
            ('白带异常', 0.95, True, False),
            ('皮肤瘙痒', 0.35, False, False),
        ],
        departments=[
            ('妇产科', 1, '阴道病需分泌物检查鉴别病原'),
        ],
        medicines=[],
    ),
]
