<template>
  <section class="my-4 space-y-3 rounded border p-3 text-sm" aria-label="Ocorrências">
    <h3 class="font-semibold">Ocorrências do material</h3>
    <p v-if="erro" role="alert" class="text-red-700">{{ erro }}</p>
    <p v-if="!painel && !erro">Carregando ocorrências...</p>
    <template v-if="painel">
      <p v-if="!painel.itens.length">Nenhuma ocorrência registrada.</p>
      <article v-for="item in painel.itens" :key="item.id" class="space-y-1 border-l-2 pl-3">
        <strong>{{ estados[item.situacao] || item.situacao }}</strong> · {{ item.motivo }}
        <p>{{ item.criado_por }} · {{ formatarDataHora(item.criado_em) }}</p>
        <p v-if="item.resolucao">Decisão registrada: {{ item.resolucao }}</p>
        <button v-for="acao in item.acoes" :key="acao" type="button" class="mr-3 text-paper-primary underline"
          @click="selecionar(acao, item.id)">{{ acoes[acao] }}</button>
      </article>
      <button v-for="acao in painel.novas" :key="acao" type="button" class="mr-3 text-paper-primary underline"
        @click="selecionar(acao, null)">{{ acoes[acao] }}</button>
      <form v-if="decisao" class="space-y-2 rounded bg-gray-50 p-3" @submit.prevent="registrar">
        <strong>{{ acoes[decisao.acao] }}</strong>
        <p v-if="decisao.acao === 'CANCELADA'">O cancelamento encerra este número AGHU. O setor de origem precisará emitir uma nova solicitação.</p>
        <label class="block">Motivo
          <textarea v-model.trim="motivo" required maxlength="500" class="block w-full rounded border p-2"></textarea>
        </label>
        <label v-if="decisao.acao === 'DEVOLVIDA'" class="block">Explicação adicional (opcional)
          <textarea v-model.trim="explicacao" maxlength="500" class="block w-full rounded border p-2"></textarea>
        </label>
        <button class="mr-4 rounded bg-paper-primary px-3 py-2 text-white" :disabled="ocupado || !motivo">Confirmar</button>
        <button type="button" :disabled="ocupado" @click="decisao = null">Voltar</button>
      </form>
    </template>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue';
import api from '../services/api';
import { formatarDataHora, mensagemErro } from '../services/solicitacoes';

const props = defineProps<{ numero: string | number }>();
const emit = defineEmits<{ bloqueio: [boolean]; alterado: [] }>();
interface Item {
  id: number; situacao: string; motivo: string; criado_por: string; criado_em: string;
  resolucao: string | null; acoes: string[];
}
interface Painel { itens: Item[]; novas: string[]; bloqueia_abertura: boolean }
const painel = ref<Painel | null>(null);
const decisao = ref<{ acao: string; id: number | null } | null>(null);
const motivo = ref('');
const explicacao = ref('');
const erro = ref('');
const ocupado = ref(false);
const acoes: Record<string, string> = {
  ABERTA: 'Registrar não conformidade', RECUSADA: 'Recusar antes do aceite', REAPRESENTADA: 'Registrar reapresentação',
  RESOLVIDA: 'Resolver', DEVOLVIDA: 'Devolver ao setor de origem', CANCELADA: 'Cancelar solicitação',
};
const estados: Record<string, string> = {
  ABERTA: 'Não conformidade aberta', RECUSADA: 'Recusada antes do aceite', REAPRESENTADA: 'Reapresentada',
  RESOLVIDA: 'Resolvida', DEVOLVIDA: 'Devolvida', CANCELADA: 'Cancelada',
};
const url = `/api/solicitacoes/aghu/${props.numero}/ocorrencias`;
function atualizar(dados: Painel) {
  painel.value = dados;
  emit('bloqueio', dados.bloqueia_abertura);
}
function selecionar(acao: string, id: number | null) {
  decisao.value = { acao, id };
  motivo.value = '';
  explicacao.value = '';
  erro.value = '';
}
onMounted(async () => {
  try { atualizar((await api.get<Painel>(url)).data); }
  catch (e) { erro.value = mensagemErro(e); }
});
async function registrar() {
  if (!decisao.value || ocupado.value) return;
  ocupado.value = true;
  erro.value = '';
  try {
    atualizar((await api.post<Painel>(url, {
      situacao: decisao.value.acao, ocorrencia_id: decisao.value.id, motivo: motivo.value, explicacao: explicacao.value,
    })).data);
    decisao.value = null;
    emit('alterado');
  } catch (e) { erro.value = mensagemErro(e); }
  finally { ocupado.value = false; }
}
</script>
