<!--
  Fila de uma fase do setor (MVP): Macroscopia, Congelação, Processamento Técnico, IHQ,
  Microscopia e Revisão de Lâmina. A etapa vem de `route.meta.etapa`.

  - Mostra só as solicitações que estão nesta fase agora: urgentes no topo e, dentro de cada
    prioridade, da data da solicitação mais antiga para a mais recente (pedido no AGHU ou, sem
    ele, a abertura no SAP). O alerta conta as urgentes que aguardam na fila toda.
  - Etiquetas: "Aguardando validação" (pré-laudo salvo, falta o patologista) e, depois de concluída
    nesta fase, "Aguardando liberação" / "Laudo liberado" até o arquivamento (ações na tela do exame).
  - Abaixo, na mesma lista, as concluídas nos últimos dias, ainda editáveis.
  - Filtro de tipo de exame só onde passa mais de um tipo (Processamento Técnico).
  - "Abrir" leva à tela do exame (views/Exame.vue) já no formulário desta fase; só o perfil
    responsável edita. Uma IHQ pedida na Microscopia aparece aqui e também na fila do IHQ.
-->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <p class="text-sm text-gray-600">
        <span class="font-semibold text-gray-900">{{ pendentes }}</span> {{ pendentes === 1 ? 'pendente' : 'pendentes' }} nesta página
      </p>
      <DistribuicaoMacroscopia v-if="distribuiNaMacro && profissionais.length" :etapa="etapa" :profissionais="profissionais" @distribuido="aoDistribuir" />
    </div>
    <p v-if="avisoDistribuicao" class="rounded-md border border-green-200 bg-green-50 px-4 py-2.5 text-sm text-green-800" role="status">{{ avisoDistribuicao }}</p>

    <AlertaUrgencia :alerta="alerta" :onde="`na fila de ${definicao?.rotulo ?? 'esta fase'}`" />

    <!-- Filtros -->
    <div class="grid grid-cols-1 gap-3 rounded-lg border border-gray-200 bg-white p-4 md:grid-cols-12">
      <input
        v-model="filtros.busca"
        class="rounded-md border bg-white px-3 py-2 text-sm"
        :class="filtroTipo || etapa === 'MACROSCOPIA' ? 'md:col-span-6' : 'md:col-span-10'"
        placeholder="Prontuário, código AGHU ou código interno"
        @keyup.enter="buscarPagina(1)"
      />
      <select v-if="etapa === 'MACROSCOPIA'" v-model="filtros.responsavel" aria-label="Filtrar por responsável" class="rounded-md border bg-white px-3 py-2 text-sm md:col-span-4" @change="buscarPagina(1)">
        <option value="">Todos os responsáveis</option>
        <option v-for="p in profissionais" :key="p.login" :value="p.login">{{ formatarNome(p.nome) }}</option>
      </select>
      <select v-if="filtroTipo" v-model="filtros.tipo_exame" class="rounded-md border bg-white px-3 py-2 text-sm md:col-span-4" aria-label="Tipo de exame">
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
          <tr class="border-b border-gray-200 bg-gray-50 text-left text-xs font-medium text-gray-500">
            <th class="px-3 py-2.5">Situação</th>
            <th class="px-3 py-2.5">Exame</th>
            <th class="px-3 py-2.5">Paciente</th>
            <th class="px-3 py-2.5">Amostras</th>
            <th class="px-3 py-2.5">Solicitado em</th>
            <th class="px-3 py-2.5">Responsável</th>
            <th class="px-3 py-2.5"><span class="sr-only">Ações</span></th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
          <tr v-if="carregando"><td colspan="7" class="px-3 py-4 text-center text-sm text-gray-500">Carregando...</td></tr>
          <tr v-else-if="!itens.length"><td colspan="7" class="px-3 py-6 text-center text-sm text-gray-500">Nenhuma solicitação nesta fase.</td></tr>
          <tr
            v-for="item in itens"
            v-else
            :key="item.id"
            class="align-top text-sm text-gray-700"
            :class="!item.pendente ? 'bg-gray-50 text-gray-500' : item.urgente ? 'linha-urgente hover:bg-gray-50' : 'hover:bg-gray-50'"
          >
            <td class="px-3 py-3">
              <span v-if="item.aguardando_liberacao && item.status === 'LAUDO_LIBERADO'" class="etiqueta border-green-200 bg-green-50 text-green-800">Laudo liberado</span>
              <span v-else-if="item.aguardando_liberacao" class="etiqueta border-blue-200 bg-blue-50 text-blue-800">Aguardando liberação</span>
              <span v-else-if="!item.pendente" class="etiqueta border-green-200 bg-green-50 text-green-800">Concluída</span>
              <span v-else-if="item.etapa_atual !== etapa" class="etiqueta border-dab-100 bg-dab-50 text-dab-700"
                :title="`O exame continua em ${rotuloEtapa(item.etapa_atual)}`">Pedida na {{ rotuloEtapa(item.etapa_atual) }}</span>
              <span v-else-if="item.aguardando_validacao" class="etiqueta border-blue-800 bg-blue-800 text-white">Aguardando validação</span>
              <span v-else-if="item.situacao_fase === 'RASCUNHO'" class="etiqueta border-blue-200 bg-blue-50 text-blue-800">Rascunho salvo</span>
              <span v-else class="etiqueta border-gray-300 bg-white text-gray-700">Pendente</span>
              <span v-if="item.urgente && item.pendente" class="selo-urgente mt-1.5 flex w-fit" :title="origemDaUrgencia(item.urgencia_origem, item.urgencia_motivo)">Urgente</span>
              <span v-if="!item.pendente && item.editavel_ate" class="mt-1 block text-xs">editável até {{ formatarDataHora(item.editavel_ate) }}</span>
            </td>
            <td class="whitespace-nowrap px-3 py-3">
              <span class="block font-mono font-semibold text-gray-900">{{ item.identificador_interno }}</span>
              <span class="block text-xs text-gray-500">{{ item.tipo_exame }}</span>
            </td>
            <td class="min-w-[9rem] px-3 py-3">
              <span class="block text-gray-900">{{ formatarNome(item.paciente_nome) }}</span>
              <span class="block text-xs text-gray-500">Prontuário <span class="font-mono">{{ item.prontuario_aghu || '—' }}</span></span>
            </td>
            <td class="min-w-[12rem] max-w-[18rem] px-3 py-3">
              <ListaAmostras :amostras="item.amostras ?? []" :quantidade="item.qtd_amostras" />
            </td>
            <td class="whitespace-nowrap px-3 py-3">
              <span class="block text-gray-900">
                <template v-if="item.pedido_aghu_em">{{ formatarDataAghu(item.pedido_aghu_em) }}</template>
                <template v-else><span title="Sem pedido no AGHU: vale a abertura no SAP">{{ formatarDataHora(item.data_solicitacao) }}</span></template>
              </span>
              <span class="block text-xs text-gray-500">
                <template v-if="item.pendente"><span :title="`Na fase desde ${formatarDataHora(item.entrou_em)}`">Na fase {{ formatarDiaHora(item.entrou_em) }}</span></template>
                <template v-else>Concluída {{ formatarDiaHora(item.concluido_em) }}</template>
              </span>
            </td>
            <td class="px-3 py-3">
              <template v-if="item.pendente">
                <!-- Macroscopia: quem trabalha na fase distribui os exames entre os colegas -->
                <select
                  v-if="distribuiNaMacro"
                  :value="item.responsavel && ehProfissional(item.responsavel) ? item.responsavel : ''"
                  :aria-label="`Responsável por ${item.identificador_interno}`"
                  class="w-48 rounded-md border bg-white px-2 py-1.5 text-sm"
                  :class="item.responsavel && ehProfissional(item.responsavel) ? 'text-gray-900' : 'text-gray-500'"
                  :disabled="atribuindo === item.id"
                  @change="atribuir(item.id, ($event.target as HTMLSelectElement).value)"
                >
                  <option value="" disabled>Escolher responsável</option>
                  <option v-for="p in profissionais" :key="p.login" :value="p.login">{{ formatarNome(p.nome) }}</option>
                </select>
                <span v-else class="block whitespace-nowrap" :class="item.responsavel ? 'text-gray-900' : 'text-gray-400'">{{ nomeDoResponsavel(item.responsavel) }}</span>
                <button v-if="!distribuiNaMacro && auth.role && definicao?.salvar.includes(auth.role) && auth.user?.username && item.responsavel !== auth.user.username"
                  class="whitespace-nowrap text-xs font-medium text-blue-800 hover:underline" @click="assumir(item)">{{ item.responsavel ? 'Substituir' : 'Assumir' }}</button>
              </template>
            </td>
            <td class="px-3 py-3 text-right">
              <Button :variant="item.pendente ? 'primary' : 'default'" @click="abrir(item.id)">Abrir</Button>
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


    <!-- Substituir: o exame já está com alguém -->
    <Modal :show="substituicao !== null" @close="substituicao = null">
      <template #header>Substituir responsável</template>
      <p v-if="substituicao" class="text-sm text-gray-700">
        O exame <span class="font-mono font-medium text-gray-900">{{ substituicao.identificador_interno }}</span> está com
        <span class="font-medium text-gray-900">{{ nomeDoResponsavel(substituicao.responsavel) }}</span>.
        Você passa a ser o responsável por ele.
      </p>
      <template #footer>
        <Button variant="default" @click="substituicao = null">Voltar</Button>
        <Button variant="primary" :loading="atribuindo !== null" @click="confirmarSubstituicao">Substituir</Button>
      </template>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import { nomeDe } from '../services/nomes';
import { computed, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import api from '../services/api';
import { useAuthStore } from '../stores/auth';
import AlertaUrgencia from '../components/AlertaUrgencia.vue';
import Button from '../components/Button.vue';
import ListaAmostras from '../components/ListaAmostras.vue';
import type { DefinicaoFase, ItemFila, Profissional, ResultadoDistribuicao } from '../services/fases';
import DistribuicaoMacroscopia from '../components/DistribuicaoMacroscopia.vue';
import Modal from '../components/Modal.vue';
import { listarFases, listarFila, listarResponsaveis } from '../services/fases';
import { TIPOS_EXAME, formatarDataAghu, formatarDataHora, formatarDiaHora, formatarNome, mensagemErro, rotuloEtapa } from '../services/solicitacoes';
import type { AlertaUrgencia as Alerta } from '../services/urgencia';
import { origemDaUrgencia } from '../services/urgencia';

const auth = useAuthStore();
const atribuindo = ref<number | null>(null);
async function atribuir(id: number, login: string): Promise<void> {
  if (!login) return;
  atribuindo.value = id;
  try {
    await api.put(`/api/fases/${etapa.value}/solicitacoes/${id}/responsavel`, { login });
    await carregar();
  } catch (e) {
    erro.value = mensagemErro(e);
    await carregar();
  } finally {
    atribuindo.value = null;
  }
}

/** "Assumir" um exame sem responsável é direto; "Substituir" quem já está com ele pede confirmação. */
const substituicao = ref<ItemFila | null>(null);
function assumir(item: ItemFila): void {
  const login = auth.user?.username;
  if (!login) return;
  if (item.responsavel) substituicao.value = item;
  else atribuir(item.id, login);
}
async function confirmarSubstituicao(): Promise<void> {
  const item = substituicao.value;
  const login = auth.user?.username;
  if (!item || !login) return;
  await atribuir(item.id, login);
  substituicao.value = null;
}

/** Na Macroscopia, os exames são divididos entre o pessoal da fase: escolhe-se o responsável numa lista. */
const profissionais = ref<Profissional[]>([]);
const distribuiNaMacro = computed(() => etapa.value === 'MACROSCOPIA' && !!auth.role && !!definicao.value?.salvar.includes(auth.role));
const ehProfissional = (login: string) => profissionais.value.some((p) => p.login === login);
function nomeDoResponsavel(login?: string | null): string {
  if (!login) return '—';
  const p = profissionais.value.find((x) => x.login === login);
  return p ? formatarNome(p.nome) : nomeDe(login);
}
const avisoDistribuicao = ref('');
function aoDistribuir(r: ResultadoDistribuicao): void {
  const partes = r.por_responsavel.filter((p) => p.recebidos).map((p) => `${formatarNome(p.nome)} +${p.recebidos}`);
  avisoDistribuicao.value = `${r.distribuidos} ${r.distribuidos === 1 ? 'exame distribuído' : 'exames distribuídos'}: ${partes.join(', ')}.`;
  carregar();
}

async function carregarProfissionais(): Promise<void> {
  profissionais.value = [];
  if (etapa.value !== 'MACROSCOPIA') return;
  try {
    profissionais.value = await listarResponsaveis(etapa.value);
  } catch {
    profissionais.value = [];
  }
}

const route = useRoute();
const etapa = computed(() => String(route.meta.etapa || ''));

const definicoes = ref<DefinicaoFase[]>([]);
const definicao = computed(() => definicoes.value.find((d) => d.etapa === etapa.value) ?? null);
/** Só no Processamento Técnico passa mais de um tipo de exame; nas outras filas o filtro não separa nada. */
const filtroTipo = computed(() => etapa.value === 'PROCESSAMENTO');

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
const pendentes = computed(() => itens.value.filter((i) => i.pendente).length);
const alerta = ref<Alerta | null>(null);
/** Ambiente de demonstração (AGHU simulado): o alerta avisa que os dados são fictícios. */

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

const router = useRouter();
/** Abre a tela do exame já no formulário desta fase. */
function abrir(id: number): void {
  router.push({ name: 'Exame', params: { id }, query: { fase: etapa.value } });
}

watch(etapa, () => {
  Object.assign(filtros, { busca: '', tipo_exame: '', responsavel: '' });
  avisoDistribuicao.value = '';
  buscarPagina(1);
  carregarProfissionais();
}, { immediate: true });
</script>
