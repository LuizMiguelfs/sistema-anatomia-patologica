<!--
  Fila de uma fase do setor (MVP): Macroscopia, Congelação, Processamento Técnico, IHQ,
  Microscopia e Revisão de Lâmina. A etapa vem de `route.meta.etapa`.

  - Mostra só as solicitações que estão nesta fase agora: urgentes no topo e, dentro de cada
    prioridade, da data da solicitação mais antiga para a mais recente (pedido no AGHU ou, sem
    ele, a abertura no SAP). O alerta conta as urgentes que aguardam na fila toda.
  - Abaixo, na mesma lista, as concluídas nos últimos dias, ainda editáveis.
  - Clicar em "Abrir" mostra o formulário; só o perfil responsável edita.
-->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center gap-x-6 gap-y-1 text-sm text-gray-600">
      <span><strong class="text-gray-800">{{ pendentes }}</strong> pendente(s) nesta página</span>
      <span v-if="definicao">Edita: <strong class="text-gray-800">{{ quemEdita }}</strong></span>
      <span v-if="definicao">Conclui: <strong class="text-gray-800">{{ quemConclui }}</strong></span>
    </div>

    <AlertaUrgencia :alerta="alerta" :onde="`na fila de ${definicao?.rotulo ?? 'esta fase'}`" :demonstracao="demonstracao" />

    <!-- Filtros -->
    <div class="grid grid-cols-1 gap-3 rounded-lg border border-gray-200 bg-white p-4 md:grid-cols-12">
      <input
        v-model="filtros.busca"
        class="rounded border p-2 text-sm md:col-span-6"
        placeholder="Prontuário, código AGHU ou código interno"
        @keyup.enter="buscarPagina(1)"
      />
      <input v-if="etapa === 'MACROSCOPIA'" v-model.trim="filtros.responsavel" aria-label="Filtrar por responsável" placeholder="Login do responsável" class="rounded border p-2 text-sm md:col-span-4" @keyup.enter="buscarPagina(1)" />
      <select v-model="filtros.tipo_exame" class="rounded border p-2 text-sm md:col-span-4" aria-label="Tipo de exame">
        <option value="">Todos os tipos de exame</option>
        <option v-for="t in TIPOS_EXAME" :key="t.valor" :value="t.valor">{{ t.rotulo }}</option>
      </select>
      <div class="flex gap-2 md:col-span-2">
        <Button variant="primary" :loading="carregando" @click="buscarPagina(1)">Buscar</Button>
      </div>
    </div>

    <p v-if="erro" class="rounded bg-red-50 p-3 text-sm text-red-700" role="alert">{{ erro }}</p>

    <div class="w-full overflow-x-auto rounded-lg border border-gray-200 bg-white">
      <table class="w-full text-left">
        <thead>
          <tr class="border-b border-gray-200 bg-gray-50 text-xs font-semibold uppercase tracking-wider text-gray-500">
            <th class="px-3 py-2">Situação</th>
            <th class="px-3 py-2">Código interno</th>
            <th class="px-3 py-2">Código AGHU</th>
            <th class="px-3 py-2">Paciente</th>
            <th class="px-3 py-2">Prontuário</th>
            <th class="px-3 py-2">Exame</th>
            <th class="px-3 py-2">Amostras</th>
            <th class="px-3 py-2">Solicitado em</th>
            <th class="px-3 py-2">Na fase desde</th>
            <th class="px-3 py-2"></th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
          <tr v-if="carregando"><td colspan="10" class="px-3 py-4 text-center text-sm text-gray-500">Carregando...</td></tr>
          <tr v-else-if="!itens.length"><td colspan="10" class="px-3 py-6 text-center text-sm text-gray-500">Nenhuma solicitação nesta fase.</td></tr>
          <tr
            v-for="item in itens"
            v-else
            :key="item.id"
            class="align-top text-sm text-gray-700"
            :class="!item.pendente ? 'bg-gray-50 text-gray-500' : item.urgente ? 'bg-red-50/60' : 'hover:bg-gray-50'"
          >
            <td class="px-3 py-3">
              <span v-if="!item.pendente" class="whitespace-nowrap rounded bg-green-100 px-2 py-0.5 text-xs font-medium text-green-800">Concluída</span>
              <span v-else-if="item.situacao_fase === 'RASCUNHO'" class="whitespace-nowrap rounded bg-blue-100 px-2 py-0.5 text-xs font-medium text-blue-800">Rascunho salvo</span>
              <span v-else class="whitespace-nowrap rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">Pendente</span>
              <span v-if="item.urgente && item.pendente" class="ml-1 whitespace-nowrap rounded bg-red-600 px-1.5 py-0.5 text-[11px] font-bold uppercase text-white" :title="origemDaUrgencia(item.urgencia_origem, item.urgencia_motivo)">Urgente</span>
              <span v-if="item.urgente && item.pendente" class="mt-1 block max-w-[14rem] text-xs text-red-800">{{ origemDaUrgencia(item.urgencia_origem, item.urgencia_motivo) }}</span>
              <span v-if="!item.pendente && item.editavel_ate" class="mt-1 block text-xs">editável até {{ formatarDataHora(item.editavel_ate) }}</span>
            </td>
            <td class="px-3 py-3 whitespace-nowrap font-mono font-semibold">{{ item.identificador_interno }}</td>
            <td class="px-3 py-3 font-mono">{{ item.solicitacao_aghu }}</td>
            <td class="px-3 py-3">{{ item.paciente_nome }}</td>
            <td class="px-3 py-3 font-mono">{{ item.prontuario_aghu || '—' }}</td>
            <td class="px-3 py-3">{{ item.tipo_exame }}</td>
            <td class="px-3 py-3">
              <span class="font-semibold">{{ item.qtd_amostras }}</span>
              <span class="block text-xs text-gray-500">{{ item.descricao_amostras || 'Sem descrição no AGHU' }}</span>
            </td>
            <td class="px-3 py-3 whitespace-nowrap">
              <template v-if="item.pedido_aghu_em">{{ formatarDataAghu(item.pedido_aghu_em) }}</template>
              <template v-else>
                {{ formatarDataHora(item.data_solicitacao) }}
                <span class="block text-xs text-gray-500">sem pedido no AGHU: abertura no SAP</span>
              </template>
            </td>
            <td class="px-3 py-3 whitespace-nowrap">
              <template v-if="item.pendente">{{ formatarDataHora(item.entrou_em) }}</template>
              <template v-else>concluída em {{ formatarDataHora(item.concluido_em) }}</template>
            </td>
            <td class="px-3 py-3 text-right">
              <template v-if="item.pendente">
                <p>{{ item.responsavel || 'Sem responsável atribuído' }}</p>
                <form v-if="etapa === 'MACROSCOPIA' && auth.role === 'RESIDENTE'" class="my-2 flex gap-2" @submit.prevent="atribuir(item.id)">
                  <input v-model.trim="destinos[item.id]" required aria-label="Login do residente" placeholder="Login do residente" class="rounded border px-2" />
                  <button class="text-paper-primary">Atribuir</button>
                </form>
                <button v-else-if="auth.role && definicao?.salvar.includes(auth.role) && auth.user?.username && item.responsavel !== auth.user.username"
                  class="text-paper-primary" @click="atribuir(item.id, auth.user.username)">Assumir exame</button>
              </template>
              <Button variant="primary" @click="abrir(item.id)">Abrir</Button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="total > limite" class="flex items-center justify-between text-sm">
      <Button :disabled="pagina === 1 || carregando" @click="buscarPagina(pagina - 1)">Anterior</Button>
      <span>Página {{ pagina }} de {{ Math.ceil(total / limite) }}</span>
      <Button :disabled="pagina * limite >= total || carregando" @click="buscarPagina(pagina + 1)">Próxima</Button>
    </div>
    <p class="text-xs text-gray-500">
      Concluídas ficam nesta lista por {{ definicao?.dias_edicao_apos_conclusao ?? 6 }} dias para edição e depois saem.
    </p>

    <FormularioFase
      :show="solicitacaoAberta !== null"
      :etapa="etapa"
      :solicitacao-id="solicitacaoAberta"
      :dias-edicao="definicao?.dias_edicao_apos_conclusao ?? 6"
      @close="solicitacaoAberta = null"
      @alterado="carregar"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import api from '../services/api';
import { useAuthStore } from '../stores/auth';
import AlertaUrgencia from '../components/AlertaUrgencia.vue';
import Button from '../components/Button.vue';
import FormularioFase from '../components/FormularioFase.vue';
import type { DefinicaoFase, ItemFila } from '../services/fases';
import { listarFases, listarFila } from '../services/fases';
import { consultarPermissoes } from '../services/permissoes';
import { TIPOS_EXAME, formatarDataAghu, formatarDataHora, mensagemErro } from '../services/solicitacoes';
import type { AlertaUrgencia as Alerta } from '../services/urgencia';
import { origemDaUrgencia } from '../services/urgencia';
import { rotuloPerfil } from '../services/usuarios';

const auth = useAuthStore();
const destinos = reactive<Record<number, string>>({});
async function atribuir(id: number, login = destinos[id]): Promise<void> {
  try {
    await api.put(`/api/fases/${etapa.value}/solicitacoes/${id}/responsavel`, { login });
    destinos[id] = '';
    await carregar();
  } catch (e) { erro.value = mensagemErro(e); }
}

const route = useRoute();
const etapa = computed(() => String(route.meta.etapa || ''));

const definicoes = ref<DefinicaoFase[]>([]);
const definicao = computed(() => definicoes.value.find((d) => d.etapa === etapa.value) ?? null);
const quemEdita = computed(() => (definicao.value?.salvar ?? []).map(rotuloPerfil).join(', '));
const quemConclui = computed(() => (definicao.value?.concluir ?? []).map(rotuloPerfil).join(', '));

const filtros = reactive({ busca: '', tipo_exame: '', responsavel: '' });
const itens = ref<ItemFila[]>([]);
const limite = 100;
const pagina = ref(1);
const total = ref(0);
let consulta = 0;
function buscarPagina(numero: number) {
  pagina.value = numero;
  carregar();
}
const carregando = ref(false);
const erro = ref('');
const solicitacaoAberta = ref<number | null>(null);
const pendentes = computed(() => itens.value.filter((i) => i.pendente).length);
const alerta = ref<Alerta | null>(null);
/** Ambiente de demonstração (AGHU simulado): o alerta avisa que os dados são fictícios. */
const demonstracao = ref(false);
consultarPermissoes().then((p) => { demonstracao.value = p.simulacao_disponivel; }).catch(() => { demonstracao.value = false; });

/** Carrega a fila da fase com os filtros. */
async function carregar(): Promise<void> {
  if (!etapa.value) return;
  const atual = ++consulta;
  carregando.value = true;
  erro.value = '';
  try {
    if (!definicoes.value.length) definicoes.value = await listarFases();
    if (atual !== consulta) return;
    const resultado = await listarFila(etapa.value, filtros, pagina.value, limite);
    if (atual !== consulta) return;
    itens.value = resultado.items;
    total.value = resultado.total;
    alerta.value = resultado.alerta_urgencia ?? null;
  } catch (e) {
    if (atual === consulta) erro.value = mensagemErro(e, 'Não foi possível carregar a fila.');
  } finally {
    if (atual === consulta) carregando.value = false;
  }
}

/** Abre o formulário da solicitação. */
function abrir(id: number): void {
  solicitacaoAberta.value = id;
}

watch(etapa, () => {
  solicitacaoAberta.value = null;
  Object.assign(filtros, { busca: '', tipo_exame: '', responsavel: '' });
  buscarPagina(1);
}, { immediate: true });
</script>
