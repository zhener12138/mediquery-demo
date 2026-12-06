<template>
  <div class="page-container">
    <div class="nf-card">
      <p class="nf-code">404</p>
      <h2>这一页不在册上</h2>
      <p class="nf-desc">
        你找的病历、药品或页面，可能被删掉了，也可能是链接抄错了。
      </p>
      <router-link to="/" class="nf-back">回到首页</router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
</script>

<style scoped>
/* 404：一张空白的单子。不搞笑、不插图，安静地告诉人走错了。 */
.page-container {
  min-height: 62vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 60px 24px 96px;
}

.nf-card {
  position: relative;
  width: 100%;
  max-width: 460px;
  text-align: center;
  padding: 48px 40px 44px;
  background: var(--card);
  border: 1px solid var(--line-2);
  border-radius: var(--radius);
}
/* 顶部一条渐隐色线，和登录卡片同一套抬头 */
.nf-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  width: 100%;
  height: 2px;
  background: linear-gradient(90deg, var(--brand), var(--brand-3) 60%, var(--gold-2));
}

.nf-code {
  font-family: var(--font-serif);
  font-size: 64px;
  line-height: 1;
  letter-spacing: 0.16em;
  color: var(--brand);
  opacity: 0.26;
  margin-bottom: 18px;
}

.nf-card h2 {
  font-family: var(--font-serif);
  font-size: 22px;
  font-weight: 600;
  letter-spacing: 0.14em;
  color: var(--ink);
}
.nf-card h2::after {
  content: '';
  display: block;
  width: 26px;
  height: 1px;
  margin: 14px auto 0;
  background: var(--gold);
}

.nf-desc {
  margin: 18px 0 28px;
  font-size: 13.5px;
  line-height: 1.95;
  color: var(--ink-3);
}

.nf-back {
  display: inline-block;
  padding: 9px 24px;
  font-size: 13px;
  letter-spacing: 0.08em;
  color: var(--brand);
  border: 1px solid var(--brand-3);
  border-radius: var(--radius);
  background: var(--brand-wash);
  transition: background 0.18s, color 0.18s, border-color 0.18s;
}
.nf-back:hover {
  background: var(--brand);
  color: var(--paper-2);
  border-color: var(--brand);
}
</style>
