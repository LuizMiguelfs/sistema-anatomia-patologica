<!--
  Linha do tempo de uma solicitação de exame (T2.1): o que foi feito, por quem e quando,
  do primeiro ao último registro. Lê a trilha de auditoria; todos os perfis veem.

  Props: `solicitacaoId`, `versao` (mude o número para recarregar, ex.: depois de salvar) e
  `inicialAberta` (começa expandido ou recolhido).
-->
<template>
  <section class="rounded-lg border border-gray-200">
    <button
      type="button"
      class="flex w-full items-center justify-between gap-3 rounded-lg px-4 py-3 text-left text-sm font-medium text-gray-900 hover:bg-gray-50"
      :aria-expanded="aberta"
      @click="aberta = !aberta"
    >
      <span>{{ titulo || (recursoTriagem ? 'Histórico anterior à abertura' : 'Histórico da solicitação') }}<span v-if="itens.length" class="ml-2 font-normal text-gray-500">{{ itens.length }} {{ itens.length === 1 ? 'registro' : 'registros' }}</span></span>
      <ChevronDownIcon class="h-4 w-4 text-gray-500 transition-transform" :class="aberta ? 'rotate-180' : ''" />
    </button>

    <div v-if="aberta" class="border-t border-gray-200 px-4 py-4">
      <p v-if="carregando" class="text-sm text-gray-500">Carregando histórico...</p>
      <p v-else-if="erro" class="text-sm text-red-700" role="alert">{{ erro }}</p>
      <p v-else-if="!itens.length" class="text-sm text-gray-500">Nenhum registro ainda.</p>
      <ol v-else class="relative ml-2 space-y-3 border-l border-gray-200 pl-4">
        <li v-for="item in itens" :key="item.id" class="relative">
          <span class="absolute -left-[20.5px] top-1.5 h-2 w-2 rounded-full bg-blue-800 ring-4 ring-white" aria-hidden="true"></span>
          <p class="text-sm font-medium text-gray-800">{{ item.titulo }}</p>
          <p class="text-xs text-gray-500">
            {{ formatarDataHora(item.quando) }} · <span>{{ nomeDe(item.usuario) }}</span>
            <template v-if="item.detalhe"> · {{ item.detalhe }}</template>
          </p>
        </li>
      </ol>
      <p v-if="incompleta" class="mt-2 text-xs text-gray-500">Mostrando os {{ recebidos }} registros mais recentes de {{ total }}.</p>
    </div>
  </section>
</template>

<script setup lang="ts">
import { nomeDe } from '../services/nomes';
import { computed, ref, watch } from 'vue';
import { ChevronDownIcon } from '@heroicons/vue/24/outline';
import { listarHistorico, montarLinhaDoTempo, type ItemLinhaDoTempo } from '../services/historico';
import { formatarDataHora, mensagemErro } from '../services/solicitacoes';

const props = defineProps({
  solicitacaoId: { type: Number, default: 0 },
  recursoTriagem: { type: String, default: '' },
  versao: { type: Number, default: 0 },
  inicialAberta: { type: Boolean, default: true },
  /** Esconde devoluções, cancelamento e urgência (mostrados em "Ocorrências"). */
  semOcorrencias: { type: Boolean, default: false },
  /** Título do bloco (padrão: "Histórico da solicitação"). */
  titulo: { type: String, default: '' },
});

const aberta = ref(props.inicialAberta);
const itens = ref<ItemLinhaDoTempo[]>([]);
const total = ref(0);
const carregando = ref(false);
const erro = ref('');
/** Eventos recebidos da API (antes de esconder as ocorrências): diz se a lista veio cortada. */
const recebidos = ref(0);
const incompleta = computed(() => total.value > recebidos.value);
let requisicao = 0;

/** Busca o histórico; respostas antigas (troca rápida de solicitação) são descartadas. */
async function carregar(): Promise<void> {
  const id = ++requisicao;
  carregando.value = true;
  erro.value = '';
  try {
    const pagina = await listarHistorico(props.solicitacaoId, props.recursoTriagem);
    if (id !== requisicao) return;
    itens.value = montarLinhaDoTempo(pagina.itens, props.semOcorrencias);
    total.value = pagina.total;
    recebidos.value = pagina.itens.length;
  } catch (e) {
    if (id === requisicao) erro.value = mensagemErro(e, 'Não foi possível carregar o histórico.');
  } finally {
    if (id === requisicao) carregando.value = false;
  }
}

watch(() => [props.solicitacaoId, props.recursoTriagem, props.versao], carregar, { immediate: true });
</script>
