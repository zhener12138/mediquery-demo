<template>
  <div class="page-container">
    <div class="auth-card">
      <h2>登录账户</h2>
      <el-form :model="form" :rules="rules" ref="formRef" @submit.prevent="handleLogin">
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="用户名" :prefix-icon="User" size="large" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="form.password" type="password" placeholder="密码" :prefix-icon="Lock" size="large" show-password />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" :loading="loading" native-type="submit" style="width:100%">登 录</el-button>
        </el-form-item>
      </el-form>
      <p class="auth-footer">还没有账户？<router-link to="/register">立即注册</router-link></p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { User, Lock } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { ElMessage } from 'element-plus'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const loading = ref(false)
const formRef = ref()

const form = reactive({ username: '', password: '' })
const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function handleLogin() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    ElMessage.success('登录成功')
    router.push((route.query.redirect as string) || '/')
  } catch (e) {} finally { loading.value = false }
}
</script>

<style scoped>
/* 登录/注册：页面上只放一张「表」，其余留白 */
.page-container {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  padding-top: 72px;
  padding-bottom: 96px;
  overflow: hidden;
  /* 背景铺一层极淡的径向光，让卡片像是被一束光托着 */
  background-image: radial-gradient(60% 50% at 50% 0%, rgba(31, 67, 56, 0.05) 0%, rgba(31, 67, 56, 0) 100%);
}
/* 右上角一片几乎看不见的墨。注意：遮罩必须挂在这一层伪元素上，
   挂在容器上会把卡片一起蒙掉。 */
.page-container::before {
  content: '';
  position: absolute;
  top: -90px;
  right: -140px;
  width: 680px;
  height: 680px;
  background-image: url('/img/ink-branch.jpg');
  background-repeat: no-repeat;
  background-position: center;
  background-size: cover;
  opacity: 0.5;
  -webkit-mask-image: radial-gradient(closest-side, #000 0%, rgba(0, 0, 0, 0.35) 52%, rgba(0, 0, 0, 0) 82%);
  mask-image: radial-gradient(closest-side, #000 0%, rgba(0, 0, 0, 0.35) 52%, rgba(0, 0, 0, 0) 82%);
  pointer-events: none;
}
.page-container > * {
  position: relative;
}

.auth-card {
  position: relative;
  width: 100%;
  max-width: 420px;
  background: var(--card);
  border: 1px solid var(--line-2);
  border-radius: var(--radius);
  padding: 44px 40px 34px;
  box-shadow: var(--shadow-2);
}
/* 顶部一条主色线，像信笺的抬头 */
.auth-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  width: 100%;
  height: 2px;
  background: linear-gradient(90deg, var(--brand), var(--brand-3) 60%, var(--gold-2));
}

.auth-card h2 {
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 600;
  letter-spacing: 0.16em;
  text-align: center;
  color: var(--ink);
  margin-bottom: 12px;
}
/* 标题下的一小截金线 */
.auth-card h2::after {
  content: '';
  display: block;
  width: 28px;
  height: 1px;
  margin: 14px auto 0;
  background: var(--gold);
}

.auth-card .el-form {
  margin-top: 30px;
}

.auth-footer {
  margin-top: 22px;
  text-align: center;
  font-size: 13px;
  letter-spacing: 0.04em;
  color: var(--muted);
}
.auth-footer a {
  color: var(--brand);
  border-bottom: 1px solid var(--gold-2);
  padding-bottom: 1px;
}
.auth-footer a:hover {
  color: var(--brand-3);
}

@media (max-width: 480px) {
  .page-container {
    padding-top: 40px;
    padding-bottom: 60px;
  }
  .auth-card {
    padding: 34px 24px 26px;
  }
}
</style>
