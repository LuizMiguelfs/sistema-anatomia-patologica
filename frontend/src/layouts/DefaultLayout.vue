<!--
  Moldura das telas autenticadas: menu lateral claro à esquerda (marca no topo, versão no rodapé)
  e, à direita, o título da tela com quem está conectado.
-->
<template>
  <div class="relative h-screen overflow-hidden bg-gray-50 md:flex">
    <!-- Topo no celular -->
    <div class="flex shrink-0 items-center justify-between border-b border-gray-200 bg-white md:hidden">
      <router-link to="/" class="flex items-center gap-2.5 px-4 py-3 text-gray-900">
        <MarcaSap class="h-7 w-7 text-blue-800" />
        <span class="text-[15px] font-semibold leading-tight">{{ SYSTEM_TITLE }}</span>
      </router-link>
      <button class="p-4 text-gray-600" :aria-expanded="sidebarOpen" aria-label="Abrir o menu" @click="sidebarOpen = !sidebarOpen">
        <Bars3Icon class="h-6 w-6" />
      </button>
    </div>

    <!-- Menu lateral (recolhível) -->
    <aside
      :class="[
        sidebarOpen ? 'translate-x-0' : '-translate-x-full',
        isCollapsed ? 'md:w-[72px]' : 'md:w-64'
      ]"
      class="absolute inset-y-0 left-0 z-20 flex h-full w-64 shrink-0 transform flex-col justify-between border-r border-gray-200 bg-white transition-all duration-200 ease-out md:relative md:translate-x-0"
    >
      <div class="min-h-0 overflow-y-auto px-3 pt-5">
        <!-- Marca: clique recolhe ou expande o menu -->
        <button
          type="button"
          :title="isCollapsed ? 'Expandir o menu' : 'Recolher o menu'"
          :class="isCollapsed ? 'justify-center px-0' : 'px-2'"
          class="mb-6 flex w-full items-center gap-3 rounded-md py-1 text-left text-gray-900"
          @click="toggleSidebar"
        >
          <MarcaSap class="h-9 w-9 shrink-0 text-blue-800" />
          <span v-if="!isCollapsed" class="min-w-0 select-none">
            <span class="block text-[15px] font-semibold leading-[1.25] tracking-[-0.005em]">{{ tituloMarca[0] }}<br />{{ tituloMarca[1] }}</span>
          </span>
        </button>

        <nav class="space-y-0.5 pb-4" aria-label="Menu principal">
          <router-link
            to="/"
            :title="isCollapsed ? 'Início' : ''"
            :class="[isCollapsed ? 'justify-center' : 'px-2.5']"
            class="item-menu"
          >
            <HomeIcon class="h-[18px] w-[18px] shrink-0" />
            <span v-if="!isCollapsed" class="truncate">Início</span>
          </router-link>

          <template v-if="authStore.isAuthenticated">
            <router-link
              to="/solicitacoes/nao-retirados"
              :title="isCollapsed ? 'Solicitações de exames' : ''"
              :class="[isCollapsed ? 'justify-center' : 'px-2.5', { 'nav-ativo': emSolicitacoes }]"
              class="item-menu"
            >
              <InboxStackIcon class="h-[18px] w-[18px] shrink-0" />
              <span v-if="!isCollapsed" class="truncate">Solicitações de exames</span>
            </router-link>
            <template v-for="grupo in gruposVisiveis" :key="grupo.titulo">
              <p v-if="!isCollapsed" class="px-2.5 pb-1 pt-5 text-xs font-medium text-gray-500">
                {{ grupo.titulo }}
              </p>
              <div v-else class="mx-3 my-3 border-t border-gray-200"></div>
              <router-link
                v-for="item in grupo.itens"
                :key="item.to"
                :to="item.to"
                :title="isCollapsed ? `${grupo.titulo}: ${item.rotulo}` : ''"
                :class="[isCollapsed ? 'justify-center' : 'px-2.5']"
                class="item-menu"
              >
                <component :is="item.icone" class="h-[18px] w-[18px] shrink-0" />
                <span v-if="!isCollapsed" class="truncate">{{ item.rotulo }}</span>
              </router-link>
            </template>

            <div class="mx-2.5 my-4 border-t border-gray-200"></div>
            <router-link
              to="/configuracoes"
              :title="isCollapsed ? 'Configurações' : ''"
              :class="[isCollapsed ? 'justify-center' : 'px-2.5']"
              class="item-menu"
            >
              <Cog6ToothIcon class="h-[18px] w-[18px] shrink-0" />
              <span v-if="!isCollapsed" class="truncate">Configurações</span>
            </router-link>
          </template>
        </nav>
      </div>

      <!-- Rodapé: versão -->
      <div v-if="!isCollapsed" class="mt-auto border-t border-gray-200 px-5 py-3 text-xs text-gray-500">
        <p class="truncate">Versão {{ APP_VERSION }}</p>
        <p class="truncate" :title="APP_NAME">HC-UFPE / EBSERH</p>
      </div>
      <div v-else class="mt-auto border-t border-gray-200 px-2 py-3 text-center text-[11px] text-gray-500">
        v{{ APP_VERSION }}
      </div>
    </aside>
    <div v-if="sidebarOpen" class="fixed inset-0 z-10 bg-gray-900/20 md:hidden" aria-hidden="true" @click="sidebarOpen = false"></div>

    <!-- Conteúdo -->
    <div class="flex h-full flex-1 flex-col overflow-y-auto">
      <header class="sticky top-0 z-10 border-b border-gray-200 bg-gray-50/90 backdrop-blur">
        <div class="container flex items-center justify-between gap-4 py-4">
          <h1 class="min-w-0 truncate text-[22px] font-semibold leading-tight tracking-[-0.01em] text-gray-900">{{ tituloPagina }}</h1>
          <div class="flex min-w-0 shrink-0 items-center gap-3">
            <!-- Com qual perfil a pessoa entrou: visível em todas as telas (T1.2) -->
            <div v-if="authStore.isAuthenticated" class="min-w-0 text-right leading-tight" :title="`${meuNome}, perfil ${authStore.perfilRotulo ?? 'não definido'}`">
              <p class="hidden max-w-56 truncate text-sm font-medium text-gray-900 sm:block">{{ meuNome }}</p>
              <p class="max-w-32 truncate text-xs text-gray-500 sm:max-w-56">
                <span class="sm:hidden">{{ authStore.perfilRotuloCurto ?? 'Perfil não definido' }}</span>
                <span class="hidden sm:inline">{{ authStore.perfilRotulo ?? 'Perfil não definido' }}</span>
              </p>
            </div>
            <router-link v-if="!authStore.isAuthenticated" to="/login">
              <Button variant="primary">Entrar</Button>
            </router-link>
            <ProfileDropdown v-else class="shrink-0" />
          </div>
        </div>
      </header>
      <main class="flex-1">
        <div class="container py-6 md:py-8">
          <router-view />
        </div>
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import {
  HomeIcon,
  Cog6ToothIcon,
  Bars3Icon,
  InboxStackIcon,
  EyeIcon,
  BoltIcon,
  Squares2X2Icon,
  BeakerIcon,
  MagnifyingGlassIcon,
  DocumentMagnifyingGlassIcon,
} from '@heroicons/vue/24/outline';
import MarcaSap from '../components/MarcaSap.vue';
import ProfileDropdown from '../components/ProfileDropdown.vue';
import Button from '../components/Button.vue';
import { useAuthStore } from '../stores/auth';
import { fasesDoMenu } from '../services/permissoes';
import { nomeProprio } from '../services/nomes';
import { APP_VERSION, APP_NAME, SYSTEM_TITLE } from '../config/version';

/** Menu do MVP: Início, Solicitações de exames e as fases do setor (00-validacao-negocio / escopo do MVP). */
const GRUPOS_MENU = [
  {
    titulo: 'Fase pré-analítica',
    itens: [
      { to: '/fases/macroscopia', etapa: 'MACROSCOPIA', rotulo: 'Macroscopia', icone: EyeIcon },
      { to: '/fases/congelacao', etapa: 'CONGELACAO', rotulo: 'Congelação', icone: BoltIcon },
      { to: '/fases/processamento', etapa: 'PROCESSAMENTO', rotulo: 'Processamento Técnico', icone: Squares2X2Icon },
      { to: '/fases/ihq', etapa: 'IHQ', rotulo: 'IHQ', icone: BeakerIcon },
    ],
  },
  {
    titulo: 'Fase analítica',
    itens: [
      { to: '/fases/microscopia', etapa: 'MICROSCOPIA', rotulo: 'Microscopia', icone: MagnifyingGlassIcon },
      { to: '/fases/revisao-de-lamina', etapa: 'REVISAO', rotulo: 'Revisão de Lâmina', icone: DocumentMagnifyingGlassIcon },
    ],
  },
];

/** Só as filas da parte do setor do perfil (Início, Solicitações e Configurações são de todos). */
const minhasFases = ref<string[]>([]);
const gruposVisiveis = computed(() => GRUPOS_MENU
  .map((g) => ({ ...g, itens: g.itens.filter((i) => minhasFases.value.includes(i.etapa)) }))
  .filter((g) => g.itens.length));

/** Solicitações de exames: uma entrada no menu; Não retirados, Localizar, Retirados e Arquivados são abas na tela. */
const emSolicitacoes = computed(() => route.path.startsWith('/solicitacoes'));

const sidebarOpen = ref(false);
const isCollapsed = ref(false);

const route = useRoute();
const authStore = useAuthStore();
const meuNome = computed(() => nomeProprio(authStore.user?.username, authStore.nomeExibicao));

watch(() => (authStore.user ? `${authStore.user.username}:${authStore.user.role}` : ''), async (chave) => {
  minhasFases.value = chave ? await fasesDoMenu(chave) : [];
}, { immediate: true });

/** "Sistema de / Anatomia Patológica": quebra o nome em duas linhas equilibradas no menu. */
const tituloMarca = computed(() => {
  const nome = String(SYSTEM_TITLE.value);
  const corte = nome.indexOf(' ', Math.floor(nome.length / 3));
  return corte > 0 ? [nome.slice(0, corte), nome.slice(corte + 1)] : [nome, ''];
});

/** O nome da rota traz o grupo ("Fase Analítica · Microscopia"); o menu já mostra o grupo, o título fica com a tela. */
const tituloPagina = computed(() => String(route.meta.titulo ?? String(route.name ?? '').split(' · ').pop()));

const toggleSidebar = () => {
  isCollapsed.value = !isCollapsed.value;
};

// Close mobile sidebar on route change
watch(() => route.path, () => {
  sidebarOpen.value = false;
});
</script>

<style scoped>
.item-menu {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  border-radius: 0.375rem;
  padding-top: 0.4375rem;
  padding-bottom: 0.4375rem;
  font-size: 0.875rem;
  color: var(--color-gray-700);
  transition: background-color 120ms ease, color 120ms ease;
}
.item-menu :deep(svg) {
  color: var(--color-gray-400);
}
.item-menu:hover {
  background: var(--color-gray-100);
  color: var(--color-gray-900);
}
.item-menu.nav-ativo {
  background: var(--color-blue-50);
  color: var(--color-blue-800);
  font-weight: 500;
  box-shadow: inset 2px 0 0 var(--color-blue-800);
}
.item-menu.nav-ativo :deep(svg) {
  color: var(--color-blue-700);
}
</style>
