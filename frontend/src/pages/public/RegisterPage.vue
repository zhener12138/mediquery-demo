<template>
  <div class="page-container">
    <div class="auth-card">
      <h2>注册账户</h2>
      <el-form :model="form" :rules="rules" ref="formRef" @submit.prevent="handleRegister">
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="用户名" size="large" />
        </el-form-item>
        <el-form-item prop="email">
          <el-input v-model="form.email" placeholder="邮箱" size="large" />
        </el-form-item>
        <el-form-item prop="code">
          <el-input v-model="form.code" placeholder="验证码" size="large">
            <template #append><el-button :disabled="counting" @click="sendCode" :loading="sending">{{ btnText }}</el-button></template>
          </el-input>
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="form.password" type="password" placeholder="密码(6位以上)" size="large" show-password />
        </el-form-item>
        <el-form-item prop="confirmPassword">
          <el-input v-model="form.confirmPassword" type="password" placeholder="确认密码" size="large" show-password />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" native-type="submit" :loading="loading" style="width:100%">注 册</el-button>
        </el-form-item>
      </el-form>
      <p class="auth-footer">已有账户？<router-link to="/login">去登录</router-link></p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { ElMessage } from 'element-plus'

const auth = useAuthStore()
const router = useRouter()
const loading = ref(false)
const sending = ref(false)
const counting = ref(false)
const btnText = ref('发送验证码')
const formRef = ref()
let timer: any = null

const form = reactive({
  username: '', password: '', confirmPassword: '', email: '', code: ''
})

const validateConfirmPassword = (_rule: any, value: string, cb: any) => {
  if (value !== form.password) cb(new Error('两次密码不一致'))
  else cb()
}

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }, { min: 3, max: 50, message: '3-50个字符', trigger: 'blur' }],
  password: [{ required: true, min: 6, message: '密码至少6位', trigger: 'blur' }],
  confirmPassword: [{ required: true, message: '请确认密码', trigger: 'blur' }, { validator: validateConfirmPassword, trigger: 'blur' }],
  email: [{ required: true, type: 'email', message: '请输入有效邮箱', trigger: 'blur' }],
  code: [{ required: true, message: '请输入验证码', trigger: 'blur' }],
}

let countdown = 60
async function sendCode() {
  if (!form.email) { ElMessage.warning('请先输入邮箱'); return }
  sending.value = true
  try {
    await auth.sendCode(form.email)
    ElMessage.success('验证码已发送')
    counting.value = true
    timer = setInterval(() => {
      countdown--
      btnText.value = `${countdown}秒后重发`
      if (countdown <= 0) { clearInterval(timer); counting.value = false; btnText.value = '发送验证码'; countdown = 60 }
    }, 1000)
  } catch (e) {} finally { sending.value = false }
}

async function handleRegister() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  loading.value = true
  try {
    await auth.register(form)
    ElMessage.success('注册成功，请登录')
    router.push('/login')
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
  font-size: 24px;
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
