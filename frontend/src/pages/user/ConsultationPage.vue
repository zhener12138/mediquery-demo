<template>
  <div class="consult-page">
    <div class="consult-wrap">
      <!-- ============ 左侧：会话列表 ============ -->
      <aside class="side">
        <div class="side-head">
          <span class="side-title">我的问诊</span>
          <el-button link type="primary" size="small" @click="newConsultation">
            <el-icon :size="13"><Plus /></el-icon>
            新建
          </el-button>
        </div>

        <div class="side-list" v-loading="listLoading">
          <div
            v-for="c in consultations"
            :key="c.id"
            :class="['side-item', { active: c.id === current?.id }]"
            @click="openConsultation(c.id)"
          >
            <div class="item-top">
              <span class="item-title">{{ c.chiefComplaint || '（未填写主诉）' }}</span>
              <span v-if="c.severity === 2" class="item-alert">
                <el-icon :size="11"><WarningFilled /></el-icon>
              </span>
            </div>
            <div class="item-meta">
              <span :class="['dot', statusDotClass(c.status)]"></span>
              <span class="item-status">{{ c.statusText }}</span>
              <span class="item-time">{{ formatTime(c.createTime) }}</span>
            </div>
          </div>

          <div v-if="!listLoading && consultations.length === 0" class="side-empty">
            <p>还没有问诊记录</p>
            <p class="hint">点上方「新建」开始第一次</p>
          </div>
        </div>
      </aside>

      <!-- ============ 右侧主区 ============ -->
      <main class="main">
        <!-- ---------- 欢迎态：描述症状，开启一次问诊 ---------- -->
        <div v-if="!current" class="welcome">
          <div class="welcome-inner">
            <div class="welcome-mark">
              <el-icon :size="26"><ChatDotRound /></el-icon>
            </div>
            <h1 class="welcome-title">哪里不舒服？</h1>
            <p class="welcome-sub">
              用大白话说就行，不用组织语言。说清楚什么时候开始的、什么感觉、有没有别的症状，
              它会接着往下问。
            </p>

            <div class="composer">
              <el-input
                ref="starterRef"
                v-model="starter"
                type="textarea"
                :autosize="{ minRows: 3, maxRows: 7 }"
                maxlength="500"
                show-word-limit
                resize="none"
                placeholder="例如：咳嗽三天了，晚上躺下更厉害，有黄痰，不发烧"
                @keydown.enter.exact.prevent="startConsultation"
              />
              <div class="composer-foot">
                <span class="foot-hint">Enter 发送 · Shift + Enter 换行</span>
                <el-button
                  type="primary"
                  :loading="creating"
                  :disabled="!starter.trim() || creating"
                  @click="startConsultation"
                >开始问诊</el-button>
              </div>
            </div>

            <div class="samples">
              <span class="samples-label">不知道怎么开口？试试：</span>
              <button
                v-for="s in samples"
                :key="s"
                class="sample-chip"
                @click="starter = s; focusStarter()"
              >{{ s }}</button>
            </div>
          </div>
        </div>

        <!-- ---------- 对话态 ---------- -->
        <template v-else>
          <header class="chat-header">
            <div class="head-left">
              <div class="head-mark">
                <el-icon :size="18"><FirstAidKit /></el-icon>
              </div>
              <div class="head-text">
                <h2>在线问诊</h2>
                <span class="subtitle">{{ current.chiefComplaint || '（未填写主诉）' }}</span>
              </div>
            </div>
            <div class="head-right">
              <el-button
                size="small"
                text
                :type="showIntake ? 'primary' : ''"
                @click="showIntake = !showIntake"
              ><el-icon><Tickets /></el-icon>问诊信息</el-button>
              <el-tag :type="statusTagType(current.status)" size="small" effect="light" round>
                {{ current.statusText }}
              </el-tag>
              <template v-if="isActive">
                <el-button size="small" :loading="cancelling" @click="cancel">取消</el-button>
                <el-button type="primary" size="small" :loading="completing" @click="complete">
                  完结并生成小结
                </el-button>
              </template>
              <el-button
                v-if="isTerminal"
                size="small"
                type="danger"
                plain
                :loading="deleting"
                @click="remove"
              >删除</el-button>
            </div>
          </header>

          <!-- 问诊信息卡（1.1 结构化采集）：可折叠，填了帮 AI 少问几轮，不填也不拦着开单 -->
          <section v-if="showIntake" class="intake-card">
            <div class="intake-row">
              <label>起病方式</label>
              <el-radio-group v-model="intakeForm.onsetType" size="small">
                <el-radio-button value="sudden">突然发作</el-radio-button>
                <el-radio-button value="gradual">逐渐加重</el-radio-button>
                <el-radio-button :value="''">没注意</el-radio-button>
              </el-radio-group>
            </div>
            <div class="intake-row">
              <label>持续多久</label>
              <el-input v-model="intakeForm.durationDesc" size="small" maxlength="100"
                placeholder="如：三天 / 从上周开始（可不填）" style="max-width:260px" />
            </div>
            <div class="intake-row">
              <label>有多难受（0-10）</label>
              <el-slider v-model="intakeForm.severityScale" :min="0" :max="10" show-input
                :show-input-controls="false" input-size="small" style="max-width:300px" />
            </div>
            <div class="intake-row">
              <label>过敏 / 慢性病 / 长期用药</label>
              <div class="intake-flags">
                <el-tag
                  v-for="(f, fi) in intakeForm.historyFlags"
                  :key="fi"
                  closable
                  size="small"
                  @close="intakeForm.historyFlags.splice(fi, 1)"
                >{{ f }}</el-tag>
                <el-input
                  v-model="historyInput"
                  size="small"
                  style="width:200px"
                  placeholder="如：青霉素过敏，回车添加"
                  @keydown.enter.prevent="addHistoryFlag"
                />
              </div>
            </div>
            <div class="intake-foot">
              <el-button size="small" type="primary" :loading="intakeSaving" @click="saveIntake">保存</el-button>
              <span class="intake-hint">填了 AI 就不会重复问；一个字不填也完全没问题</span>
            </div>
          </section>


          <!-- 实时分诊横幅：本轮消息里检测到危险信号，先于 AI 回复出现 -->
          <transition name="slide">
            <div
              v-if="liveTriage && liveTriage.severity >= 1"
              :class="['triage-banner', liveTriage.severity === 2 ? 'urgent' : 'watch']"
            >
              <el-icon :size="18" class="triage-icon">
                <WarningFilled v-if="liveTriage.severity === 2" />
                <InfoFilled v-else />
              </el-icon>
              <div class="triage-body">
                <strong>{{ liveTriage.severity === 2 ? '这可能不是能等的事' : '建议近期去医院看一下' }}</strong>
                <p>{{ liveTriage.advice }}</p>
                <p v-if="liveTriage.flags.length" class="triage-flags">
                  检测到：{{ liveTriage.flags.join('、') }}
                </p>
                <p v-if="liveTriage.departments.length" class="triage-flags">
                  可以先挂：{{ liveTriage.departments.join(' / ') }}
                </p>
              </div>
            </div>
          </transition>

          <!-- 消息区 -->
          <div class="chat-messages" ref="msgContainer">
            <div v-for="(m, i) in messages" :key="i" :class="['message', m.role]">
              <div class="msg-avatar">
                <el-avatar v-if="m.role === 'user'" :size="30" class="user-avatar">
                  {{ userInitial }}
                </el-avatar>
                <div v-else class="bot-avatar">
                  <el-icon :size="15"><FirstAidKit /></el-icon>
                </div>
              </div>
              <div class="msg-col">
                <div :class="['msg-content', { 'msg-error': m.isError }]">{{ m.content }}</div>
                <!-- 来源标注：让用户知道这句话有知识库出处，而不是一段无法核实的黑盒回答 -->
                <p v-if="m.sources?.length" class="msg-sources">参考了：{{ m.sources.join('、') }}</p>
                <el-button
                  v-if="m.isError && m.retryable"
                  link
                  type="primary"
                  size="small"
                  class="msg-retry"
                  @click="retry"
                >重试</el-button>
              </div>
            </div>

            <div v-if="typing" class="message assistant">
              <div class="msg-avatar">
                <div class="bot-avatar"><el-icon :size="15"><FirstAidKit /></el-icon></div>
              </div>
              <div class="msg-content typing"><span></span><span></span><span></span></div>
            </div>
          </div>

          <!-- 小结区（终态） -->
          <section v-if="isTerminal" class="summary">
            <div class="summary-head">
              <div class="summary-title">
                <el-icon :size="16"><Document /></el-icon>
                <h3>问诊小结</h3>
                <el-tag size="small" :type="summaryTagType" effect="plain" round>
                  {{ current.summaryStatusText }}
                </el-tag>
              </div>
              <div class="summary-actions">
                <el-button
                  v-if="current.summaryStatus === 2"
                  link
                  type="primary"
                  size="small"
                  @click="copySummary"
                ><el-icon><CopyDocument /></el-icon>复制</el-button>
                <el-button
                  v-if="current.summaryStatus === 2"
                  link
                  type="primary"
                  size="small"
                  @click="downloadSummary"
                ><el-icon><Download /></el-icon>下载</el-button>
                <el-button
                  v-if="canRetrySummary"
                  link
                  type="primary"
                  size="small"
                  :loading="retrying"
                  @click="retrySummary"
                >重新生成</el-button>
              </div>
            </div>

            <!-- 生成中 -->
            <div v-if="current.summaryStatus === 1" class="summary-loading">
              <el-icon class="is-loading" :size="15"><Loading /></el-icon>
              <span>正在整理这次问诊，通常十几秒</span>
            </div>

            <!-- 失败 -->
            <el-alert
              v-else-if="current.summaryStatus === 3"
              type="warning"
              :closable="false"
              show-icon
              title="小结生成失败"
              description="对话记录已经保存，不影响回看。可以点「重新生成」再试一次。"
            />

            <!-- 成功 -->
            <template v-else-if="current.summary">
              <!-- 高危结论 -->
              <div
                v-if="current.summary.severity === 2"
                class="summary-danger"
              >
                <el-icon :size="16"><WarningFilled /></el-icon>
                <div>
                  <strong>建议尽快就医</strong>
                  <p v-if="current.summary.severityReason">{{ current.summary.severityReason }}</p>
                </div>
              </div>

              <!-- 主诉 + 病程 -->
              <div class="sum-block">
                <div class="sum-label">主诉</div>
                <div class="sum-value big">{{ current.summary.chiefComplaint }}</div>
                <div v-if="current.summary.duration" class="sum-duration">
                  <el-icon :size="12"><Clock /></el-icon>
                  病程约 {{ current.summary.duration }}
                </div>
              </div>

              <!-- 症状标签 -->
              <div v-if="current.summary.symptoms?.length" class="sum-block">
                <div class="sum-label">你提到的症状</div>
                <div class="chips">
                  <el-tag
                    v-for="s in current.summary.symptoms"
                    :key="s"
                    size="small"
                    class="chip"
                    effect="plain"
                  >{{ s }}</el-tag>
                </div>
              </div>

              <!-- 可能方向 -->
              <div class="sum-block">
                <div class="sum-label">可能的方向</div>
                <div v-if="current.summary.possibleDirections?.length" class="chips">
                  <el-tag
                    v-for="d in current.summary.possibleDirections"
                    :key="d"
                    size="small"
                    class="chip"
                    type="primary"
                    effect="light"
                  >{{ d }}</el-tag>
                </div>
                <span v-else class="muted">这次对话里的信息还不足以给出方向判断</span>
              </div>

              <!-- 建议科室 -->
              <div class="sum-block">
                <div class="sum-label">建议科室</div>
                <div v-if="current.summary.suggestedDepartments?.length">
                  <div class="chips">
                    <el-tag
                      v-for="d in current.summary.suggestedDepartments"
                      :key="d"
                      size="small"
                      class="chip"
                      type="info"
                      effect="plain"
                    >{{ d }}</el-tag>
                  </div>
                  <p v-if="current.summary.departmentReason" class="sum-reason">
                    {{ current.summary.departmentReason }}
                  </p>
                </div>
                <span v-else class="muted">—</span>
              </div>

              <!-- 居家护理 -->
              <div v-if="current.summary.careAdvice?.length" class="sum-block">
                <div class="sum-label">这几天可以这样做</div>
                <ul class="care-list">
                  <li v-for="(c, i) in current.summary.careAdvice" :key="i">{{ c }}</li>
                </ul>
              </div>

              <!-- 用药提示 -->
              <div v-if="current.summary.medicationHints?.length" class="sum-block">
                <div class="sum-label">用药提示</div>
                <ul class="care-list warn">
                  <li v-for="(h, i) in current.summary.medicationHints" :key="i">{{ h }}</li>
                </ul>
              </div>

              <!-- 危险信号 -->
              <div v-if="current.summary.redFlags?.length" class="sum-block">
                <div class="sum-label">出现这些情况请立即就医</div>
                <div class="chips">
                  <el-tag
                    v-for="r in current.summary.redFlags"
                    :key="r"
                    size="small"
                    class="chip"
                    type="danger"
                    effect="light"
                  >{{ r }}</el-tag>
                </div>
              </div>

              <!-- 严重程度 -->
              <div class="sum-block">
                <div class="sum-label">严重程度</div>
                <el-tag size="small" :type="severityTagType(current.summary.severity)" effect="light">
                  {{ severityText(current.summary.severity) }}
                </el-tag>
                <span v-if="current.summary.severityReason" class="sum-reason inline">
                  {{ current.summary.severityReason }}
                </span>
              </div>

              <p class="disclaimer">{{ current.summary.disclaimer }}</p>
            </template>
          </section>

          <!-- 输入区 -->
          <div class="chat-input">
            <el-input
              v-model="input"
              type="textarea"
              :autosize="{ minRows: 1, maxRows: 5 }"
              resize="none"
              :placeholder="isActive ? '继续说，或者补充刚才没提到的…' : '这次问诊已经结束'"
              :disabled="!isActive || typing"
              maxlength="500"
              @keydown.enter.exact.prevent="send"
            />
            <div class="input-foot">
              <span class="foot-hint">
                {{ isActive ? 'Enter 发送 · Shift + Enter 换行' : '已结束的问诊无法继续发消息' }}
              </span>
              <el-button
                type="primary"
                :disabled="!isActive || typing || !input.trim()"
                :loading="typing"
                @click="send"
              >发送</el-button>
            </div>
            <!-- 问诊全程常驻。小结里的那条只在终结后出现，而「这不能替代医生」
                 这句话恰恰在用户正拿它当医生用的时候最该被看到。 -->
            <p class="chat-disclaimer">
              AI 不能诊断疾病，也不能开药。它的作用是帮你把症状理清楚、判断该挂哪个科。紧急情况请直接拨打 120。
            </p>
          </div>
        </template>
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  FirstAidKit,
  ChatDotRound,
  Document,
  Loading,
  Plus,
  WarningFilled,
  InfoFilled,
  Clock,
  CopyDocument,
  Download,
  Tickets,
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import api from '@/api'

/**
 * 在线问诊页。
 *
 * <p>这一页围绕「一张问诊单」而不是「一段对话」：单子有状态（进行中 / 已完成 /
 * 已取消 / 超时），有小结，终态之后不能再说话。
 *
 * <h3>两个横幅，两个时机</h3>
 *
 * <p>高危提示有两个来源，故意分开：
 * <ul>
 *   <li>{@code liveTriage} —— 来自 SSE 的 start 事件，是后端规则引擎对**本轮这句话**
 *       的判断。它先于 AI 的第一个字到达，所以用户不用等模型想完才知道要叫救护车。</li>
 *   <li>{@code summary.severity} —— 问诊完结后由模型回顾整段对话给出的总结论。
 *       它是回顾性的，比即时判断更全面，但来得晚。</li>
 * </ul>
 * 两者都可能为 2。实时那条更重要，因为它更快。
 */

interface SummaryVO {
  chiefComplaint: string
  symptoms?: string[]
  duration?: string
  possibleDirections: string[]
  suggestedDepartments: string[]
  departmentReason?: string
  medicationHints: string[]
  careAdvice?: string[]
  severity: number
  severityReason: string
  redFlags: string[]
  disclaimer: string
}

interface ConsultationVO {
  id: number
  sessionId: string
  chiefComplaint: string
  status: number
  statusText: string
  severity: number
  severityText: string
  summaryStatus: number
  summaryStatusText: string
  summary?: SummaryVO | null
  conclusion?: string | null
  lastActiveAt: string
  closedAt?: string | null
  createTime: string
  /* 问诊信息卡（1.1），全部可空 */
  durationDesc?: string | null
  severityScale?: number | null
  historyFlags?: string[] | null
  onsetType?: string | null
}

interface Msg {
  role: 'user' | 'assistant'
  content: string
  isError?: boolean
  retryable?: boolean
  /** 本条回答参考的知识库条目名（SSE start 事件带出），空/缺省就不显示来源行 */
  sources?: string[]
}

/** 后端 TriageResult 的即时投影 */
interface LiveTriage {
  severity: number
  flags: string[]
  departments: string[]
  advice: string
}

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const consultations = ref<ConsultationVO[]>([])
const current = ref<ConsultationVO | null>(null)
const messages = ref<Msg[]>([])
const input = ref('')
const starter = ref('')
const typing = ref(false)
const msgContainer = ref<HTMLElement>()
const starterRef = ref<any>()

/** 本轮消息的即时分诊结果；切换问诊单时清空 */
const liveTriage = ref<LiveTriage | null>(null)

const listLoading = ref(false)
const creating = ref(false)
const completing = ref(false)
const cancelling = ref(false)
const deleting = ref(false)
const retrying = ref(false)

const lastUserMsg = ref('')
let pollTimer: number | undefined

const samples = [
  '咳嗽三天，晚上躺下更厉害，有黄痰',
  '从昨天开始拉肚子，一天五六次',
  '右边太阳穴一跳一跳地疼，睡不好',
]

const isActive = computed(() => current.value?.status === 0)
const isTerminal = computed(() => !!current.value && current.value.status !== 0)
/** 只有生成失败才能重试。已生成是终态——医疗记录不该被反复覆盖。 */
const canRetrySummary = computed(() => current.value?.summaryStatus === 3)
const userInitial = computed(
  () => (auth.userInfo?.realName || auth.userInfo?.username || '我').charAt(0)
)

const statusTagType = (s: number) =>
  s === 0 ? 'warning' : s === 1 ? 'success' : s === 3 ? 'info' : 'danger'
const statusDotClass = (s: number) =>
  s === 0 ? 'warn' : s === 1 ? 'ok' : s === 3 ? 'idle' : 'off'

const summaryTagType = computed(() => {
  const s = current.value?.summaryStatus
  return s === 2 ? 'success' : s === 3 ? 'danger' : 'info'
})

const severityTagType = (s: number) => (s === 2 ? 'danger' : s === 1 ? 'warning' : 'info')
const severityText = (s: number) =>
  s === 2 ? '高 · 建议尽快就医' : s === 1 ? '中 · 建议近期就诊' : '低 · 可先观察'

function formatTime(t?: string | null) {
  if (!t) return ''
  // 后端返回的是 LocalDateTime 的 ISO 串，直接截到分钟就够用，
  // 不做 dayjs 那种相对时间——列表里「3分钟前」反而不好扫
  return t.replace('T', ' ').slice(0, 16)
}

function scrollBottom() {
  nextTick(() => {
    if (msgContainer.value) msgContainer.value.scrollTop = msgContainer.value.scrollHeight
  })
}

function focusStarter() {
  nextTick(() => starterRef.value?.focus?.())
}

function stopPolling() {
  if (pollTimer !== undefined) {
    window.clearInterval(pollTimer)
    pollTimer = undefined
  }
}

/** 小结生成中时轮询详情。只在小结没落定时跑，落定立刻停。 */
function startPolling() {
  if (pollTimer !== undefined) return
  pollTimer = window.setInterval(async () => {
    if (!current.value || current.value.summaryStatus !== 1) {
      stopPolling()
      return
    }
    await loadDetail(current.value.id, false)
  }, 2000)
}

async function loadList() {
  listLoading.value = true
  try {
    const res: any = await api.get('/consultations', { params: { page: 1, size: 30 } })
    consultations.value = res.data?.records || []
  } finally {
    listLoading.value = false
  }
}

async function loadDetail(id: number, withMessages = true) {
  const res: any = await api.get(`/consultations/${id}`)
  current.value = res.data
  syncIntakeForm()
  if (current.value?.summaryStatus === 1) startPolling()
  else stopPolling()

  if (withMessages) {
    const h: any = await api.get(`/consultations/${id}/messages`)
    messages.value = (h.data || []).map((m: any) => ({
      role: m.role === 'user' ? 'user' : 'assistant',
      content: m.content,
    }))
    // 对话为空时给一句开场白，否则页面上什么都没有，用户不知道该干什么
    if (messages.value.length === 0 && current.value?.status === 0) {
      messages.value.push({
        role: 'assistant',
        content:
          '你好，我是 AI 问诊助手。说说哪里不舒服——什么时候开始的、什么感觉、有没有别的症状，都可以讲。',
      })
    }
    scrollBottom()
  }
}

async function openConsultation(id: number) {
  if (current.value?.id === id) return
  stopPolling()
  typing.value = false
  liveTriage.value = null
  await loadDetail(id)
}

/** 切到欢迎态，不立刻建单——用户得先写下主诉 */
function newConsultation() {
  stopPolling()
  typing.value = false
  current.value = null
  messages.value = []
  liveTriage.value = null
  starter.value = ''
  router.replace({ query: {} })
  focusStarter()
}

/** 从欢迎态真正建单，并把主诉当作第一条消息发出去 */
async function startConsultation() {
  const complaint = starter.value.trim()
  if (!complaint || creating.value) return
  creating.value = true
  try {
    const res: any = await api.post('/consultations', { chiefComplaint: complaint })
    starter.value = ''
    await loadList()
    await loadDetail(res.data.id)
    router.replace({ query: { id: res.data.id } })
    // 主诉已经写好了，别让用户再说一遍
    input.value = complaint
    await send()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.message || '发起问诊失败，请稍后再试')
  } finally {
    creating.value = false
  }
}

async function send() {
  if (!isActive.value || !input.value.trim() || typing.value || !current.value) return
  const userMsg = input.value.trim()
  lastUserMsg.value = userMsg
  messages.value.push({ role: 'user', content: userMsg })
  input.value = ''
  scrollBottom()
  typing.value = true

  let aiIdx = -1
  let streamDone = false
  // start 事件里的检索命中条目名，等第一个 chunk 建 AI 消息时挂上去
  let pendingSources: string[] | undefined

  try {
    // 用 fetch 而不是 axios：axios 会把整个响应当成字符串缓冲，
    // 拿不到「数据边到边读」的流式效果
    const resp = await fetch(`/api/v1/consultations/${current.value.id}/messages/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${auth.token}`,
      },
      body: JSON.stringify({ content: userMsg }),
    })

    if (!resp.ok || !resp.body) {
      // 409/403/404 这类在 SSE 开始前就返回了，能拿到真实状态码和消息
      let msg = '发送失败，请稍后重试'
      try {
        const err = await resp.json()
        msg = err?.message || msg
      } catch {
        /* 响应不是 JSON 就用默认文案 */
      }
      typing.value = false
      messages.value.push({
        role: 'assistant',
        content: msg,
        isError: true,
        retryable: resp.status !== 409,
      })
      return
    }

    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) {
        streamDone = true
        break
      }
      buffer += decoder.decode(value, { stream: true })
      // SSE 用 \n\n 分隔事件块；这里按行切更宽容，data: 行逐条处理
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        if (!line.startsWith('data:')) continue
        const raw = line.slice(5).trim()
        if (!raw) continue
        let data: any
        try {
          data = JSON.parse(raw)
        } catch {
          continue // 半截 JSON 或非 JSON 内容，跳过而不是整条流崩掉
        }

        // 第一帧：规则引擎的即时分诊，先于 AI 的第一个字
        if (data.type === 'start') {
          applyTriage(data)
          // 检索命中的知识库条目名也在这帧里；AI 消息要等第一个 chunk 才建，
          // 先暂存，建消息时挂上去
          pendingSources = Array.isArray(data.sources) && data.sources.length ? data.sources : undefined
          continue
        }

        if (data.type === 'error') {
          typing.value = false
          messages.value.push({
            role: 'assistant',
            content: data.message || 'AI 助手暂时无法回答，请稍后重试。',
            isError: true,
            retryable: data.retryable === true,
          })
          aiIdx = messages.value.length - 1
          continue
        }

        if (data.chunk) {
          if (aiIdx === -1) {
            typing.value = false
            messages.value.push({ role: 'assistant', content: data.chunk, sources: pendingSources })
            pendingSources = undefined
            aiIdx = messages.value.length - 1
          } else {
            messages.value[aiIdx].content += data.chunk
          }
          scrollBottom()
        }
      }
    }
  } catch {
    if (aiIdx === -1) {
      messages.value.push({
        role: 'assistant',
        content: '网络中断，这条消息可能没发出去。',
        isError: true,
        retryable: true,
      })
    }
  } finally {
    typing.value = false
    if (aiIdx === -1 && streamDone) {
      messages.value.push({
        role: 'assistant',
        content: 'AI 助手没有返回内容，请重试。',
        isError: true,
        retryable: true,
      })
    }
    scrollBottom()
  }
}

/**
 * 把 start 帧里的分诊信息落到横幅上。
 *
 * <p>只保留「本轮」这一条：它描述的是刚发出去的这句话，不是整次问诊。
 * 用户补充了新信息说「其实我还好」，下一次 start 会把横幅换掉或清掉。
 */
function applyTriage(data: any) {
  const sev = typeof data.triageSeverity === 'number' ? data.triageSeverity : 0
  if (sev <= 0) {
    liveTriage.value = null
    return
  }
  liveTriage.value = {
    severity: sev,
    flags: Array.isArray(data.redFlags) ? data.redFlags : [],
    departments: Array.isArray(data.suggestDept) ? data.suggestDept : [],
    advice: typeof data.advice === 'string' ? data.advice : '',
  }
}

function retry() {
  if (!lastUserMsg.value || typing.value) return
  const idx = messages.value.findIndex(m => m.isError)
  if (idx !== -1) messages.value.splice(idx, 1)
  const lastUserIdx = messages.value.map(m => m.role).lastIndexOf('user')
  if (lastUserIdx !== -1) messages.value.splice(lastUserIdx, 1)
  input.value = lastUserMsg.value
  send()
}

async function complete() {
  if (!current.value) return
  try {
    await ElMessageBox.confirm(
      '完结后不能再发消息，AI 会根据整段对话生成一份小结。确定完结？',
      '完结问诊',
      { confirmButtonText: '完结', cancelButtonText: '再想想' }
    )
  } catch {
    return
  }
  completing.value = true
  try {
    await api.put(`/consultations/${current.value.id}/complete`)
    liveTriage.value = null
    await loadDetail(current.value.id, false)
    await loadList()
    ElMessage.success('已完结，正在生成小结')
  } finally {
    completing.value = false
  }
}

async function cancel() {
  if (!current.value) return
  try {
    await ElMessageBox.confirm(
      '取消后不会再生成小结，对话记录仍会保留。确定取消？',
      '取消问诊',
      { confirmButtonText: '取消问诊', cancelButtonText: '返回', type: 'warning' }
    )
  } catch {
    return
  }
  cancelling.value = true
  try {
    await api.put(`/consultations/${current.value.id}/cancel`)
    liveTriage.value = null
    await loadDetail(current.value.id, false)
    await loadList()
    ElMessage.success('已取消')
  } finally {
    cancelling.value = false
  }
}

async function remove() {
  if (!current.value) return
  try {
    await ElMessageBox.confirm('删除后这条问诊记录不可恢复，确定删除？', '删除问诊', {
      confirmButtonText: '删除',
      cancelButtonText: '返回',
      type: 'warning',
    })
  } catch {
    return
  }
  deleting.value = true
  try {
    await api.delete(`/consultations/${current.value.id}`)
    stopPolling()
    current.value = null
    messages.value = []
    liveTriage.value = null
    router.replace({ query: {} })
    await loadList()
    ElMessage.success('已删除')
  } finally {
    deleting.value = false
  }
}

async function retrySummary() {
  if (!current.value) return
  retrying.value = true
  try {
    await api.put(`/consultations/${current.value.id}/summary/retry`)
    await loadDetail(current.value.id, false)
    ElMessage.success('已重新提交，稍等片刻')
  } finally {
    retrying.value = false
  }
}

// ─────────────── 1.1 问诊信息卡 ───────────────

const showIntake = ref(false)
const intakeSaving = ref(false)
const historyInput = ref('')
interface IntakeForm {
  durationDesc: string
  severityScale: number | null
  historyFlags: string[]
  onsetType: string
}
const intakeForm = ref<IntakeForm>({ durationDesc: '', severityScale: null, historyFlags: [], onsetType: '' })

/** 从当前单子回填表单；没开过卡片的单子全是空槽位。 */
function syncIntakeForm() {
  const c = current.value
  if (!c) return
  intakeForm.value = {
    durationDesc: c.durationDesc ?? '',
    severityScale: c.severityScale ?? null,
    historyFlags: c.historyFlags ? [...c.historyFlags] : [],
    onsetType: c.onsetType ?? '',
  }
}

function addHistoryFlag() {
  const v = historyInput.value.trim()
  if (!v) return
  if (intakeForm.value.historyFlags.length >= 10) {
    ElMessage.warning('最多 10 条')
    return
  }
  if (!intakeForm.value.historyFlags.includes(v)) {
    intakeForm.value.historyFlags.push(v)
  }
  historyInput.value = ''
}

async function saveIntake() {
  if (!current.value) return
  intakeSaving.value = true
  try {
    const f = intakeForm.value
    const { data } = await api.put(`/consultations/${current.value.id}/intake`, {
      durationDesc: f.durationDesc.trim() || null,
      severityScale: f.severityScale,
      historyFlags: f.historyFlags,
      onsetType: f.onsetType || null,
    })
    // 后端返回的是整张 VO；只把卡上那几个字段刷回 current，别把正在流式输出的对话状态顶掉
    const vo = data.data
    current.value.durationDesc = vo.durationDesc
    current.value.severityScale = vo.severityScale
    current.value.historyFlags = vo.historyFlags
    current.value.onsetType = vo.onsetType
    ElMessage.success('已保存，接下来的对话会用到这些信息')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.message || '保存失败')
  } finally {
    intakeSaving.value = false
  }
}

// ─────────────── 1.2 小结导出 ───────────────

/** 小结的 Markdown 文本。没有后端 summary.md 之前，前端自己拼一份等价的。 */
function summaryToMarkdown(): string {
  const c = current.value
  if (!c?.summary) return ''
  const s = c.summary
  const lines: string[] = []
  lines.push('# 问诊小结', '')
  const sevText = s.severity === 2 ? '高度：建议立即就医' : s.severity === 1 ? '中度：建议近期就医' : '轻微：可先自行观察'
  lines.push(`- 状态：${sevText}`, '')
  lines.push('## 主诉', '', s.chiefComplaint || '（未填写）' + (s.duration ? `（病程：${s.duration}）` : ''), '')
  const section = (title: string, items?: string[]) => {
    if (!items?.length) return
    lines.push(`## ${title}`, '', ...items.map((x) => `- ${x}`), '')
  }
  section('症状', s.symptoms)
  section('可能的方向', s.possibleDirections)
  if (s.suggestedDepartments?.length) {
    lines.push('## 建议科室', '', ...s.suggestedDepartments.map((x) => `- ${x}`), '')
    if (s.departmentReason) lines.push(`分科理由：${s.departmentReason}`, '')
  }
  section('用药提示', s.medicationHints)
  section('生活建议', s.careAdvice)
  section('需要警惕的危险信号', s.redFlags)
  if (s.severityReason) lines.push('## 严重度说明', '', `${sevText}：${s.severityReason}`, '')
  lines.push('---', '', `> ${s.disclaimer}`, '')
  return lines.join('\n')
}

async function copySummary() {
  const md = summaryToMarkdown()
  if (!md) return
  try {
    await navigator.clipboard.writeText(md)
    ElMessage.success('已复制，可以直接粘贴给医生或存档')
  } catch {
    ElMessage.error('复制失败，浏览器可能不允许访问剪贴板')
  }
}

function downloadSummary() {
  const md = summaryToMarkdown()
  if (!md) return
  const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `mediquery-summary-${current.value?.id ?? 'export'}.md`
  a.click()
  URL.revokeObjectURL(url)
}


onMounted(async () => {
  await loadList()

  const qid = Number(route.query.id)
  if (qid && consultations.value.some(c => c.id === qid)) {
    await openConsultation(qid)
    return
  }
  // 从首页「开始问诊」进来时带着 new=1，直接给输入框而不是翻出上一次的旧单子
  if (route.query.new) {
    focusStarter()
    return
  }
  if (consultations.value.length > 0) {
    await openConsultation(consultations.value[0].id)
  } else {
    focusStarter()
  }
})

onUnmounted(stopPolling)
</script>

<style scoped>
/* 问诊室：一张病历夹。左右两栏都是纸，靠细线分栏，不堆阴影。 */
.consult-page {
  padding: 18px;
  max-width: 1280px;
  margin: 0 auto;
}
.consult-wrap {
  display: flex;
  gap: 16px;
  height: calc(100vh - 178px);
  min-height: 540px;
}

/* ================= 左侧：问诊记录 ================= */
.side {
  width: 248px;
  flex-shrink: 0;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.side-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-bottom: 1px solid var(--line);
}
.side-title {
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.14em;
  color: var(--ink-2);
}
.side-list { flex: 1; overflow-y: auto; }

.side-item {
  padding: 12px 16px;
  border-bottom: 1px solid var(--line);
  border-left: 2px solid transparent;
  cursor: pointer;
  transition: background 0.15s, border-left-color 0.15s;
}
.side-item:hover { background: var(--paper-2); }
.side-item.active {
  background: var(--brand-wash);
  border-left-color: var(--brand);
}
.item-top { display: flex; align-items: center; gap: 6px; margin-bottom: 7px; }
.item-title {
  flex: 1;
  font-size: 13px;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.item-alert { color: var(--danger); display: flex; }
.item-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--muted);
}
.item-status { color: var(--ink-3); }
.item-time { margin-left: auto; }
.dot { width: 5px; height: 5px; border-radius: 50%; flex-shrink: 0; }
.dot.warn { background: var(--warn); }
.dot.ok { background: var(--ok); }
.dot.idle { background: var(--muted); }
.dot.off { background: var(--danger); }

.side-empty {
  padding: 40px 16px;
  text-align: center;
  font-size: 13px;
  color: var(--ink-3);
}
.side-empty .hint { font-size: 12px; color: var(--muted); margin-top: 6px; }

/* ================= 右侧：对话 ================= */
.main {
  flex: 1;
  min-width: 0;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* ---------- 欢迎态 ---------- */
.welcome {
  position: relative;
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 32px 24px;
  overflow-y: auto;
  background-image: radial-gradient(
    60% 45% at 50% 0%,
    rgba(31, 67, 56, 0.05) 0%,
    rgba(31, 67, 56, 0) 100%
  );
}
/* 右上角一角淡墨，别处别加，免得抢眼 */
.welcome::before {
  content: '';
  position: absolute;
  top: -60px;
  right: -70px;
  width: 340px;
  height: 340px;
  background: url('/img/ink-branch.jpg') center / cover no-repeat;
  opacity: 0.28;
  -webkit-mask-image: radial-gradient(closest-side, #000 0%, rgba(0, 0, 0, 0.3) 50%, rgba(0, 0, 0, 0) 80%);
  mask-image: radial-gradient(closest-side, #000 0%, rgba(0, 0, 0, 0.3) 50%, rgba(0, 0, 0, 0) 80%);
  pointer-events: none;
}
.welcome-inner { width: 100%; max-width: 620px; }
/* 方印：和页头 logo 同一套语言 */
.welcome-mark {
  width: 46px;
  height: 46px;
  border-radius: 2px;
  background: var(--brand);
  color: var(--paper-2);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 3px 3px 0 -1px var(--gold-2);
  margin-bottom: 24px;
}
.welcome-title {
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--ink);
  margin-bottom: 14px;
}
.welcome-sub {
  font-size: 14px;
  line-height: 1.95;
  color: var(--ink-3);
  margin-bottom: 28px;
}

.composer {
  border: 1px solid var(--line-2);
  border-radius: var(--radius);
  padding: 4px 4px 0;
  background: var(--card-2);
  transition: border-color 0.2s, box-shadow 0.2s;
}
.composer:focus-within {
  border-color: var(--brand-3);
  box-shadow: 0 0 0 3px var(--brand-wash);
}
.composer :deep(.el-textarea__inner) {
  border: none;
  box-shadow: none;
  background: transparent;
  padding: 12px 14px;
  font-size: 14px;
  line-height: 1.75;
  color: var(--ink);
}
.composer-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 10px 8px 14px;
  border-top: 1px solid var(--line);
}
.foot-hint { font-size: 11px; color: var(--muted); }

.samples { margin-top: 24px; }
.samples-label {
  display: block;
  font-size: 12px;
  letter-spacing: 0.1em;
  color: var(--muted);
  margin-bottom: 10px;
}
.sample-chip {
  display: inline-block;
  margin: 0 8px 8px 0;
  padding: 7px 13px;
  font-family: inherit;
  font-size: 12.5px;
  color: var(--ink-2);
  background: var(--paper-2);
  border: 1px solid var(--line);
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.18s;
}
.sample-chip:hover {
  color: var(--brand);
  border-color: var(--brand-3);
  background: var(--brand-wash);
}

/* ---------- 对话头部 ---------- */
.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 18px;
  border-bottom: 1px solid var(--line);
  flex-shrink: 0;
}
.head-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
.head-mark {
  width: 32px;
  height: 32px;
  border-radius: 2px;
  flex-shrink: 0;
  background: var(--brand-wash);
  color: var(--brand);
  display: flex;
  align-items: center;
  justify-content: center;
}
.head-text { min-width: 0; }
.head-text h2 {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--ink);
  /* 窄屏时 flex 会把标题压成一列竖字，必须禁止断行 */
  white-space: nowrap;
}
.subtitle {
  display: block;
  max-width: 340px;
  font-size: 12px;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.head-right { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }

/* ---------- 实时分诊横幅 ---------- */
.triage-banner {
  display: flex;
  gap: 11px;
  margin: 12px 18px 0;
  padding: 13px 15px;
  border-radius: var(--radius);
  flex-shrink: 0;
  /* 危险度决定强度：红色只留给真该打 120 的情况，
     中度用暖黄，否则每句都红一次，红色就贬值了。 */
  background: var(--danger-wash);
  border: 1px solid rgba(155, 59, 46, 0.2);
  border-left: 2px solid var(--danger);
}
.triage-banner.watch {
  background: var(--warn-wash);
  border-color: rgba(150, 110, 40, 0.22);
  border-left-color: var(--warn);
}
.triage-icon { flex-shrink: 0; margin-top: 1px; color: var(--danger); }
.triage-banner.watch .triage-icon { color: var(--warn); }
.triage-body strong {
  display: block;
  font-size: 13.5px;
  letter-spacing: 0.04em;
  color: var(--danger);
  margin-bottom: 5px;
}
.triage-banner.watch .triage-body strong { color: #8a6420; }
.triage-body p { font-size: 12.5px; line-height: 1.75; color: #8d3529; }
.triage-banner.watch .triage-body p { color: #7a5b1c; }
.triage-flags { margin-top: 5px; opacity: 0.85; }

.slide-enter-active,
.slide-leave-active { transition: all 0.25s ease; }
.slide-enter-from,
.slide-leave-to { opacity: 0; transform: translateY(-6px); }

/* ---------- 消息 ---------- */
.chat-messages { flex: 1; overflow-y: auto; padding: 22px 18px; }

.message { display: flex; gap: 10px; margin-bottom: 18px; }
.message.user { flex-direction: row-reverse; }
.msg-avatar { flex-shrink: 0; }
.user-avatar { background: var(--ink-3); color: var(--paper-2); font-size: 13px; }
.bot-avatar {
  width: 30px;
  height: 30px;
  border-radius: 2px;
  background: var(--brand-wash);
  color: var(--brand);
  display: flex;
  align-items: center;
  justify-content: center;
}
.msg-col {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  max-width: 74%;
}
.message.user .msg-col { align-items: flex-end; }

.msg-content {
  padding: 12px 15px;
  border-radius: var(--radius);
  font-size: 14px;
  line-height: 1.8;
  letter-spacing: 0.01em;
  white-space: pre-wrap;
  word-break: break-word;
}
/* 用户的话像落在纸上的墨；机器人的话像印好的正文 */
.message.user .msg-content {
  background: var(--brand);
  color: var(--paper-2);
  border-top-right-radius: 0;
}
.message.assistant .msg-content {
  background: var(--paper-2);
  color: var(--ink);
  border: 1px solid var(--line);
  border-top-left-radius: 0;
}
.msg-error {
  background: var(--danger-wash) !important;
  color: #8d3529 !important;
  border: 1px solid rgba(155, 59, 46, 0.22) !important;
}
.msg-retry { margin-top: 6px; padding: 0; height: auto; }
/* 来源标注：刻意小一号、压成灰 —— 给出处，不抢正文 */
.msg-sources {
  margin: 5px 0 0;
  font-size: 11px;
  letter-spacing: 0.03em;
  color: var(--muted);
}

.typing { display: flex; align-items: center; gap: 4px; padding: 14px 15px; }
.typing span {
  display: inline-block;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--brand-3);
  animation: typing 1.4s infinite both;
}
.typing span:nth-child(2) { animation-delay: 0.2s; }
.typing span:nth-child(3) { animation-delay: 0.4s; }
@keyframes typing {
  0%, 60%, 100% { transform: translateY(0); opacity: 0.45; }
  30% { transform: translateY(-4px); opacity: 1; }
}

/* ---------- 小结 ---------- */
.summary {
  border-top: 1px solid var(--line);
  padding: 16px 18px;
  max-height: 50%;
  overflow-y: auto;
  background: var(--paper-2);
  flex-shrink: 0;
}

/* ── 问诊信息卡 ── */
.intake-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 0 0 14px;
  padding: 14px 16px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius);
}
.intake-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.intake-row > label {
  width: 150px;
  flex-shrink: 0;
  font-size: 13px;
  letter-spacing: 0.04em;
  color: var(--ink-3);
}
.intake-flags { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.intake-foot { display: flex; align-items: center; gap: 12px; }
.intake-hint { font-size: 12px; color: var(--muted); }
.summary-actions { display: flex; align-items: center; gap: 2px; }
.summary-actions + .el-button { margin-left: 8px; }

.summary-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--line);
}
.summary-title { display: flex; align-items: center; gap: 7px; color: var(--brand); }
.summary-title h3 {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: var(--ink);
}

.summary-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 0;
  font-size: 13px;
  color: var(--ink-3);
}

.summary-danger {
  display: flex;
  gap: 9px;
  margin-bottom: 16px;
  padding: 11px 13px;
  background: var(--danger-wash);
  border-left: 2px solid var(--danger);
  border-radius: var(--radius);
  color: var(--danger);
}
.summary-danger strong {
  display: block;
  font-size: 13px;
  letter-spacing: 0.04em;
  margin-bottom: 4px;
}
.summary-danger p { font-size: 12px; line-height: 1.75; color: #8d3529; }

.sum-block { margin-bottom: 16px; }
.sum-label {
  margin-bottom: 7px;
  font-size: 11px;
  letter-spacing: 0.16em;
  color: var(--muted);
}
.sum-value { font-size: 14px; line-height: 1.8; color: var(--ink-2); }
.sum-value.big { font-size: 15px; font-weight: 600; color: var(--ink); }
.sum-duration {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 7px;
  font-size: 12px;
  color: var(--muted);
}
.sum-reason {
  margin-top: 7px;
  font-size: 12px;
  line-height: 1.75;
  color: var(--muted);
}
.sum-reason.inline { display: inline; margin-left: 8px; }

.chips { display: flex; flex-wrap: wrap; }
.chip { margin: 0 6px 6px 0; }
.care-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.95;
  color: var(--ink-2);
}
.care-list.warn { color: #8a6420; }
.muted { font-size: 13px; color: var(--muted); }

.disclaimer {
  margin-top: 4px;
  padding: 10px 12px;
  font-size: 11.5px;
  line-height: 1.8;
  color: var(--muted);
  background: var(--card);
  border: 1px dashed var(--line-2);
  border-radius: var(--radius);
}

/* ---------- 输入区 ---------- */
.chat-input {
  border-top: 1px solid var(--line);
  padding: 12px 18px 14px;
  flex-shrink: 0;
}
.chat-input :deep(.el-textarea__inner) {
  border: 1px solid var(--line-2);
  border-radius: var(--radius);
  padding: 9px 12px;
  font-size: 14px;
  line-height: 1.7;
  color: var(--ink);
  background: var(--card-2);
  box-shadow: none;
  transition: border-color 0.2s, box-shadow 0.2s;
}
.chat-input :deep(.el-textarea__inner:focus) {
  border-color: var(--brand-3);
  box-shadow: 0 0 0 3px var(--brand-wash);
}
.input-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 9px;
}
.chat-disclaimer {
  margin: 8px 0 0;
  font-size: 11px;
  line-height: 1.7;
  color: var(--muted);
  text-align: center;
}

@media (max-width: 900px) {
  .consult-page { padding: 10px; }
  .consult-wrap { height: calc(100vh - 150px); }
  .side { display: none; }
  .msg-col { max-width: 84%; }
}

/* 窄屏：头部塞不下就把标题副标题与右侧按钮分成两行，不要硬挤 */
@media (max-width: 640px) {
  .chat-header {
    flex-wrap: wrap;
    row-gap: 8px;
    padding: 10px 14px;
  }
  .head-left { flex: 1 1 auto; }
  .subtitle { max-width: 100%; }
  .head-right { flex: 1 0 100%; justify-content: flex-end; }
  .chat-messages { padding: 16px 12px; }
  .chat-input { padding: 10px 12px 12px; }
  .triage-banner { margin: 10px 12px 0; }
}
</style>
