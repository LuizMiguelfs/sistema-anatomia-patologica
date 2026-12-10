import { createRouter, createWebHistory } from 'vue-router';
import { fasesDoMenu } from '../services/permissoes';
import { useAuthStore } from '../stores/auth';
import Home from '../views/Home.vue';
import Login from '../views/Login.vue';
import Configuracoes from '../views/Configuracoes.vue';
import Solicitacoes from '../views/Solicitacoes.vue';
import Fase from '../views/Fase.vue';
import Exame from '../views/Exame.vue';

/** Fonte única de rotas. Funcionalidades ainda não integradas não aparecem no menu. */
const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'Início', component: Home, meta: { requiresAuth: true } },
    { path: '/login', name: 'Login', component: Login, meta: { layout: 'LoginLayout', public: true } },
    // Telas antigas, fora do escopo do MVP: endereços salvos levam ao Início.
    { path: '/pacientes', redirect: '/' },
    { path: '/casos', redirect: '/' },
    { path: '/configuracoes', name: 'Configurações', component: Configuracoes, meta: { requiresAuth: true } },
    // Solicitações de Exames (MVP)
    { path: '/solicitacoes', redirect: '/solicitacoes/nao-retirados' },
    { path: '/solicitacoes/nao-retirados', name: 'Solicitações de Exames · Não retirados', component: Solicitacoes, meta: { requiresAuth: true, situacao: 'NAO_RETIRADO', titulo: 'Solicitações de exames' } },
    { path: '/solicitacoes/localizar', name: 'Localizar exame e material', component: Solicitacoes, meta: { requiresAuth: true, situacao: 'TODAS', titulo: 'Solicitações de exames' } },
    { path: '/solicitacoes/retirados', name: 'Solicitações de Exames · Retirados', component: Solicitacoes, meta: { requiresAuth: true, situacao: 'RETIRADO', titulo: 'Solicitações de exames' } },
    { path: '/solicitacoes/arquivados', name: 'Solicitações de Exames · Arquivados', component: Solicitacoes, meta: { requiresAuth: true, situacao: 'ARQUIVADO', titulo: 'Solicitações de exames' } },
    // Tela do exame: paciente, urgência, histórico e a linha do tempo das fases (?fase=ETAPA abre nela)
    { path: '/exames/:id(\\d+)', name: 'Exame', component: Exame, meta: { requiresAuth: true } },
    // A revisão do patologista virou etiqueta nas filas ("Aguardando validação") e a liberação, ação na tela do exame.
    { path: '/revisoes', redirect: '/fases/microscopia' },
    // Fases do setor (MVP): uma tela genérica, a etapa vem do meta
    { path: '/fases/macroscopia', name: 'Fase Pré-Analítica · Macroscopia', component: Fase, meta: { requiresAuth: true, etapa: 'MACROSCOPIA' } },
    { path: '/fases/congelacao', name: 'Fase Pré-Analítica · Congelação', component: Fase, meta: { requiresAuth: true, etapa: 'CONGELACAO' } },
    { path: '/fases/processamento', name: 'Fase Pré-Analítica · Processamento Técnico', component: Fase, meta: { requiresAuth: true, etapa: 'PROCESSAMENTO' } },
    { path: '/fases/ihq', name: 'Fase Pré-Analítica · IHQ', component: Fase, meta: { requiresAuth: true, etapa: 'IHQ' } },
    { path: '/fases/microscopia', name: 'Fase Analítica · Microscopia', component: Fase, meta: { requiresAuth: true, etapa: 'MICROSCOPIA' } },
    { path: '/fases/revisao-de-lamina', name: 'Fase Analítica · Revisão de Lâmina', component: Fase, meta: { requiresAuth: true, etapa: 'REVISAO' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  linkActiveClass: 'nav-ativo',
  linkExactActiveClass: 'nav-ativo',
});

router.beforeEach(async to => {
  const auth = useAuthStore();
  await auth.initializeAuth();
  // Default-Private: toda rota exige login, exceto as marcadas com meta.public.
  if (!to.meta.public && !auth.isAuthenticated) {
    return { name: 'Login', query: { redirect: to.fullPath } };
  }
  if (to.meta.public && auth.isAuthenticated) return { name: 'Início' };
  // Cada perfil só abre as filas da sua parte do setor (as que aparecem no menu).
  if (to.meta.etapa && auth.user) {
    const fases = await fasesDoMenu(`${auth.user.username}:${auth.user.role}`);
    if (!fases.includes(String(to.meta.etapa))) return { name: 'Início' };
  }
  return true;
});

export default router;
