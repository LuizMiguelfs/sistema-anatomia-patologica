<!--
  Ocorrências e histórico de uma solicitação (tela do exame e "Solicitações de exames").

  - Ocorrências: devolução para correção (motivos do papel "Notificação de não conformidades"),
    material reapresentado, cancelamento e as marcações de urgência.
  - Registrar ocorrência: "Não conformidade?" Sim -> motivos do papel ("Outros" pede a explicação);
    Não -> motivo em texto. Na Recepção, antes da retirada, a não conformidade pode devolver o
    material ao setor de origem. Cancelamento: link à parte (perfil da fase atual, com motivo).
    A urgência é marcada ou retirada aqui, com confirmação.
  - Histórico de movimentações (recolhido): abertura, retirada, fases, encaminhamentos com o motivo.

  Props: `solicitacaoId`, `identificador`, `pacienteNome`, `numeroAghu`, `urgente`, `urgenciaOrigem`,
  `urgenciaMotivo`, `versao` (mude para recarregar). Evento: `alterado` depois de qualquer registro.
-->
<template>
  <section class="rounded-lg border border-gray-200 bg-white" aria-label="Ocorrências e histórico">
    <header class="flex flex-wrap items-center gap-3 px-5 pt-4" :class="semTitulo ? 'justify-end' : 'justify-between'">
      <h2 v-if="!semTitulo" class="text-base font-semibold text-gray-900">Ocorrências e histórico</h2>
      <div class="flex flex-wrap items-center gap-3">
        <UrgenciaSolicitacao
          v-if="painel"
          compacto
          :solicitacao-id="solicitacaoId"
          :identificador="identificador"
          :urgente="urgente"
          :origem="urgenciaOrigem"
          :motivo="urgenciaMotivo"
          :pode-marcar="painel.acoes.pode_marcar_urgencia"
          :pode-retirar="painel.acoes.pode_retirar_urgencia"
          @alterado="recarregar(true)"
        />
        <Button v-if="painel?.acoes.pode_registrar" variant="default" @click="abrirRegistro">
          Registrar ocorrência
        </Button>
      </div>
    </header>

    <p v-if="erro" class="mx-5 mt-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{{ erro }}</p>
    <p v-if="!painel && !erro" class="px-5 py-4 text-sm text-gray-500">Carregando ocorrências...</p>

    <template v-if="painel">
      <!-- Devolução em aberto: o que falta para a solicitação seguir -->
      <div v-if="devolucaoAberta" class="mx-5 mt-3 flex flex-wrap items-center justify-between gap-3 rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm">
        <p class="text-amber-900">
          <span class="font-medium">Aguardando o material corrigido.</span>
          Devolvida por {{ nomeDe(devolucaoAberta.criado_por) }} em {{ formatarDataHora(devolucaoAberta.criado_em) }}; a retirada fica bloqueada até a reapresentação.
        </p>
        <Button v-if="painel.acoes.pode_reapresentar" variant="primary" @click="formulario = 'reapresentacao'">Registrar material corrigido</Button>
      </div>

      <ol v-if="painel.itens.length" class="mt-2 divide-y divide-gray-100 px-5">
        <li v-for="o in painel.itens" :key="o.id" class="grid grid-cols-[0.75rem_1fr] gap-x-3 py-3 text-sm">
          <span class="mt-1.5 h-2 w-2 rounded-full" :class="corDoTipo(o)" aria-hidden="true"></span>
          <div class="min-w-0">
            <p class="flex flex-wrap items-baseline gap-x-2">
              <span class="font-medium text-gray-900">{{ tituloOcorrencia(o) }}</span>
              <span v-if="o.tipo === 'DEVOLUCAO' && !o.em_aberto && o.situacao === 'REAPRESENTADA'" class="text-xs text-green-700">
                material reapresentado
              </span>
            </p>
            <p class="text-xs text-gray-500">{{ formatarDataHora(o.criado_em) }}, {{ nomeDe(o.criado_por) }}</p>
            <ul v-if="o.motivos.length" class="mt-1.5 list-disc space-y-0.5 pl-5 text-gray-800">
              <li v-for="m in o.motivos" :key="m.codigo">
                {{ m.codigo === MOTIVO_OUTROS ? textoOutros(o) : m.rotulo }}
              </li>
            </ul>
            <p v-else-if="o.motivo" class="mt-1 text-gray-800">{{ o.motivo }}</p>
            <p v-if="o.observacao" class="mt-1 text-gray-600">Observação: {{ o.observacao }}</p>
            <p v-if="o.resolvido_em" class="mt-1 text-xs text-gray-500">
              {{ o.situacao === 'REAPRESENTADA' ? 'Reapresentada' : 'Encerrada' }} em {{ formatarDataHora(o.resolvido_em) }}<template v-if="o.resolvido_por">, {{ nomeDe(o.resolvido_por) }}</template><template v-if="o.resolucao">: {{ o.resolucao }}</template>
            </p>
          </div>
        </li>
      </ol>
      <p v-else class="px-5 py-3 text-sm text-gray-500">Nenhuma ocorrência registrada.</p>
      <p v-if="painel.acoes.pode_cancelar" class="px-5 pb-2 text-right">
        <button type="button" class="text-sm text-gray-500 underline-offset-2 hover:text-red-700 hover:underline" @click="abrirCancelamento">
          Cancelar a solicitação
        </button>
      </p>
    </template>

    <div class="mt-2 border-t border-gray-200">
      <LinhaDoTempo
        class="!rounded-none !border-0"
        :solicitacao-id="solicitacaoId"
        :versao="versaoInterna + versao"
        :inicial-aberta="false"
        sem-ocorrencias
        titulo="Histórico de movimentações"
      />
    </div>

    <!-- Registrar ocorrência: "Não conformidade?" Sim -> motivos do papel; Não -> texto livre -->
    <Modal :show="formulario === 'registro'" largura="xl" @close="fechar">
      <template #header>Registrar ocorrência</template>
      <form id="form-ocorrencia" class="space-y-5 text-sm" @submit.prevent="enviarRegistro">
        <p class="text-gray-600">
          <span class="font-mono font-medium text-gray-900">{{ identificador }}</span>
          <template v-if="numeroAghu">, solicitação AGHU <span class="font-mono">{{ numeroAghu }}</span></template>
          <template v-if="pacienteNome">, {{ formatarNome(pacienteNome) }}</template>
        </p>

        <fieldset v-if="painel?.acoes.pode_nao_conformidade">
          <legend class="mb-2 font-medium text-gray-900">Não conformidade?</legend>
          <div class="inline-flex rounded-md border border-gray-300 p-0.5" role="radiogroup">
            <label v-for="op in [{ v: true, t: 'Sim' }, { v: false, t: 'Não' }]" :key="op.t" class="escolha" :class="{ 'escolha-marcada': naoConformidade === op.v }">
              <input v-model="naoConformidade" type="radio" name="nao-conformidade" :value="op.v" class="sr-only" />
              {{ op.t }}
            </label>
          </div>
        </fieldset>

        <template v-if="naoConformidade === true">
          <fieldset>
            <legend class="mb-2 font-medium text-gray-900">Motivos <span class="font-normal text-gray-500">(marque todos que se aplicam)</span></legend>
            <div class="grid grid-cols-1 gap-x-6 gap-y-1 md:grid-cols-2">
              <label v-for="m in painel?.motivos_devolucao ?? []" :key="m.codigo" class="flex items-start gap-2.5 rounded-md px-2 py-1.5 hover:bg-gray-50">
                <input v-model="motivosMarcados" type="checkbox" :value="m.codigo" class="mt-0.5 h-4 w-4 shrink-0 accent-blue-800" />
                <span class="min-w-0">
                  <span class="text-gray-900">{{ m.rotulo }}</span>
                  <span v-if="m.orientacao" class="block text-xs text-gray-500">Solução: {{ m.orientacao }}</span>
                </span>
              </label>
            </div>
          </fieldset>
          <label v-if="motivosMarcados.includes(MOTIVO_OUTROS)" class="block">
            <span class="mb-1 block font-medium text-gray-900">Explique o motivo</span>
            <textarea v-model="outros" rows="2" :maxlength="MAX_TEXTO_OCORRENCIA" class="block w-full rounded-md border bg-white px-3 py-2"></textarea>
          </label>
          <label v-if="painel?.acoes.pode_devolver" class="flex items-start gap-2.5 rounded-md border border-gray-200 bg-gray-50 px-3 py-2.5">
            <input v-model="devolverMaterial" type="checkbox" class="mt-0.5 h-4 w-4 shrink-0 accent-blue-800" />
            <span>
              <span class="font-medium text-gray-900">Devolver o material ao setor de origem para correção</span>
              <span class="block text-gray-600">A solicitação fica na Recepção, sem poder ser retirada, até o material voltar corrigido.</span>
            </span>
          </label>
        </template>

        <label v-else-if="naoConformidade === false" class="block">
          <span class="mb-1 block font-medium text-gray-900">Motivo</span>
          <textarea v-model="descricao" rows="3" :maxlength="MAX_TEXTO_OCORRENCIA" class="block w-full rounded-md border bg-white px-3 py-2"></textarea>
        </label>

        <p v-if="erroFormulario" class="rounded-md bg-red-50 px-3 py-2 text-red-700" role="alert">{{ erroFormulario }}</p>
      </form>
      <template #footer>
        <Button variant="default" @click="fechar">Voltar</Button>
        <Button variant="primary" :loading="gravando" :disabled="naoConformidade === null" @click="enviarRegistro">
          {{ naoConformidade && devolverMaterial && painel?.acoes.pode_devolver ? 'Registrar e devolver' : 'Registrar ocorrência' }}
        </Button>
      </template>
    </Modal>

    <!-- Material corrigido -->
    <Modal :show="formulario === 'reapresentacao'" @close="fechar">
      <template #header>Material corrigido</template>
      <form class="space-y-3 text-sm" @submit.prevent="enviarReapresentacao">
        <p>O material de <strong class="font-mono">{{ identificador }}</strong> voltou corrigido? A devolução se encerra e a solicitação pode ser retirada.</p>
        <label class="block">
          <span class="mb-1 block font-medium text-gray-900">Observação <span class="font-normal text-gray-500">(opcional)</span></span>
          <textarea v-model="observacao" rows="2" :maxlength="MAX_TEXTO_OCORRENCIA" class="block w-full rounded-md border bg-white px-3 py-2"></textarea>
        </label>
        <p v-if="erroFormulario" class="rounded-md bg-red-50 px-3 py-2 text-red-700" role="alert">{{ erroFormulario }}</p>
      </form>
      <template #footer>
        <Button variant="default" @click="fechar">Voltar</Button>
        <Button variant="primary" :loading="gravando" @click="enviarReapresentacao">Registrar material corrigido</Button>
      </template>
    </Modal>

    <!-- Cancelamento -->
    <Modal :show="formulario === 'cancelamento'" @close="fechar">
      <template #header>Cancelar a solicitação</template>
      <form class="space-y-3 text-sm" @submit.prevent="enviarCancelamento">
        <p>
          Cancelar <strong class="font-mono">{{ identificador }}</strong>? A solicitação é encerrada e sai das filas.
          Para corrigir, o setor de origem abre outra solicitação no AGHU.
        </p>
        <label class="block">
          <span class="mb-1 block font-medium text-gray-900">Motivo</span>
          <textarea v-model="motivoCancelamento" rows="3" required :maxlength="MAX_TEXTO_OCORRENCIA" class="block w-full rounded-md border bg-white px-3 py-2"></textarea>
        </label>
        <p v-if="erroFormulario" class="rounded-md bg-red-50 px-3 py-2 text-red-700" role="alert">{{ erroFormulario }}</p>
      </form>
      <template #footer>
        <Button variant="default" @click="fechar">Voltar</Button>
        <Button variant="danger" :loading="gravando" :disabled="!motivoCancelamento.trim()" @click="enviarCancelamento">Cancelar a solicitação</Button>
      </template>
    </Modal>
  </section>
</template>

<script setup lang="ts">
import { nomeDe } from '../services/nomes';
import { computed, ref, watch } from 'vue';
import type { PropType } from 'vue';
import Button from './Button.vue';
import LinhaDoTempo from './LinhaDoTempo.vue';
import Modal from './Modal.vue';
import UrgenciaSolicitacao from './UrgenciaSolicitacao.vue';
import type { Ocorrencia, PainelOcorrencias } from '../services/ocorrencias';
import {
  MAX_TEXTO_OCORRENCIA, MOTIVO_OUTROS, cancelarSolicitacao, listarOcorrencias,
  problemaDoRegistro, registrarOcorrencia, registrarReapresentacao, tituloOcorrencia,
} from '../services/ocorrencias';
import { formatarDataHora, formatarNome, mensagemErro } from '../services/solicitacoes';

const props = defineProps({
  solicitacaoId: { type: Number, required: true },
  identificador: { type: String, default: '' },
  pacienteNome: { type: String, default: '' },
  numeroAghu: { type: [String, Number] as PropType<string | number | null>, default: null },
  urgente: { type: Boolean, default: false },
  urgenciaOrigem: { type: String as PropType<string | null>, default: null },
  urgenciaMotivo: { type: String as PropType<string | null>, default: null },
  versao: { type: Number, default: 0 },
  /** Sem o título (quando já está no cabeçalho de um pop-up). */
  semTitulo: { type: Boolean, default: false },
});
const emit = defineEmits(['alterado']);

const painel = ref<PainelOcorrencias | null>(null);
const erro = ref('');
/** Muda a cada registro para o histórico recarregar. */
const versaoInterna = ref(0);
const formulario = ref<'registro' | 'reapresentacao' | 'cancelamento' | null>(null);
/** Resposta a "Não conformidade?" (null até escolher). */
const naoConformidade = ref<boolean | null>(null);
const devolverMaterial = ref(true);
const descricao = ref('');
const motivosMarcados = ref<string[]>([]);
const outros = ref('');
const observacao = ref('');
const motivoCancelamento = ref('');
const erroFormulario = ref('');
const gravando = ref(false);

const devolucaoAberta = computed(() => painel.value?.itens.find((o) => o.tipo === 'DEVOLUCAO' && o.em_aberto) ?? null);

function corDoTipo(o: Ocorrencia): string {
  if (o.tipo === 'URGENCIA') return o.situacao === 'RETIRADA' ? 'bg-gray-300' : 'bg-red-600';
  if (o.tipo === 'CANCELAMENTO' || o.situacao === 'CANCELADA') return 'bg-gray-700';
  if (o.em_aberto) return 'bg-amber-500';
  return 'bg-amber-300';
}

/** "Outros" mostra o que foi escrito (gravado no resumo do motivo). */
function textoOutros(o: Ocorrencia): string {
  const parte = (o.motivo || '').split('; ').find((p) => p.startsWith('Outros:'));
  return parte || 'Outros';
}

async function recarregar(avisar = false): Promise<void> {
  erro.value = '';
  try {
    painel.value = await listarOcorrencias(props.solicitacaoId);
    versaoInterna.value += 1;
    if (avisar) emit('alterado');
  } catch (e) {
    erro.value = mensagemErro(e, 'Não foi possível carregar as ocorrências.');
  }
}

function limpar(): void {
  motivosMarcados.value = [];
  outros.value = '';
  observacao.value = '';
  motivoCancelamento.value = '';
  naoConformidade.value = null;
  devolverMaterial.value = true;
  descricao.value = '';
  erroFormulario.value = '';
}

function abrirRegistro(): void {
  limpar();
  // Depois que alguma fase registrou informação, não cabe não conformidade: só o motivo em texto.
  if (!painel.value?.acoes.pode_nao_conformidade) naoConformidade.value = false;
  formulario.value = 'registro';
}

function abrirCancelamento(): void {
  limpar();
  formulario.value = 'cancelamento';
}

function fechar(): void {
  if (gravando.value) return;
  formulario.value = null;
  limpar();
}

async function gravar(acao: () => Promise<PainelOcorrencias>): Promise<void> {
  gravando.value = true;
  erroFormulario.value = '';
  try {
    painel.value = await acao();
    versaoInterna.value += 1;
    formulario.value = null;
    limpar();
    emit('alterado');
  } catch (e) {
    erroFormulario.value = mensagemErro(e);
  } finally {
    gravando.value = false;
  }
}

async function enviarRegistro(): Promise<void> {
  if (naoConformidade.value === null || gravando.value) return;
  const registro = {
    naoConformidade: naoConformidade.value,
    motivos: motivosMarcados.value,
    outros: outros.value,
    descricao: descricao.value,
    devolverMaterial: naoConformidade.value && devolverMaterial.value && !!painel.value?.acoes.pode_devolver,
  };
  erroFormulario.value = problemaDoRegistro(registro);
  if (erroFormulario.value) return;
  await gravar(() => registrarOcorrencia(props.solicitacaoId, registro));
}

async function enviarReapresentacao(): Promise<void> {
  const id = painel.value?.acoes.devolucao_aberta_id;
  if (!id || gravando.value) return;
  await gravar(() => registrarReapresentacao(props.solicitacaoId, id, observacao.value));
}

async function enviarCancelamento(): Promise<void> {
  if (!motivoCancelamento.value.trim() || gravando.value) return;
  await gravar(() => cancelarSolicitacao(props.solicitacaoId, motivoCancelamento.value));
}

watch(() => [props.solicitacaoId, props.versao], () => { void recarregar(); }, { immediate: true });
</script>

<style scoped>
.escolha {
  cursor: pointer;
  border-radius: 0.25rem;
  padding: 0.375rem 1.25rem;
  color: var(--color-gray-700);
}
.escolha:hover {
  background: var(--color-gray-100);
}
.escolha:focus-within {
  outline: 2px solid var(--color-blue-500);
  outline-offset: 1px;
}
.escolha-marcada,
.escolha-marcada:hover {
  background: var(--color-blue-800);
  color: white;
}
</style>
