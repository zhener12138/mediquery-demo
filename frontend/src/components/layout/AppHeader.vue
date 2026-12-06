<template>
  <header class="app-header" :class="{ scrolled: scrolled }">
    <div class="header-inner">
      <router-link to="/" class="logo">
        <span class="logo-mark">
          <el-icon :size="18"><FirstAidKit /></el-icon>
        </span>
        <span class="logo-text">医问通</span>
      </router-link>

      <nav class="header-nav">
        <router-link to="/consultation" class="nav-link">在线问诊</router-link>

        <template v-if="auth.isLoggedIn()">
          <el-dropdown @command="handleCommand" trigger="click">
            <span class="nav-user">
              <el-avatar :size="30" :src="auth.userInfo?.avatarUrl">
                {{ (auth.userInfo?.realName || auth.userInfo?.username || '我').charAt(0) }}
              </el-avatar>
              <span class="nav-name">{{ auth.userInfo?.realName || auth.userInfo?.username }}</span>
              <el-icon :size="12" class="caret"><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="consultation">我的问诊</el-dropdown-item>
                <el-dropdown-item command="profile">个人资料</el-dropdown-item>
                <el-dropdown-item divided command="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </template>
        <template v-else>
          <router-link to="/login" class="nav-link">登录</router-link>
          <el-button type="primary" size="small" round @click="router.push('/register')">注册</el-button>
        </template>
      </nav>
    </div>
  </header>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { FirstAidKit, ArrowDown } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

/**
 * 滚动时给 header 加一层更明显的阴影。
 *
 * <p>不是纯装饰：首页首屏是浅色渐变，header 也是白的，不滚时两者几乎融在一起。
 * 用户滚动后需要一个视觉上的「这层在上面」的提示，否则内容像粘在 header 底下。
 */
const scrolled = ref(false)

function onScroll() {
  scrolled.value = window.scrollY > 8
}

onMounted(() => window.addEventListener('scroll', onScroll, { passive: true }))
onUnmounted(() => window.removeEventListener('scroll', onScroll))

function handleCommand(cmd: string) {
  if (cmd === 'logout') {
    auth.logout()
    router.push('/')
  } else {
    router.push({ name: cmd })
  }
}
</script>

<style scoped>
/* 版头：一条 1px 墨线，滚下去才浮现一层极淡的纸影 */
.app-header {
  position: sticky;
  top: 0;
  z-index: 100;
  background: rgba(250, 247, 240, 0.88);
  backdrop-filter: saturate(140%) blur(10px);
  border-bottom: 1px solid var(--line);
  transition: box-shadow 0.25s ease, border-color 0.25s ease, background 0.25s ease;
}
.app-header.scrolled {
  background: rgba(255, 253, 248, 0.96);
  border-bottom-color: var(--line-2);
  box-shadow: 0 8px 26px -22px rgba(27, 42, 36, 0.55);
}

.header-inner {
  max-width: 1120px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  height: 68px;
  gap: 24px;
}

.logo {
  display: flex;
  align-items: center;
  gap: 11px;
  color: var(--ink);
  white-space: nowrap;
}
.logo-mark {
  width: 30px;
  height: 30px;
  border-radius: 2px;
  background: var(--brand);
  color: var(--paper-2);
  display: flex;
  align-items: center;
  justify-content: center;
  /* 一枚方印：右下角留一点金 */
  box-shadow: 2px 2px 0 -1px var(--gold-2);
}
.logo-text {
  font-family: var(--font-serif);
  font-size: 19px;
  font-weight: 600;
  letter-spacing: 0.12em;
}
.logo:hover .logo-mark {
  background: var(--brand-2);
}

.header-nav {
  display: flex;
  align-items: center;
  gap: 26px;
  white-space: nowrap;
}

.nav-link {
  position: relative;
  color: var(--ink-2);
  font-size: 14px;
  letter-spacing: 0.06em;
  padding: 6px 0;
  transition: color 0.18s ease;
}
/* 悬停/当前页：一条从中间长出来的墨线，不用背景块 */
.nav-link::after {
  content: '';
  position: absolute;
  left: 50%;
  bottom: 0;
  width: 0;
  height: 1px;
  background: var(--gold);
  transform: translateX(-50%);
  transition: width 0.24s ease;
}
.nav-link:hover {
  color: var(--brand);
}
.nav-link:hover::after,
.nav-link.router-link-active::after,
.nav-link.router-link-exact-active::after {
  width: 100%;
}
.nav-link.router-link-active,
.nav-link.router-link-exact-active {
  color: var(--brand);
}

.nav-user {
  display: flex;
  align-items: center;
  gap: 9px;
  cursor: pointer;
  font-size: 14px;
  color: var(--ink-2);
  outline: none;
  padding: 4px 6px;
  border-radius: var(--radius);
  transition: background 0.18s ease;
}
.nav-user:hover {
  background: var(--brand-wash);
}
.nav-name {
  max-width: 110px;
  overflow: hidden;
  text-overflow: ellipsis;
}
.caret {
  color: var(--ink-3);
}

@media (max-width: 640px) {
  .header-inner {
    padding: 0 16px;
    gap: 14px;
    height: 60px;
  }
  .header-nav {
    gap: 16px;
  }
  .nav-name {
    display: none;
  }
  .logo-text {
    font-size: 17px;
  }
}
</style>
