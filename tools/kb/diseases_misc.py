# -*- coding: utf-8 -*-
"""病种定义 · 第三组：神经 / 循环 / 骨骼与关节 / 皮肤 / 内分泌。

口径见 diseases_resp.py 头部。本组特别容易写歪的地方：

  - **头痛类疾病的判别**。偏头痛、紧张型头痛、丛集性头痛都挂「头痛」，
    区分点在于「搏动性 / 单侧 / 畏光畏声」还是「双侧紧箍感」还是「眼眶周围剧痛」。
    给错权重会让三种头痛互相抢人，用户看到的首位病因就会随机漂移。

  - **脑卒中的红旗必须响亮**。口角歪斜、言语不清、单侧肢体无力这三条
    同时出现就是 FAST 征象，必须全部标红旗，且「短暂性脑缺血发作」也要标 ——
    症状自行缓解不等于没事，那是卒中的前兆。

  - **关节病**。痛风与类风湿都有关节痛，但痛风是「单关节突发红肿热痛」，
    类风湿是「对称性小关节晨僵」；这两条不挂上去，模型只能瞎猜。
"""
from __future__ import annotations

from typing import List

from schema import Disease

DISEASES: List[Disease] = [
    # ==================== 头痛与神经 ====================
    Disease(
        name='偏头痛',
        department='神经内科',
        cause='三叉神经血管系统激活，与遗传、内分泌及诱因（睡眠不足、特定食物）相关',
        symptom_text='反复发作的单侧搏动性头痛、恶心、呕吐、畏光、畏声，持续 4-72 小时',
        special='活动后加重、安静休息可缓解；部分患者发作前有视觉先兆',
        symptoms=[
            ('单侧头痛', 0.85, True, False),
            ('搏动性头痛', 0.85, True, False),
            ('恶心', 0.60, False, False),
            ('呕吐', 0.50, False, False),
            ('畏光', 0.70, False, False),
            ('畏声', 0.65, False, False),
            ('头痛', 0.60, False, False),
        ],
        departments=[
            ('神经内科', 1, '偏头痛需神经内科评估与预防性治疗'),
        ],
        medicines=[
            ('布洛芬', '偏头痛发作早期的止痛，越早服用效果越好', 1, 2),
        ],
    ),
    Disease(
        name='紧张型头痛',
        department='神经内科',
        cause='颅周肌肉持续收缩与精神压力，常与焦虑、伏案工作相关',
        symptom_text='双侧紧箍样或压迫样头痛、程度轻中度、颈部僵硬、无恶心呕吐',
        special='日常活动不加重；与偏头痛的搏动性单侧痛相反',
        symptoms=[
            ('头痛', 0.80, True, False),
            ('颈部疼痛', 0.55, False, False),
            ('颈部僵硬', 0.45, False, False),
            ('头晕', 0.35, False, False),
            ('焦虑', 0.40, False, False),
        ],
        departments=[
            ('神经内科', 1, '紧张型头痛需与继发性头痛鉴别'),
        ],
        medicines=[
            ('布洛芬', '紧张型头痛发作时的短期止痛，不宜长期频繁使用', 2, 1),
        ],
    ),
    Disease(
        name='丛集性头痛',
        department='神经内科',
        cause='下丘脑节律调控异常导致三叉神经自主神经反射激活',
        symptom_text='单侧眼眶周围剧烈疼痛、结膜充血、流泪、鼻塞、躁动不安，成串发作',
        special='疼痛极剧烈，患者常无法静卧；发作有周期性，固定时段成串出现',
        symptoms=[
            ('单侧头痛', 0.80, False, False),
            ('眼痛', 0.75, True, True),
            ('眼红', 0.60, False, False),
            ('流泪', 0.60, False, False),
            ('鼻塞', 0.45, False, False),
            ('头痛', 0.60, False, False),
        ],
        departments=[
            ('神经内科', 1, '丛集性头痛需专科诊治与吸氧治疗'),
        ],
        medicines=[],
    ),
    Disease(
        name='脑卒中',
        department='急诊科',
        cause='脑动脉血栓形成、栓塞或破裂出血导致脑组织缺血或损伤',
        symptom_text='突发单侧肢体无力麻木、口角歪斜、言语不清、视物模糊、剧烈头痛、意识障碍',
        special='FAST 征象出现即刻拨打 120；溶栓有时间窗，越早越好',
        symptoms=[
            ('肢体无力', 0.85, True, True),
            ('口角歪斜', 0.85, True, True),
            ('言语不清', 0.85, True, True),
            ('肢体麻木', 0.70, False, False),
            ('头痛', 0.50, False, False),
            ('意识模糊', 0.70, False, True),
            ('视野缺损', 0.60, False, False),
            ('步态不稳', 0.65, False, False),
            ('昏迷', 0.50, False, True),
        ],
        departments=[
            ('急诊科', 1, '卒中必须立刻急诊，争取溶栓时间窗'),
            ('神经内科', 2, '卒中单元后续治疗'),
        ],
        medicines=[],
    ),
    Disease(
        name='短暂性脑缺血发作',
        department='神经内科',
        cause='颈动脉或颅内动脉短暂性供血不足，微栓子自溶后缓解',
        symptom_text='突发单侧肢体无力或麻木、言语不清、视物模糊，数分钟至一小时内完全恢复',
        special='症状消失不代表安全，是卒中的强烈预警信号，需尽快就诊',
        symptoms=[
            ('肢体无力', 0.75, True, False),
            ('肢体麻木', 0.70, True, False),
            ('言语不清', 0.70, False, False),
            ('视物模糊', 0.55, False, False),
            ('头晕', 0.45, False, False),
            ('步态不稳', 0.45, False, False),
        ],
        departments=[
            ('神经内科', 1, 'TIA 需尽快评估血管与卒中风险'),
            ('急诊科', 2, '新发症状应即刻急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='癫痫',
        department='神经内科',
        cause='脑神经元异常同步放电，可由遗传、脑外伤、肿瘤或代谢异常引起',
        symptom_text='突发肢体抽搐、意识丧失、口吐白沫、发作后困倦，可有先兆',
        special='单次发作不等于癫痫；驾驶、游泳等活动需谨慎',
        symptoms=[
            ('抽搐', 0.95, True, True),
            ('意识模糊', 0.70, False, False),
            ('昏迷', 0.55, False, True),
            ('乏力', 0.35, False, False),
        ],
        departments=[
            ('神经内科', 1, '癫痫需脑电图与专科用药管理'),
            ('急诊科', 2, '发作持续超过五分钟或连续发作需急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='眩晕症',
        department='神经内科',
        cause='前庭系统、脑干或小脑病变引起平衡功能障碍',
        symptom_text='突发眩晕、视物旋转、站立不稳、恶心呕吐、出汗',
        special='伴随言语不清、肢体无力、走不直提示中枢性眩晕，属危险信号',
        symptoms=[
            ('眩晕', 0.90, True, False),
            ('视物旋转', 0.80, True, False),
            ('头晕', 0.60, False, False),
            ('恶心', 0.60, False, False),
            ('呕吐', 0.50, False, False),
            ('步态不稳', 0.55, False, False),
            ('大汗', 0.40, False, False),
        ],
        departments=[
            ('神经内科', 1, '眩晕需鉴别中枢性与周围性'),
            ('耳鼻喉科', 2, '耳源性眩晕由耳鼻喉科处理'),
        ],
        medicines=[],
    ),
    Disease(
        name='面神经炎',
        department='神经内科',
        cause='面神经非特异性炎症（可能与病毒感染相关），导致单侧面肌瘫痪',
        symptom_text='突发一侧面部麻木、口角歪斜、闭眼不全、鼓腮漏气、味觉减退',
        special='与卒中区别在于不伴肢体无力；早期激素治疗有助于恢复',
        symptoms=[
            ('口角歪斜', 0.90, True, False),
            ('面部麻木', 0.80, True, False),
            ('耳痛', 0.35, False, False),
        ],
        departments=[
            ('神经内科', 1, '面神经炎需与卒中等鉴别'),
        ],
        medicines=[],
    ),
    Disease(
        name='焦虑障碍',
        department='神经内科',
        cause='遗传、应激事件与神经递质失衡共同作用',
        symptom_text='持续紧张不安、心悸、手抖、出汗、失眠、注意力不集中，可伴惊恐发作',
        special='躯体检查往往正常；需与甲亢、心律失常鉴别',
        symptoms=[
            ('焦虑', 0.90, True, False),
            ('心悸', 0.65, False, False),
            ('手抖', 0.55, False, False),
            ('失眠', 0.65, False, False),
            ('注意力不集中', 0.60, False, False),
            ('大汗', 0.40, False, False),
            ('胸闷', 0.50, False, False),
        ],
        departments=[
            ('神经内科', 1, '焦虑障碍需专科评估，必要时心理科协作'),
        ],
        medicines=[],
    ),
    Disease(
        name='抑郁障碍',
        department='神经内科',
        cause='生物、心理与社会因素共同作用，涉及单胺类神经递质功能异常',
        symptom_text='持续情绪低落、兴趣减退、乏力、失眠或嗜睡、食欲改变、注意力下降',
        special='持续两周以上才考虑诊断；需评估自伤风险',
        symptoms=[
            ('情绪低落', 0.90, True, False),
            ('消极观念', 0.90, True, True),
            ('乏力', 0.70, False, False),
            ('失眠', 0.65, False, False),
            ('食欲减退', 0.55, False, False),
            ('注意力不集中', 0.65, False, False),
            ('记忆力下降', 0.50, False, False),
        ],
        departments=[
            ('神经内科', 1, '抑郁障碍需专科评估与规范治疗'),
        ],
        medicines=[],
    ),
    Disease(
        name='失眠障碍',
        department='神经内科',
        cause='心理应激、作息紊乱、环境因素或躯体疾病导致的睡眠启动与维持障碍',
        symptom_text='入睡困难、夜间易醒、早醒、日间乏力、注意力不集中、情绪烦躁',
        special='持续三周以上且影响白天功能才构成障碍；需排除睡眠呼吸暂停',
        symptoms=[
            ('失眠', 0.95, True, False),
            ('乏力', 0.60, False, False),
            ('注意力不集中', 0.60, False, False),
            ('头痛', 0.40, False, False),
            ('焦虑', 0.50, False, False),
        ],
        departments=[
            ('神经内科', 1, '失眠需评估病因与睡眠卫生'),
        ],
        medicines=[],
    ),

    # ==================== 循环系统 ====================
    Disease(
        name='高血压',
        department='心内科',
        cause='遗传、高盐饮食、肥胖、精神应激等导致动脉压持续升高',
        symptom_text='多数无症状，或头晕、头痛、心悸、耳鸣、颈部僵硬',
        special='「无声杀手」，多在体检发现；长期不控制损伤心脑肾',
        symptoms=[
            ('头晕', 0.60, True, False),
            ('头痛', 0.55, False, False),
            ('心悸', 0.45, False, False),
            ('耳鸣', 0.35, False, False),
            ('颈部僵硬', 0.35, False, False),
        ],
        departments=[
            ('心内科', 1, '高血压需规范监测与长期用药'),
            ('内科', 2, '基层内科可起始管理'),
        ],
        medicines=[],
    ),
    Disease(
        name='心绞痛',
        department='心内科',
        cause='冠状动脉粥样硬化导致心肌供氧不足，多在劳力或情绪激动时发作',
        symptom_text='胸骨后压榨性疼痛、可放射至左肩左臂或下颌、持续数分钟、休息或含服硝酸甘油缓解',
        special='疼痛持续超过二十分钟不缓解需警惕心肌梗死',
        symptoms=[
            ('胸痛', 0.90, True, False),
            ('胸闷', 0.70, False, False),
            ('心悸', 0.45, False, False),
            ('呼吸困难', 0.50, False, False),
            ('大汗', 0.40, False, False),
        ],
        departments=[
            ('心内科', 1, '心绞痛需心电图与冠脉评估'),
            ('急诊科', 2, '休息不缓解的胸痛立即急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='急性心肌梗死',
        department='急诊科',
        cause='冠状动脉急性闭塞导致心肌持续缺血坏死',
        symptom_text='持续剧烈胸痛、压榨感、放射至左肩或下颌、大汗、呼吸困难、濒死感',
        special='黄金救治时间窗两小时；立即拨打 120，不要自行驾车',
        symptoms=[
            ('胸痛', 0.95, True, True),
            ('大汗', 0.75, False, False),
            ('呼吸困难', 0.70, False, True),
            ('胸闷', 0.70, False, False),
            ('恶心', 0.45, False, False),
            ('心悸', 0.55, False, False),
            ('皮肤苍白', 0.50, False, False),
            ('意识模糊', 0.35, False, True),
        ],
        departments=[
            ('急诊科', 1, '心梗必须立即急诊开通血管'),
            ('心内科', 2, '急症处理后由心内科继续'),
        ],
        medicines=[],
    ),
    Disease(
        name='心律失常',
        department='心内科',
        cause='心脏传导系统异常，可由冠心病、电解质紊乱、甲亢或情绪诱发',
        symptom_text='心悸、心跳加快或不规则、胸闷、头晕、乏力，可有黑矇',
        special='伴晕厥的心律失常需尽快评估；偶发早搏多无危险',
        symptoms=[
            ('心悸', 0.90, True, False),
            ('胸闷', 0.55, False, False),
            ('头晕', 0.50, False, False),
            ('乏力', 0.45, False, False),
            ('呼吸困难', 0.40, False, False),
        ],
        departments=[
            ('心内科', 1, '心律失常需心电图或动态心电图确认'),
            ('急诊科', 2, '伴晕厥或持续心悸应尽快就诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='心力衰竭',
        department='心内科',
        cause='冠心病、高血压、心肌病等导致心脏泵血功能下降',
        symptom_text='活动后气短、夜间不能平卧、下肢水肿、乏力、咳嗽',
        special='夜间阵发性呼吸困难是典型表现；需限盐限水并规范用药',
        symptoms=[
            ('端坐呼吸', 0.95, True, True),
            ('呼吸困难', 0.70, True, True),
            ('水肿', 0.75, True, False),
            ('乏力', 0.60, False, False),
            ('憋气', 0.65, False, False),
            ('咳嗽', 0.40, False, False),
            ('心悸', 0.45, False, False),
        ],
        departments=[
            ('心内科', 1, '心衰需心功能评估与长期管理'),
            ('急诊科', 2, '静息状态下气促应即刻急诊'),
        ],
        medicines=[],
    ),

    # ==================== 骨骼关节 ====================
    Disease(
        name='骨折',
        department='骨科',
        cause='外力撞击、跌倒或骨质疏松导致骨连续性中断',
        symptom_text='局部疼痛、肿胀、功能障碍、畸形、异常活动、骨擦音',
        special='怀疑骨折时不要反复活动患处；老年人跌倒后腰痛需排除椎体压缩骨折',
        symptoms=[
            ('局部疼痛', 0.65, False, False),
            ('局部肿胀', 0.80, False, False),
            ('功能障碍', 0.80, False, False),
            ('肢体畸形', 0.85, False, True),
            ('异常活动', 0.85, False, True),
            ('骨擦感', 0.85, False, True),
        ],
        departments=[
            ('骨科', 1, '骨折需影像确认与复位固定'),
            ('急诊科', 2, '开放伤或畸形明显时急诊处理'),
            ('外科', 3, '无骨科时可先到外科'),
        ],
        medicines=[],
    ),
    Disease(
        name='腰椎间盘突出症',
        department='骨科',
        cause='椎间盘退变后髓核突出压迫神经根',
        symptom_text='腰痛伴单侧下肢放射痛、麻木、活动受限，咳嗽用力时加重',
        special='下肢放射痛与麻木是区别于单纯腰肌劳损的关键',
        symptoms=[
            ('腰痛', 0.85, True, False),
            ('腰背痛', 0.70, False, False),
            ('肢体麻木', 0.70, True, False),
            ('活动受限', 0.60, False, False),
            ('肢体无力', 0.50, False, False),
        ],
        departments=[
            ('骨科', 1, '腰突需影像评估与康复治疗'),
            ('神经内科', 2, '神经症状明显时协助评估'),
        ],
        medicines=[
            ('布洛芬', '腰痛急性期的短期止痛与消炎，需注意胃部不适', 2, 1),
        ],
    ),
    Disease(
        name='腰肌劳损',
        department='骨科',
        cause='长期姿势不良、久坐或反复弯腰导致腰部肌肉筋膜慢性损伤',
        symptom_text='腰部酸痛胀痛、劳累后加重、休息后缓解、晨起僵硬、活动受限',
        special='疼痛局限于腰部，不向下肢放射；这是与腰突的关键区别',
        symptoms=[
            ('腰痛', 0.85, True, False),
            ('腰背痛', 0.80, True, False),
            ('活动受限', 0.55, False, False),
            ('肌肉酸痛', 0.55, False, False),
        ],
        departments=[
            ('骨科', 1, '腰肌劳损需排除椎间盘与椎体病变'),
        ],
        medicines=[
            ('布洛芬', '腰部肌肉疼痛的短期止痛，配合休息与姿势调整', 2, 1),
        ],
    ),
    Disease(
        name='颈椎病',
        department='骨科',
        cause='颈椎间盘退变与骨质增生压迫神经根或脊髓',
        symptom_text='颈部疼痛僵硬、上肢麻木无力、头晕、手指不灵活',
        special='长期低头工作人群高发；出现走路踩棉花感提示脊髓受压',
        symptoms=[
            ('颈部疼痛', 0.85, True, False),
            ('颈部僵硬', 0.70, False, False),
            ('肢体麻木', 0.70, True, False),
            ('头晕', 0.50, False, False),
            ('肢体无力', 0.45, False, False),
            ('头痛', 0.40, False, False),
        ],
        departments=[
            ('骨科', 1, '颈椎病需影像评估神经受压程度'),
            ('神经内科', 2, '神经症状明显时协助'),
        ],
        medicines=[],
    ),
    Disease(
        name='膝骨关节炎',
        department='骨科',
        cause='关节软骨退变、磨损，年龄、肥胖与过度负重是主要因素',
        symptom_text='膝关节疼痛、上下楼梯加重、晨起僵硬、关节肿胀、活动受限',
        special='晨僵一般不超过三十分钟；与类风湿的长晨僵不同',
        symptoms=[
            ('关节疼痛', 0.90, True, False),
            ('关节僵硬', 0.65, False, False),
            ('关节肿胀', 0.60, False, False),
            ('活动受限', 0.65, False, False),
            ('局部肿胀', 0.45, False, False),
        ],
        departments=[
            ('骨科', 1, '骨关节炎需影像评估与康复指导'),
        ],
        medicines=[
            ('布洛芬', '膝骨关节炎疼痛的短期缓解，长期使用需评估胃肠与肾脏风险', 2, 1),
        ],
    ),
    Disease(
        name='类风湿关节炎',
        department='骨科',
        cause='自身免疫异常导致滑膜慢性炎症，逐步侵蚀关节',
        symptom_text='对称性小关节肿痛、晨僵超过一小时、关节畸形、乏力、低热',
        special='对称性与长晨僵是核心线索；需尽早使用改善病情抗风湿药',
        symptoms=[
            ('关节疼痛', 0.85, True, False),
            ('关节肿胀', 0.75, True, False),
            ('关节僵硬', 0.80, True, False),
            ('乏力', 0.55, False, False),
            ('发热', 0.35, False, False),
            ('活动受限', 0.55, False, False),
        ],
        departments=[
            ('骨科', 1, '类风湿需风湿免疫专科评估'),
            ('内科', 2, '无专科时可先内科转诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='痛风',
        department='骨科',
        cause='尿酸代谢异常导致尿酸盐结晶沉积于关节',
        symptom_text='单关节突发红肿热痛、夜间发作、第一跖趾关节最常见、疼痛剧烈',
        special='发作前常有饮酒或高嘌呤饮食；与类风湿的对称性小关节痛相反',
        symptoms=[
            ('关节疼痛', 0.90, True, False),
            ('关节肿胀', 0.80, True, False),
            ('局部疼痛', 0.70, False, False),
            ('局部肿胀', 0.60, False, False),
            ('皮肤红斑', 0.55, False, False),
        ],
        departments=[
            ('骨科', 1, '痛风需查血尿酸并规范降尿酸'),
            ('内科', 2, '内科可处理急性期与长期管理'),
        ],
        medicines=[
            ('布洛芬', '痛风急性发作的短期止痛消炎，不能替代降尿酸治疗', 2, 1),
        ],
    ),
    Disease(
        name='腱鞘炎',
        department='骨科',
        cause='肌腱与腱鞘反复摩擦导致无菌性炎症，常见于手腕与拇指',
        symptom_text='局部疼痛、活动时加重、压痛、活动受限，可有弹响',
        special='反复使用手机或手工劳动人群高发；休息与制动是基础治疗',
        symptoms=[
            ('手腕疼痛', 0.95, True, False),
            ('局部疼痛', 0.60, False, False),
            ('活动受限', 0.70, True, False),
            ('局部肿胀', 0.50, False, False),
        ],
        departments=[
            ('骨科', 1, '腱鞘炎需评估是否需局部封闭或手术'),
        ],
        medicines=[
            ('布洛芬', '腱鞘炎疼痛的短期缓解，配合制动休息', 2, 1),
        ],
    ),
    Disease(
        name='踝关节扭伤',
        department='骨科',
        cause='足踝过度内翻导致外侧韧带拉伤或撕裂',
        symptom_text='扭伤后局部疼痛、肿胀、皮下瘀斑、活动受限、不能负重',
        special='急性期遵循休息、冰敷、加压、抬高；肿胀明显需排除骨折',
        symptoms=[
            ('局部疼痛', 0.85, True, False),
            ('局部肿胀', 0.85, True, False),
            ('瘀点瘀斑', 0.65, False, False),
            ('活动受限', 0.70, False, False),
            ('功能障碍', 0.50, False, False),
        ],
        departments=[
            ('骨科', 1, '扭伤需评估韧带损伤程度并排除骨折'),
            ('急诊科', 2, '无法负重或畸形明显时急诊'),
        ],
        medicines=[
            ('布洛芬', '踝扭伤急性期后的短期止痛，前 48 小时以冰敷为主', 2, 1),
        ],
    ),
    Disease(
        name='骨质疏松',
        department='骨科',
        cause='骨量减少与骨微结构破坏，绝经后女性与老年人高发',
        symptom_text='多无症状，或腰背痛、身高变矮、轻微外力即骨折',
        special='「沉默的疾病」，常在骨折后才被发现；需查骨密度',
        symptoms=[
            ('腰背痛', 0.70, True, False),
            ('腰痛', 0.60, False, False),
            ('局部疼痛', 0.40, False, False),
        ],
        departments=[
            ('骨科', 1, '骨质疏松需骨密度检测与抗骨松治疗'),
        ],
        medicines=[],
    ),

    # ==================== 皮肤 ====================
    Disease(
        name='湿疹',
        department='皮肤科',
        cause='皮肤屏障功能异常与免疫异常，受环境、过敏原与精神因素影响',
        symptom_text='皮肤红斑、丘疹、水疱、糜烂、渗液、结痂、脱屑、剧烈瘙痒、反复发作',
        special='瘙痒剧烈、反复发作；需长期保湿修复屏障',
        symptoms=[
            ('皮肤瘙痒', 0.90, True, False),
            ('皮肤红斑', 0.80, True, False),
            ('丘疹', 0.65, False, False),
            ('渗液', 0.55, False, False),
            ('结痂', 0.50, False, False),
            ('脱屑', 0.55, False, False),
            ('皮肤干燥', 0.60, False, False),
        ],
        departments=[
            ('皮肤科', 1, '湿疹需皮肤科规范外用与保湿治疗'),
        ],
        medicines=[
            ('999皮炎平', '湿疹皮炎引起的瘙痒与红斑的短期局部缓解，面部与破损皮肤慎用', 2, 1),
        ],
    ),
    Disease(
        name='荨麻疹',
        department='皮肤科',
        cause='肥大细胞释放组胺导致血管通透性增加，食物、药物、感染均可诱发',
        symptom_text='皮肤突发风团、剧烈瘙痒、时起时消、单个皮损多在 24 小时内消退',
        special='风团来去迅速是其特点；伴呼吸困难或喉头紧缩感需立即急诊',
        symptoms=[
            ('风团', 0.95, True, False),
            ('皮肤瘙痒', 0.85, True, False),
            ('皮肤红斑', 0.55, False, False),
            ('呼吸困难', 0.25, False, True),
            ('喉头水肿', 0.20, False, True),
        ],
        departments=[
            ('皮肤科', 1, '荨麻疹需抗组胺治疗并寻找诱因'),
            ('急诊科', 2, '伴呼吸困难或喉头紧缩感立即急诊'),
        ],
        medicines=[],
    ),
    Disease(
        name='接触性皮炎',
        department='皮肤科',
        cause='皮肤接触致敏物或刺激物后发生的炎症反应',
        symptom_text='接触部位边界清楚的红斑、丘疹、水疱、瘙痒，多在接触后数小时至数天出现',
        special='皮损范围与接触物形状一致是关键线索',
        symptoms=[
            ('皮肤红斑', 0.85, True, False),
            ('皮肤瘙痒', 0.80, True, False),
            ('丘疹', 0.60, False, False),
            ('水疱', 0.50, False, False),
        ],
        departments=[
            ('皮肤科', 1, '接触性皮炎需识别并避免接触物'),
        ],
        medicines=[
            ('999皮炎平', '接触性皮炎局部瘙痒与红斑的短期缓解', 2, 1),
        ],
    ),
    Disease(
        name='痤疮',
        department='皮肤科',
        cause='毛囊皮脂腺导管角化异常、皮脂分泌过多与痤疮丙酸杆菌增殖',
        symptom_text='面部或胸背部粉刺、丘疹、脓疱、结节，青少年高发',
        special='避免挤压；中重度需规范外用或口服药物',
        symptoms=[
            ('丘疹', 0.80, True, False),
            ('皮肤红斑', 0.45, False, False),
            ('局部疼痛', 0.35, False, False),
        ],
        departments=[
            ('皮肤科', 1, '痤疮需分级治疗'),
        ],
        medicines=[],
    ),
    Disease(
        name='带状疱疹后神经痛',
        department='神经内科',
        cause='带状疱疹皮疹愈合后病毒损伤神经导致的持续性疼痛',
        symptom_text='皮疹愈合后原部位持续灼痛、针刺样痛、触痛，可持续数月',
        special='年龄越大风险越高；早期抗病毒可降低发生率',
        symptoms=[
            ('局部疼痛', 0.90, True, False),
            ('皮肤瘙痒', 0.35, False, False),
            ('失眠', 0.40, False, False),
            ('焦虑', 0.35, False, False),
        ],
        departments=[
            ('神经内科', 1, '神经痛需专科镇痛治疗'),
            ('皮肤科', 2, '皮肤科随访原皮损'),
        ],
        medicines=[],
    ),

    # ==================== 内分泌与代谢 ====================
    Disease(
        name='2 型糖尿病',
        department='内科',
        cause='胰岛素抵抗与胰岛 β 细胞功能减退共同导致血糖升高',
        symptom_text='多饮、多尿、多食、体重下降、乏力，或体检发现血糖升高',
        special='早期常无症状；需长期监测血糖与并发症筛查',
        symptoms=[
            ('多饮多尿', 0.90, True, False),
            ('口渴', 0.70, False, False),
            ('体重下降', 0.60, False, False),
            ('乏力', 0.55, False, False),
            ('皮肤瘙痒', 0.35, False, False),
        ],
        departments=[
            ('内科', 1, '糖尿病需内分泌或内科长期管理'),
        ],
        medicines=[],
    ),
    Disease(
        name='甲状腺功能亢进',
        department='内科',
        cause='甲状腺激素分泌过多，Graves 病最常见',
        symptom_text='心悸、怕热多汗、手抖、体重下降、易饥多食、焦虑失眠',
        special='「吃得多还变瘦」是典型线索；可伴突眼与甲状腺肿大',
        symptoms=[
            ('心悸', 0.80, True, False),
            ('手抖', 0.75, True, False),
            ('体重下降', 0.75, True, False),
            ('大汗', 0.60, False, False),
            ('焦虑', 0.55, False, False),
            ('失眠', 0.50, False, False),
            ('腹泻', 0.40, False, False),
        ],
        departments=[
            ('内科', 1, '甲亢需甲状腺功能检查与专科治疗'),
        ],
        medicines=[],
    ),
    Disease(
        name='甲状腺功能减退',
        department='内科',
        cause='甲状腺激素分泌不足，桥本甲状腺炎是最常见原因',
        symptom_text='乏力、怕冷、体重增加、便秘、皮肤干燥、反应迟钝、月经不调',
        special='症状隐匿易被当成「累了」；需查甲状腺功能',
        symptoms=[
            ('乏力', 0.75, True, False),
            ('畏寒', 0.65, False, False),
            ('便秘', 0.55, False, False),
            ('皮肤干燥', 0.55, False, False),
            ('水肿', 0.45, False, False),
            ('月经不调', 0.45, False, False),
            ('记忆力下降', 0.45, False, False),
        ],
        departments=[
            ('内科', 1, '甲减需甲状腺功能检查与替代治疗'),
        ],
        medicines=[],
    ),
    Disease(
        name='缺铁性贫血',
        department='内科',
        cause='铁摄入不足、吸收障碍或慢性失血导致血红蛋白合成减少',
        symptom_text='乏力、头晕、皮肤苍白、心悸、活动后气短、注意力不集中',
        special='女性月经过多与消化道慢性失血是常见原因；需查明失血来源',
        symptoms=[
            ('乏力', 0.80, True, False),
            ('皮肤苍白', 0.75, True, False),
            ('头晕', 0.65, False, False),
            ('心悸', 0.55, False, False),
            ('呼吸困难', 0.40, False, False),
            ('注意力不集中', 0.40, False, False),
            ('脱发', 0.30, False, False),
        ],
        departments=[
            ('内科', 1, '贫血需血常规与铁代谢检查，并查明病因'),
            ('消化内科', 2, '怀疑消化道失血时需胃肠镜'),
        ],
        medicines=[],
    ),
    Disease(
        name='高脂血症',
        department='心内科',
        cause='饮食结构、遗传与代谢异常导致血脂升高',
        symptom_text='多数无症状，体检发现胆固醇或甘油三酯升高，可有头晕、乏力',
        special='无症状但显著增加动脉粥样硬化风险；需长期生活方式干预',
        symptoms=[
            ('头晕', 0.35, False, False),
            ('乏力', 0.35, False, False),
        ],
        departments=[
            ('心内科', 1, '血脂异常需心血管风险评估'),
            ('内科', 2, '内科可起始管理'),
        ],
        medicines=[],
    ),
    Disease(
        name='中暑',
        department='急诊科',
        cause='高温高湿环境下体温调节失衡，热射病可致多器官衰竭',
        symptom_text='高热、大汗或无汗、头晕、头痛、恶心、乏力，重者意识模糊、抽搐',
        special='热射病属致命急症；应迅速降温并立即送医',
        symptoms=[
            ('发热', 0.80, True, True),
            ('皮肤干热', 0.90, True, True),
            ('头晕', 0.70, False, False),
            ('头痛', 0.60, False, False),
            ('大汗', 0.70, False, False),
            ('恶心', 0.55, False, False),
            ('乏力', 0.60, False, False),
            ('意识模糊', 0.50, False, True),
            ('抽搐', 0.35, False, True),
        ],
        departments=[
            ('急诊科', 1, '中暑尤其热射病必须急诊降温补液'),
        ],
        medicines=[],
    ),
]
