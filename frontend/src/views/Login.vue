<template>
  <div class="w-full">
    <div class="mb-8 flex items-center gap-3">
      <MarcaSap class="h-11 w-11 text-blue-800" />
      <div>
        <p class="text-lg font-semibold leading-tight tracking-[-0.01em] text-gray-900">Sistema de Anatomia Patológica</p>
        <p class="text-sm text-gray-500">Hospital das Clínicas da UFPE</p>
      </div>
    </div>

    <form class="space-y-5 rounded-lg border border-gray-200 bg-white p-6 sm:p-8" @submit.prevent="handleLogin">
      <h1 class="text-base font-semibold text-gray-900">Entrar com a conta da rede</h1>
      <div>
        <label for="username" class="mb-1.5 block text-sm font-medium text-gray-700">Usuário de rede</label>
        <input id="username" v-model.trim="username" autocomplete="username" required
          class="w-full rounded-md border bg-white px-3 py-2 text-gray-900 placeholder:text-gray-400" placeholder="usuario ou EBSERHNET\usuario" />
      </div>
      <div>
        <label for="password" class="mb-1.5 block text-sm font-medium text-gray-700">Senha</label>
        <div class="relative">
          <input id="password" v-model="password" autocomplete="current-password" required
            :type="showPassword ? 'text' : 'password'" class="w-full rounded-md border bg-white px-3 py-2 pr-20 text-gray-900" />
          <button type="button" class="absolute inset-y-0 right-0 px-3 text-sm text-gray-500 hover:text-gray-800"
            :aria-label="showPassword ? 'Ocultar senha' : 'Mostrar senha'" @click="showPassword = !showPassword">
            {{ showPassword ? 'Ocultar' : 'Mostrar' }}
          </button>
        </div>
      </div>
      <label class="flex items-center gap-2 text-sm text-gray-700">
        <input v-model="rememberMe" type="checkbox" class="h-4 w-4 rounded accent-blue-800" /> Manter acesso neste navegador
      </label>
      <p v-if="error" role="alert" aria-live="polite" class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
        {{ error }}
      </p>
      <Button type="submit" variant="primary" :disabled="loading || !username || !password" class="w-full">
        {{ loading ? 'Entrando...' : 'Entrar' }}
      </Button>
      <p class="text-xs leading-relaxed text-gray-500">Use a sua conta institucional. O acesso depende de autorização da chefia do setor.</p>
    </form>

    <p class="mt-6 text-xs text-gray-500">{{ DEPARTMENT_NAME }}<br />Versão {{ APP_VERSION }}</p>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useAuthStore } from '../stores/auth';
import MarcaSap from '../components/MarcaSap.vue';
import Button from '../components/Button.vue';
import { APP_VERSION, DEPARTMENT_NAME } from '../config/version';

const username = ref('');
const password = ref('');
const rememberMe = ref(false);
const showPassword = ref(false);
const loading = ref(false);
const error = ref('');
const auth = useAuthStore();
const router = useRouter();
const route = useRoute();

async function handleLogin() {
  if (loading.value) return;
  loading.value = true;
  error.value = '';
  try {
    await auth.login(username.value, password.value, rememberMe.value);
    password.value = '';
    const redirect = typeof route.query.redirect === 'string' && route.query.redirect.startsWith('/')
      && !route.query.redirect.startsWith('//') ? route.query.redirect : '/';
    await router.replace(redirect);
  } catch (e: any) {
    const status = e?.response?.status;
    error.value = status === 401 ? 'Usuário ou senha inválidos.'
      : status === 403 ? 'Conta sem autorização para o SAP. Contate a gestão do setor.'
      : status === 503 ? 'Autenticação institucional indisponível. Tente novamente mais tarde.'
      : 'Não foi possível iniciar a sessão.';
  } finally {
    password.value = '';
    loading.value = false;
  }
}
</script>
