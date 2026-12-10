<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import Button from '../components/Button.vue';
import Card from '../components/Card.vue';
import api from '../services/api';
import {
  ROTA_NAO_RETIRADAS, fasesDoGrupo, locaisAguardandoPatologista, locaisComUrgentes, rotaDaFase,
  type RetratoFilas,
} from '../services/painel';
import { useAuthStore } from '../stores/auth';
import { fasesDoMenu } from '../services/permissoes';
import { RouterLink } from 'vue-router';
import { useUiStore } from '../stores/ui';

import {
  ArrowPathIcon,
  ExclamationTriangleIcon,
} from '@heroicons/vue/24/outline';

type OrigemDados =
  | 'demonstracao'
  | 'banco_dados'
  | 'indisponivel';

interface ResumoOperacional {
  total_solicitacoes: number | null;
  solicitacoes_pendentes: number | null;
  solicitacoes_atrasadas: number | null;
  aguardando_complementacao: number | null;
}

interface IndicadoresGerenciais {
  tempo_medio_liberacao_horas: number | null;
  percentual_cumprimento_prazo: number | null;
  percentual_automacao: number | null;
  percentual_rastreabilidade: number | null;
  total_inconsistencias: number | null;
  rejeicoes_por_motivo: { motivo: string; quantidade: number }[] | null;
  total_rejeicoes: number | null;
  total_erros_transcricao: number | null;
}

interface DashboardResumo {
  origem_dados: OrigemDados;
  atualizado_em: string;
  operacional: ResumoOperacional;
  gerencial: IndicadoresGerenciais;
  criterios: Record<string, string>;
  prazos_horas_por_tipo: Record<string, number>;
  prazo_cobertura_solicitacoes: number;
  filas?: RetratoFilas | null;
}

const uiStore = useUiStore();
const authStore = useAuthStore();
/** O patologista vê primeiro o que espera a validação dele. */
const ehPatologista = computed(() => authStore.role === 'PRECEPTORIA');

/** Os números de todas as filas aparecem para todos; só abrem as filas da parte do setor do perfil. */
const minhasFases = ref<string[]>([]);
const rotasPermitidas = computed(() => new Set([ROTA_NAO_RETIRADAS, ...minhasFases.value.map(rotaDaFase)]));
const podeAbrir = (rota: string) => rotasPermitidas.value.has(rota);
if (authStore.user) {
  fasesDoMenu(`${authStore.user.username}:${authStore.user.role}`).then((f) => { minhasFases.value = f; });
}
const GRUPOS_DE_FASES = [
  { grupo: 'PRE_ANALITICA', rotulo: 'Fase Pré-Analítica' },
  { grupo: 'ANALITICA', rotulo: 'Fase Analítica' },
];

const resumo = ref<DashboardResumo | null>(null);
const carregando = ref(false);
const erro = ref<string | null>(null);

const formatarNumero = (valor: number | null | undefined): string => {
  if (valor == null) return 'Não medido';

  return new Intl.NumberFormat('pt-BR').format(valor);
};

const formatarDecimal = (
  valor: number | null | undefined,
  sufixo = ''
): string => {
  if (valor == null) return 'Não medido';

  const numero = new Intl.NumberFormat('pt-BR', {
    maximumFractionDigits: 1,
  }).format(valor);

  return `${numero}${sufixo}`;
};

const formatarData = (valor: string): string => {
  const data = new Date(valor);

  if (Number.isNaN(data.getTime())) return '—';

  return new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(data);
};

const carregarDashboard = async (): Promise<void> => {
  if (carregando.value) return;

  carregando.value = true;
  erro.value = null;
  uiStore.setLoading(true);

  try {
    const resposta = await api.get<DashboardResumo>(
      '/api/dashboard/resumo'
    );

    resumo.value = resposta.data;
  } catch (error) {
    console.error('Erro ao carregar dashboard:', error);

    resumo.value = null;
    erro.value =
      'Não foi possível carregar os indicadores. Verifique sua conexão e tente novamente.';
  } finally {
    carregando.value = false;
    uiStore.setLoading(false);
  }
};

onMounted(() => {
  void carregarDashboard();
});
</script>
<template>
  <div class="space-y-6">
    <!-- Cabeçalho: quando os números foram lidos e o botão para ler de novo -->
    <div class="flex flex-wrap items-center justify-between gap-4">
      <p class="text-sm text-gray-500">
        <template v-if="resumo">Atualizado em {{ formatarData(resumo.atualizado_em) }}</template>
        <template v-else>Filas e indicadores do setor</template>
      </p>
      <Button variant="default" :disabled="carregando" @click="carregarDashboard">
        <template #icon><ArrowPathIcon class="h-4 w-4" :class="{ 'animate-spin': carregando }" /></template>
        Atualizar
      </Button>
    </div>

    <!-- Falha de carregamento -->
    <Card v-if="erro">
      <div
        role="alert"
        class="flex items-start gap-3 text-red-700"
      >
        <ExclamationTriangleIcon class="h-6 w-6 shrink-0" />

        <div>
          <h2 class="font-semibold">
            Não foi possível carregar o painel
          </h2>
          <p class="mt-1 text-sm">{{ erro }}</p>
        </div>
      </div>
    </Card>

    <!-- Estado inicial -->
    <Card v-else-if="!resumo">
      <p class="text-gray-600">
        Carregando informações do painel...
      </p>
    </Card>

    <template v-else>
      <div
        v-if="resumo.origem_dados === 'indisponivel'"
        role="status"
        class="rounded-lg border border-gray-300 bg-gray-50 p-4 text-sm text-gray-700"
      >
        Os indicadores ainda não estão disponíveis.
      </div>

      <!-- Filas agora (T5.1): cada número abre a aba onde estão as solicitações contadas -->
      <section v-if="resumo.filas" class="space-y-4">
        <h2 class="text-base font-semibold text-gray-900">Filas agora</h2>

        <div class="grid grid-cols-1 gap-4 md:grid-cols-3">
          <router-link
            :to="ROTA_NAO_RETIRADAS"
            class="block rounded-lg border border-gray-200 bg-white p-6 transition-colors hover:border-blue-300"
          >
            <p class="text-sm font-medium text-gray-500">Não retiradas</p>
            <p class="mt-3 text-3xl font-semibold tracking-[-0.01em] text-gray-800">{{ formatarNumero(resumo.filas.nao_retiradas) }}</p>
            <p class="mt-2 text-xs text-gray-500">Abertas no SAP e ainda sem retirada na Recepção.</p>
          </router-link>

          <div class="rounded-lg border bg-white p-6" :class="resumo.filas.urgentes ? 'border-red-200' : 'border-gray-200'">
            <p class="text-sm font-medium text-gray-500">Urgentes nas filas de trabalho</p>
            <p class="mt-3 text-3xl font-semibold tracking-[-0.01em]" :class="resumo.filas.urgentes ? 'text-red-700' : 'text-gray-800'">
              {{ formatarNumero(resumo.filas.urgentes) }}
            </p>
            <ul v-if="locaisComUrgentes(resumo.filas).length" class="mt-2 space-y-1 text-sm">
              <li v-for="local in locaisComUrgentes(resumo.filas)" :key="local.rota">
                <router-link v-if="podeAbrir(local.rota)" :to="local.rota" class="text-red-700 underline-offset-2 hover:underline">
                  {{ local.rotulo }}: {{ local.quantidade }}
                </router-link>
                <span v-else class="text-red-700">{{ local.rotulo }}: {{ local.quantidade }}</span>
              </li>
            </ul>
            <p v-else class="mt-2 text-xs text-gray-500">Nenhuma urgência pendente.</p>
          </div>

          <div
            class="rounded-lg border border-gray-200 bg-white p-6"
            :class="ehPatologista ? 'border-blue-200 bg-blue-50 md:order-first' : ''"
          >
            <p class="text-sm font-medium text-gray-500">
              {{ ehPatologista ? 'Aguardando sua validação' : 'Aguardando o patologista' }}
            </p>
            <p class="mt-3 text-3xl font-semibold tracking-[-0.01em] text-gray-800">{{ formatarNumero(resumo.filas.aguardando_patologista) }}</p>
            <ul v-if="locaisAguardandoPatologista(resumo.filas).length" class="mt-2 space-y-1 text-sm">
              <li v-for="local in locaisAguardandoPatologista(resumo.filas)" :key="local.rota">
                <router-link v-if="podeAbrir(local.rota)" :to="local.rota" class="text-blue-800 underline-offset-2 hover:underline">
                  {{ local.rotulo }}: {{ local.quantidade }}
                </router-link>
                <span v-else class="text-gray-700">{{ local.rotulo }}: {{ local.quantidade }}</span>
              </li>
            </ul>
          </div>
        </div>

        <div v-for="g in GRUPOS_DE_FASES" :key="g.grupo" class="space-y-2">
          <h3 class="text-sm font-medium text-gray-500">{{ g.rotulo }}</h3>
          <div class="grid grid-cols-2 gap-3 md:grid-cols-4">
            <component
              :is="podeAbrir(rotaDaFase(fase.etapa)) ? RouterLink : 'div'"
              v-for="fase in fasesDoGrupo(resumo.filas, g.grupo)"
              :key="fase.etapa"
              v-bind="podeAbrir(rotaDaFase(fase.etapa)) ? { to: rotaDaFase(fase.etapa) } : {}"
              class="block rounded-lg border border-gray-200 bg-white p-4"
              :class="{ 'transition-colors hover:border-blue-300': podeAbrir(rotaDaFase(fase.etapa)) }"
            >
              <p class="text-sm font-medium text-gray-700">{{ fase.rotulo }}</p>
              <p class="mt-2 text-2xl font-semibold text-gray-800">
                {{ formatarNumero(fase.pendentes) }}
                <span class="text-sm font-normal text-gray-500">pendente(s)</span>
              </p>
              <p class="mt-1 flex flex-wrap gap-1 text-xs">
                <span v-if="fase.urgentes" class="selo-urgente">
                  {{ fase.urgentes }} urgente(s)
                </span>
                <span v-if="fase.aguardando_patologista" class="rounded-full bg-blue-50 px-2 py-0.5 font-medium text-blue-800 ring-1 ring-blue-200 ring-inset">
                  {{ fase.aguardando_patologista }} aguardando patologista
                </span>
              </p>
            </component>
          </div>
        </div>
      </section>

      <!-- Indicadores operacionais -->
      <section class="space-y-4">
        <h2 class="text-base font-semibold text-gray-900">Visão operacional</h2>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <Card>
            <p class="text-sm font-medium text-gray-500">
              Total de solicitações
            </p>
            <p class="mt-3 text-3xl font-semibold tracking-[-0.01em] text-gray-800">
              {{ formatarNumero(resumo.operacional.total_solicitacoes) }}
            </p>
          </Card>

          <Card>
            <p class="text-sm font-medium text-gray-500">
              Solicitações pendentes
            </p>
            <p class="mt-3 text-3xl font-semibold tracking-[-0.01em] text-gray-800">
              {{ formatarNumero(resumo.operacional.solicitacoes_pendentes) }}
            </p>
          </Card>

          <Card>
            <p class="text-sm font-medium text-gray-500">
              Solicitações atrasadas
            </p>
            <p class="mt-3 text-3xl font-semibold tracking-[-0.01em] text-red-700">
              {{ formatarNumero(resumo.operacional.solicitacoes_atrasadas) }}
            </p>
          </Card>

          <Card>
            <p class="text-sm font-medium text-gray-500">
              Aguardando complementação
            </p>
            <p class="mt-3 text-3xl font-semibold tracking-[-0.01em] text-amber-700">
              {{
                formatarNumero(
                  resumo.operacional.aguardando_complementacao
                )
              }}
            </p>
            <p class="mt-2 text-xs text-gray-500">
              Encaminhadas (IHQ, recorte, revisão, Rede Externa) que ainda não voltaram à etapa de origem.
            </p>
          </Card>
        </div>
      </section>

      <!-- Indicadores gerenciais -->
      <section class="space-y-4">
        <h2 class="text-base font-semibold text-gray-900">Indicadores gerenciais</h2>

        <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Card>
            <h3 class="font-medium text-gray-700">Tempo médio de liberação</h3>

            <p class="mt-4 text-3xl font-semibold tracking-[-0.01em] text-gray-800">
              {{
                formatarDecimal(
                  resumo.gerencial.tempo_medio_liberacao_horas,
                  ' h'
                )
              }}
            </p>

            <p class="mt-2 text-xs text-gray-500">
              Tempo médio entre recebimento da amostra
              e liberação do laudo.
            </p>
          </Card>

          <Card>
            <h3 class="font-medium text-gray-700">Cumprimento de prazo</h3>

            <p class="mt-4 text-3xl font-semibold tracking-[-0.01em] text-gray-800">
              {{
                formatarDecimal(
                  resumo.gerencial.percentual_cumprimento_prazo,
                  '%'
                )
              }}
            </p>
          </Card>

          <Card>
            <h3 class="font-medium text-gray-700">Automação de dados</h3>

            <p class="mt-4 text-3xl font-semibold tracking-[-0.01em] text-gray-800">
              {{
                formatarDecimal(
                  resumo.gerencial.percentual_automacao,
                  '%'
                )
              }}
            </p>
          </Card>

          <Card>
            <h3 class="font-medium text-gray-700">Rastreabilidade</h3>

            <p class="mt-4 text-3xl font-semibold tracking-[-0.01em] text-gray-800">
              {{
                formatarDecimal(
                  resumo.gerencial.percentual_rastreabilidade,
                  '%'
                )
              }}
            </p>
          </Card>
        </div>
      </section>

      <!-- Indicadores complementares -->
      <section class="space-y-4">
        <h2 class="text-base font-semibold text-gray-900">Qualidade do material recebido</h2>

        <div class="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Card>
            <p class="text-sm text-gray-500">
              Devoluções aguardando correção
            </p>
            <p class="mt-3 text-2xl font-semibold text-gray-800">
              {{
                formatarNumero(
                  resumo.gerencial.total_inconsistencias
                )
              }}
            </p>
          </Card>

          <Card>
            <p class="text-sm text-gray-500">
              Devoluções registradas
            </p>
            <p class="mt-3 text-2xl font-semibold text-gray-800">
              {{
                formatarNumero(
                  resumo.gerencial.total_rejeicoes
                )
              }}
            </p>
            <p v-if="resumo.gerencial.rejeicoes_por_motivo == null" class="mt-2 text-sm">Distribuição não medida.</p>
            <ul v-else-if="resumo.gerencial.rejeicoes_por_motivo.length" class="mt-2 space-y-1 text-sm">
              <li v-for="item in resumo.gerencial.rejeicoes_por_motivo" :key="item.motivo" class="flex justify-between gap-3">
                <span class="break-words">{{ item.motivo }}</span><strong>{{ formatarNumero(item.quantidade) }}</strong>
              </li>
            </ul>
            <p v-else class="mt-2 text-sm">Nenhuma devolução registrada.</p>
          </Card>

          <Card>
            <p class="text-sm text-gray-500">
              Erros de transcrição
            </p>
            <p class="mt-3 text-2xl font-semibold text-gray-800">
              {{
                formatarNumero(
                  resumo.gerencial.total_erros_transcricao
                )
              }}
            </p>
          </Card>
        </div>
      </section>

    </template>
  </div>
</template>