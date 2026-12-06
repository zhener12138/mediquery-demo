<template>
  <div class="home">
    <!-- 首屏：左说事，右给一张墨迹。图片不是装饰，它替我们说明「这是在帮你把乱糟糟的说清楚」 -->
    <section class="hero">
      <div class="hero-inner">
        <div class="hero-copy">
          <div class="hero-badge">
            <span class="dot"></span>
            AI 在线问诊 · 全程对话式
          </div>
          <h1 class="hero-title">
            把症状说清楚<br />
            <span class="grad">剩下的交给它</span>
          </h1>
          <p class="hero-sub">
            不是关键词搜索，是一次真正的问诊。它会追问、会收敛，最后给你一份带建议科室和危险信号提示的小结。
          </p>
          <div class="hero-actions">
            <el-button type="primary" size="large" class="cta" @click="startNow">
              <el-icon class="mr"><ChatDotRound /></el-icon>
              {{ auth.isLoggedIn() ? '开始问诊' : '免费开始问诊' }}
            </el-button>
            <span class="hero-note">无需挂号 · 不替代面诊</span>
          </div>
          <!--
            真实计数：接口拿不到就整条不显示，不编数字。
            注意「你已完成 N 次」用的是 myConsultationCount（本人的），
            不是 consultationCount（全库累计）—— 全库数字放在 CTA 下面，
            新注册用户会把它读成「我已经聊了 N 次」，2026-12-06 就是这么翻车的。
          -->
          <div v-if="stats" class="hero-stats">
            <template v-if="myCount !== null">
              <span>你已完成 <b>{{ myCount }}</b> 次问诊</span>
              <span class="sep"></span>
            </template>
            <span>知识库收录 <b>{{ stats.illnessCount }}</b> 种疾病 · <b>{{ stats.medicineCount }}</b> 种药品</span>
          </div>
        </div>

        <!-- 墨迹：装在一张「纸」里，配一行小字说明它是什么 -->
        <figure class="hero-art">
          <div class="art-frame">
            <img src="/img/ink-branch.jpg" alt="一枝墨色的枝，像被理顺的线索" loading="eager" />
          </div>
          <figcaption>
            <span class="art-index">壹</span>
            说乱了没关系，梳理是它的事
          </figcaption>
        </figure>
      </div>
    </section>

    <!-- 知识库：它不是一张查表，是底下一摞标本 -->
    <section class="corpus">
      <div class="corpus-inner">
        <figure class="corpus-art">
          <img src="/img/herbs.jpg" alt="银杏叶、菊花与当归的线描图" loading="lazy" />
        </figure>
        <div class="corpus-text">
          <p class="eyebrow">CORPUS · 知识库</p>
          <h2 class="section-title left">
            它肚子里有一部药典<br />
            但不会把药典念给你听
          </h2>
          <p class="corpus-desc">
            疾病、药品、症状别名、科室归属，都被整理成可检索的结构。你描述的是「咳了三天还有黄痰」，
            它要能把这句话对到「急性支气管炎」这种词上，再把科室、危险信号一起带出来。
          </p>
          <ul class="corpus-list">
            <li v-for="(c, i) in corpus" :key="i">
              <span class="corpus-k">{{ c.k }}</span>
              <span class="corpus-v">{{ c.v }}</span>
            </li>
          </ul>
        </div>
      </div>
    </section>

    <!-- 问诊流程：三步，把「和搜索有什么不一样」讲清楚 -->
    <section class="flow">
      <h2 class="section-title">一次问诊，是这样发生的</h2>
      <div class="flow-grid">
        <div v-for="(s, i) in steps" :key="i" class="flow-card">
          <div class="flow-num">{{ String(i + 1).padStart(2, '0') }}</div>
          <div class="flow-icon" :style="{ color: s.color, background: s.bg }">
            <el-icon :size="22"><component :is="s.icon" /></el-icon>
          </div>
          <h3>{{ s.title }}</h3>
          <p>{{ s.desc }}</p>
        </div>
      </div>
    </section>

    <!-- 能力清单：把「智能」翻译成用户能感知的事 -->
    <section class="features">
      <div class="feat-text">
        <p class="eyebrow">PRINCIPLES · 我们怎么做的</p>
        <h2 class="section-title left">它不是查表，是问诊</h2>
        <ul class="feat-list">
          <li v-for="(f, i) in features" :key="i">
            <span class="tick">
              <el-icon :size="12"><Check /></el-icon>
            </span>
            <div>
              <strong>{{ f.title }}</strong>
              <p>{{ f.desc }}</p>
            </div>
          </li>
        </ul>
      </div>

      <!-- 小结卡片预览：让用户提前看到交付物长什么样 -->
      <div class="feat-preview">
        <div class="preview-card">
          <div class="preview-head">
            <el-icon :size="16" color="var(--brand)"><Document /></el-icon>
            <span>问诊小结</span>
            <el-tag size="small" type="success" effect="plain">已生成</el-tag>
          </div>
          <div class="preview-row">
            <span class="k">主诉</span>
            <span class="v">咳嗽三天，夜间加重，有黄痰</span>
          </div>
          <div class="preview-row">
            <span class="k">症状</span>
            <span class="v">
              <el-tag v-for="t in previewSymptoms" :key="t" size="small" class="chip">{{ t }}</el-tag>
            </span>
          </div>
          <div class="preview-row">
            <span class="k">病程</span>
            <span class="v">约 3 天</span>
          </div>
          <div class="preview-row">
            <span class="k">方向</span>
            <span class="v">
              <el-tag v-for="t in previewDirections" :key="t" size="small" class="chip">{{ t }}</el-tag>
            </span>
          </div>
          <div class="preview-row">
            <span class="k">建议科室</span>
            <span class="v">
              <el-tag size="small" type="info" class="chip">呼吸内科</el-tag>
            </span>
          </div>
          <div class="preview-sep"></div>
          <p class="preview-disclaimer">
            以上为示例内容。实际小结由 AI 根据你的对话整理，不构成医疗诊断。
          </p>
        </div>
      </div>
    </section>

    <!-- 底部 CTA：一张压在墨迹上的纸 -->
    <section class="tail">
      <div class="tail-art" aria-hidden="true"></div>
      <div class="tail-inner">
        <h2>现在就说说，哪里不舒服</h2>
        <p>大部分人第一句话都说不完整。没关系，它会问你。</p>
        <el-button type="primary" size="large" class="cta" @click="startNow">开始问诊</el-button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import {
  ChatDotRound,
  ChatLineSquare,
  Document,
  Check,
  Aim,
} from '@element-plus/icons-vue'
import { onMounted, ref } from 'vue'
import api from '@/api'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

interface HomeStats {
  /** 全库累计完成数。只有统计意义，**不当作个人数字展示**。 */
  consultationCount: number
  /** 本人的完成数。匿名请求里没有这个字段，所以是可选的。 */
  myConsultationCount?: number
  illnessCount: number
  medicineCount: number
}

/**
 * 落地页的底数。
 *
 * <p>拿不到就保持 null，整条不渲染——首页宁可少一行，也不摆一个编出来的数字。
 */
const stats = ref<HomeStats | null>(null)

/**
 * 当前用户自己的完成数。
 *
 * <p>单独拎出来而不是直接用 {@code stats.myConsultationCount}，是为了区分
 * 「没登录 / 接口没返回」和「登录了但确实 0 次」：前者是 {@code null}，整条不显示；
 * 后者是 {@code 0}，要如实显示「你已完成 0 次问诊」。把两者混成一个 falsy 值，
 * 新用户就永远看不到自己的真实进度。
 */
const myCount = ref<number | null>(null)

onMounted(async () => {
  try {
    // api 返回的是完整响应体 {code,message,data}，计数在 data 里
    const res: any = await api.get('/stats')
    stats.value = res?.data ?? null
    const mine = res?.data?.myConsultationCount
    myCount.value = typeof mine === 'number' ? mine : null
  } catch {
    stats.value = null
    myCount.value = null
  }
})

const steps = [
  {
    icon: ChatLineSquare,
    title: '说清楚哪里不舒服',
    desc: '用大白话描述就行。什么时候开始的、什么感觉、有没有别的伴随症状。',
    color: 'var(--brand)',
    bg: 'var(--brand-wash)',
  },
  {
    icon: Aim,
    title: '它会追问关键细节',
    desc: '每轮只问最要紧的两三个问题，把模糊的描述一点点收敛成清晰的线索。',
    color: 'var(--gold)',
    bg: 'var(--gold-wash)',
  },
  {
    icon: Document,
    title: '拿到一份结构化小结',
    desc: '主诉、症状标签、可能方向、建议科室，还有需要立刻就医的危险信号提示。',
    color: 'var(--ink-2)',
    bg: 'var(--paper-2)',
  },
]

const features = [
  {
    title: '危险信号优先识别',
    desc: '描述里出现危及生命的信号时，它会先让你去医院，而不是继续聊天。',
  },
  {
    title: '不做确诊，不给处方',
    desc: '它只给方向和建议，说「更倾向于」而不是「你就是」。剂量一律不给。',
  },
  {
    title: '记录留存，随时回看',
    desc: '每次问诊都是一张有状态的单子。完结后小结会一直留着，随时能翻。',
  },
]

const corpus = [
  { k: '疾病', v: '按科室与症状归档，含别名与口语说法' },
  { k: '药品', v: '适应症与常见组合，用于核对方向' },
  { k: '危险信号', v: '独立清单，先于其他判断触发' },
]

const previewSymptoms = ['干咳', '黄痰', '夜间加重']
const previewDirections = ['急性支气管炎', '病毒性感冒']

function startNow() {
  router.push({ name: 'consultation' })
}
</script>

<style scoped>
/* 首页不铺底色：纸色与纸纹来自 body，这里只负责排版与节奏 */
.home {
  background: transparent;
}

/* ================= 首屏 ================= */

.hero {
  position: relative;
  padding: 92px 24px 84px;
  border-bottom: 1px solid var(--line);
  overflow: hidden;
}
/* 右上角一团极淡的墨绿晕，像宣纸吸了水 */
.hero::before {
  content: '';
  position: absolute;
  top: -300px;
  right: -140px;
  width: 780px;
  height: 640px;
  background: radial-gradient(circle at 50% 50%, rgba(31, 67, 56, 0.1) 0%, rgba(31, 67, 56, 0) 62%);
  pointer-events: none;
}
/* 底部一条旧金细线，压住一点存在感 */
.hero::after {
  content: '';
  position: absolute;
  left: 50%;
  bottom: -1px;
  width: 120px;
  height: 1px;
  transform: translateX(-50%);
  background: var(--gold-2);
}

.hero-inner {
  position: relative;
  max-width: 1040px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 64px;
  align-items: center;
}

.hero-copy {
  min-width: 0;
}

.hero-badge {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  padding: 6px 16px;
  font-size: 12px;
  letter-spacing: 0.18em;
  color: var(--ink-3);
  background: var(--card);
  border: 1px solid var(--line-2);
  border-radius: 999px;
  animation: rise 0.7s 0.05s cubic-bezier(0.22, 0.61, 0.36, 1) both;
}
.hero-badge .dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--gold);
}

.hero-title {
  margin: 28px 0 22px;
  font-family: var(--font-serif);
  font-size: 50px;
  line-height: 1.28;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--ink);
  animation: rise 0.7s 0.13s cubic-bezier(0.22, 0.61, 0.36, 1) both;
}
/* 「剩下的交给它」不换色，只加一条贴字沿的金线 */
.hero-title .grad {
  position: relative;
  color: var(--brand);
}
.hero-title .grad::after {
  content: '';
  position: absolute;
  left: 2px;
  right: 2px;
  bottom: -2px;
  height: 1px;
  background: linear-gradient(90deg, var(--gold) 0%, rgba(164, 129, 60, 0) 92%);
}

.hero-sub {
  max-width: 480px;
  font-size: 15px;
  line-height: 2;
  color: var(--ink-2);
  animation: rise 0.7s 0.21s cubic-bezier(0.22, 0.61, 0.36, 1) both;
}

.hero-actions {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
  margin-top: 36px;
  animation: rise 0.7s 0.29s cubic-bezier(0.22, 0.61, 0.36, 1) both;
}
.cta {
  letter-spacing: 0.06em;
}
.mr {
  margin-right: 7px;
}
.hero-note {
  font-size: 12px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.hero-stats {
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
  margin-top: 40px;
  padding-top: 22px;
  border-top: 1px solid var(--line);
  font-size: 12.5px;
  letter-spacing: 0.04em;
  color: var(--ink-3);
  animation: rise 0.7s 0.37s cubic-bezier(0.22, 0.61, 0.36, 1) both;
}
.hero-stats b {
  padding: 0 3px;
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}
.hero-stats .sep {
  width: 1px;
  height: 12px;
  background: var(--line-3);
}

/* 图：外面一层纸框，图本身带纸色底，和页面同源 */
.hero-art {
  position: relative;
  margin: 0;
  animation: rise 0.9s 0.2s cubic-bezier(0.22, 0.61, 0.36, 1) both;
}
.art-frame {
  position: relative;
  padding: 10px;
  background: var(--card);
  border: 1px solid var(--line-2);
  box-shadow: var(--shadow-2);
}
/* 图是纸上的墨，用 multiply 把白底吃掉，别让它在纸色上留一块白 */
.art-frame img {
  display: block;
  width: 100%;
  height: auto;
  aspect-ratio: 1 / 1;
  object-fit: cover;
  mix-blend-mode: multiply;
}
.hero-art figcaption {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
  font-size: 12px;
  letter-spacing: 0.06em;
  color: var(--muted);
}
.art-index {
  font-family: var(--font-serif);
  font-size: 11px;
  letter-spacing: 0.2em;
  color: var(--gold);
}

/* ================= 知识库 ================= */

.corpus {
  padding: 84px 24px 88px;
  border-bottom: 1px solid var(--line);
}
.corpus-inner {
  max-width: 1040px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 0.8fr 1.2fr;
  gap: 64px;
  align-items: center;
}
/* 标本图：做成一张贴在册页上的图版，左边一道纸胶的错觉 */
.corpus-art {
  position: relative;
  margin: 0;
  padding: 14px;
  background: var(--card);
  border: 1px solid var(--line);
  transform: rotate(-0.7deg);
  box-shadow: var(--shadow-1);
}
.corpus-art::after {
  content: '';
  position: absolute;
  left: 18px;
  right: 18px;
  bottom: -1px;
  height: 1px;
  background: var(--gold-2);
}
.corpus-art img {
  display: block;
  width: 100%;
  height: auto;
  aspect-ratio: 1 / 1;
  object-fit: cover;
  /* 线描图的白底同样是纸，multiply 之后只剩线 */
  mix-blend-mode: multiply;
  filter: sepia(0.04) saturate(0.9);
}

.corpus-text {
  min-width: 0;
}
.corpus-text .eyebrow {
  display: inline-block;
  margin-bottom: 18px;
}
.corpus-desc {
  max-width: 540px;
  margin-bottom: 28px;
  font-size: 14px;
  line-height: 2;
  color: var(--ink-3);
}
.corpus-list {
  list-style: none;
  max-width: 540px;
}
.corpus-list li {
  display: flex;
  gap: 20px;
  padding: 11px 0;
  border-top: 1px solid var(--line);
  font-size: 13px;
}
.corpus-list li:last-child {
  border-bottom: 1px solid var(--line);
}
.corpus-k {
  flex: none;
  width: 64px;
  font-family: var(--font-serif);
  letter-spacing: 0.14em;
  color: var(--ink);
}
.corpus-v {
  color: var(--ink-3);
  line-height: 1.8;
}

/* ================= 流程 ================= */

.flow {
  max-width: 1040px;
  margin: 0 auto;
  padding: 84px 24px 76px;
}

.section-title {
  margin-bottom: 48px;
  font-size: 26px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-align: center;
  color: var(--ink);
}
.section-title.left {
  margin-bottom: 26px;
  text-align: left;
  font-size: 27px;
  line-height: 1.5;
}
/* 标题下的一小截金线，居中/靠左分别处理 */
.section-title::after {
  content: '';
  display: block;
  width: 34px;
  height: 1px;
  margin: 16px auto 0;
  background: var(--gold);
}
.section-title.left::after {
  margin-left: 0;
}

.flow-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0;
}
/* 三栏之间用竖线分隔，像表格的栏线 */
.flow-card {
  position: relative;
  padding: 8px 30px;
  border-left: 1px solid var(--line);
}
.flow-card:first-child {
  border-left: 0;
  padding-left: 0;
}
.flow-card:last-child {
  padding-right: 0;
}
.flow-num {
  margin-bottom: 18px;
  font-family: var(--font-serif);
  font-size: 12px;
  letter-spacing: 0.2em;
  color: var(--gold);
}
.flow-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  margin-bottom: 20px;
  border: 1px solid var(--line);
  border-radius: 2px;
}
.flow-card h3 {
  margin-bottom: 12px;
  font-size: 17px;
  font-weight: 600;
  letter-spacing: 0.04em;
}
.flow-card p {
  font-size: 13.5px;
  line-height: 1.95;
  color: var(--ink-3);
}

/* ================= 能力 ================= */

.features {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 64px;
  align-items: center;
  max-width: 1040px;
  margin: 0 auto;
  padding: 24px 24px 100px;
}
.feat-text .eyebrow {
  display: inline-block;
  margin-bottom: 16px;
}

.feat-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 26px;
}
.feat-list li {
  display: flex;
  gap: 16px;
  align-items: flex-start;
}
.tick {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  margin-top: 3px;
  border: 1px solid var(--brand-3);
  border-radius: 50%;
  color: var(--brand);
}
.feat-list strong {
  display: block;
  margin-bottom: 6px;
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 600;
  letter-spacing: 0.03em;
  color: var(--ink);
}
.feat-list p {
  font-size: 13.5px;
  line-height: 1.9;
  color: var(--ink-3);
}

/* 小结预览卡：一张纸上的一张单子，所以给它一圈细线和一点抬高 */
.feat-preview {
  position: relative;
}
.preview-card {
  position: relative;
  padding: 26px 26px 22px;
  background: var(--card);
  border: 1px solid var(--line-2);
  border-radius: var(--radius);
  box-shadow: var(--shadow-2);
}
/* 左侧一条主色竖线，暗示这是份「正式的」文书 */
.preview-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 22px;
  bottom: 22px;
  width: 2px;
  background: var(--brand);
}

.preview-head {
  display: flex;
  align-items: center;
  gap: 9px;
  padding-bottom: 16px;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--line);
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--ink);
}
.preview-head .el-tag {
  margin-left: auto;
}

.preview-row {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  padding: 9px 0;
  font-size: 13px;
}
.preview-row .k {
  flex: none;
  width: 62px;
  font-size: 12px;
  letter-spacing: 0.14em;
  color: var(--muted);
}
.preview-row .v {
  color: var(--ink-2);
  line-height: 1.8;
}
.preview-row .chip {
  margin: 0 6px 6px 0;
}

.preview-sep {
  height: 1px;
  margin: 16px 0 14px;
  background: repeating-linear-gradient(90deg, var(--line-2) 0 4px, transparent 4px 8px);
}

.preview-disclaimer {
  font-size: 11.5px;
  line-height: 1.9;
  color: var(--muted);
}

/* ================= 收尾 ================= */

.tail {
  position: relative;
  padding: 104px 24px 110px;
  text-align: center;
  border-top: 1px solid var(--line);
  overflow: hidden;
}
/* 用同一张墨迹做底，压到几乎看不见，只留一点呼吸 */
.tail-art {
  position: absolute;
  inset: 0;
  background-image: url('/img/ink-branch.jpg');
  background-size: 900px;
  background-position: 50% 34%;
  background-repeat: no-repeat;
  opacity: 0.09;
  filter: grayscale(0.2);
  pointer-events: none;
}
.tail-inner {
  position: relative;
}
.tail h2 {
  margin-bottom: 14px;
  font-size: 30px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--ink);
}
.tail p {
  margin-bottom: 34px;
  font-size: 14px;
  color: var(--ink-3);
}

@media (max-width: 980px) {
  .hero-inner,
  .corpus-inner,
  .features {
    grid-template-columns: 1fr;
    gap: 40px;
  }
  .hero {
    padding: 64px 20px 64px;
  }
  .hero-title {
    font-size: 36px;
  }
  /* 单栏后图偏左会留一大片空白，居中摆更像册页 */
  .hero-art {
    max-width: 420px;
    margin: 0 auto;
  }
  .corpus {
    padding: 60px 20px 64px;
  }
  .corpus-art {
    max-width: 380px;
    margin: 0 auto;
    transform: none;
  }
  .flow {
    padding: 60px 20px 56px;
  }
  .flow-grid {
    grid-template-columns: 1fr;
    gap: 34px;
  }
  .flow-card {
    padding: 26px 0 0;
    border-left: 0;
    border-top: 1px solid var(--line);
  }
  .flow-card:first-child {
    padding-top: 0;
    border-top: 0;
  }
  .features {
    padding: 8px 20px 68px;
  }
  .section-title,
  .section-title.left {
    font-size: 23px;
  }
  .tail {
    padding: 72px 20px 80px;
  }
  .tail h2 {
    font-size: 25px;
  }
}

/* 窄屏：统计那条竖线换行后会落单，直接收掉 */
@media (max-width: 640px) {
  .hero-stats {
    gap: 10px 14px;
    max-width: 320px;
  }
  .hero-stats .sep {
    display: none;
  }
}
</style>
