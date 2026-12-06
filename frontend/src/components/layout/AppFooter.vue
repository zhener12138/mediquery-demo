<template>
  <footer class="app-footer">
    <div class="footer-inner">
      <div class="footer-brand">
        <div class="brand-line">
          <span class="brand-mark">
            <el-icon :size="15"><FirstAidKit /></el-icon>
          </span>
          <span class="brand-name">医问通</span>
        </div>
        <p class="brand-desc">一个只做在线问诊的小产品。</p>
      </div>

      <div class="footer-note">
        <p class="strong">本项目不提供医疗诊断服务</p>
        <p>
          所有内容由 AI 根据对话自动生成，仅供参考，不能替代医生面诊。
          如有不适请及时就医，紧急情况请拨打 120。
        </p>
      </div>
    </div>
    <div class="footer-bottom">
      <span>&copy; {{ year }} 医问通</span>
      <span class="dot">·</span>
      <span>MIT License</span>
    </div>
  </footer>
</template>

<script setup lang="ts">
import { FirstAidKit } from '@element-plus/icons-vue'

const year = new Date().getFullYear()
</script>

<style scoped>
.app-footer {
  background: var(--paper-2);
  border-top: 1px solid var(--line);
  margin-top: 0;
}

.footer-inner {
  max-width: 1120px;
  margin: 0 auto;
  padding: 40px 24px 30px;
  display: flex;
  justify-content: space-between;
  gap: 56px;
  flex-wrap: wrap;
}

.footer-brand {
  min-width: 180px;
}
.brand-line {
  display: flex;
  align-items: center;
  gap: 10px;
}
.brand-mark {
  width: 24px;
  height: 24px;
  border-radius: 2px;
  background: var(--brand);
  color: var(--paper-2);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 2px 2px 0 -1px var(--gold-2);
}
.brand-name {
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: var(--ink);
}
.brand-desc {
  font-size: 13px;
  color: var(--ink-3);
  margin-top: 12px;
  letter-spacing: 0.02em;
}

/* 免责声明：像处方笺底部的签章栏——左侧一条金线，文字压小、行距拉开 */
.footer-note {
  max-width: 520px;
  border-left: 1px solid var(--gold-2);
  padding-left: 20px;
}
.footer-note .strong {
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-2);
  letter-spacing: 0.08em;
  margin-bottom: 8px;
}
.footer-note p {
  font-size: 12px;
  line-height: 2;
  color: var(--muted);
}

.footer-bottom {
  border-top: 1px solid var(--line);
  padding: 16px 24px;
  text-align: center;
  font-size: 12px;
  letter-spacing: 0.06em;
  color: var(--muted);
}
.footer-bottom .dot {
  margin: 0 8px;
  color: var(--line-3);
}

@media (max-width: 640px) {
  .footer-inner {
    flex-direction: column;
    gap: 28px;
    padding: 30px 16px 22px;
  }
  .footer-note {
    border-left: 0;
    padding-left: 0;
    border-top: 1px solid var(--gold-2);
    padding-top: 16px;
  }
}
</style>
