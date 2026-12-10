<!--
  Cassetes da Macroscopia, agrupados pela amostra do AGHU (reunião de 18/11).

  - Cada amostra (frasco) gera um ou mais cassetes: "Adicionar cassete" na própria amostra.
  - As letras são do sistema e seguem na solicitação inteira, na ordem das amostras: se a
    amostra 1 tem A e B, a amostra 2 começa em C. Remover um cassete refaz as letras.
  - Por cassete: descrição ("base direita") e fragmentos (1 a 10 ou "vários"). Coloração é do
    Processamento Técnico, nas lâminas.
  - O laudo macro é a descrição macroscópica com esta divisão em cassetes (sem campo à parte).

  Props: `modelValue` (lista de cassetes), `amostras` (do AGHU) e `disabled`.
  Evento: `update:modelValue`.
  As regras vêm de services/cassetes.ts (espelho do backend); aqui só se avisa, o backend decide.
-->
<template>
  <div class="space-y-3">
    <section
      v-for="amostra in amostrasDaLista"
      :key="String(amostra.amostra_aghu)"
      class="rounded-md border border-gray-200"
      :aria-label="`Cassetes da amostra ${amostra.amostra_aghu}`"
    >
      <header class="flex flex-wrap items-center justify-between gap-2 border-b border-gray-100 bg-gray-50 px-3 py-2">
        <p class="text-sm">
          <span class="font-medium text-gray-900">Amostra {{ amostra.amostra_aghu }}</span>
          <span v-if="amostra.id_aghu" class="ml-2 font-mono text-xs text-gray-500">{{ amostra.id_aghu }}</span>
          <span v-if="amostra.descricao" class="ml-2 text-gray-600">{{ amostra.descricao }}</span>
        </p>
        <button
          v-if="!disabled"
          type="button"
          class="rounded-md px-2 py-1 text-sm font-medium text-blue-800 hover:bg-blue-50"
          @click="adicionar(amostra.amostra_aghu)"
        >
          Adicionar cassete
        </button>
      </header>

      <p v-if="!doCassete(amostra.amostra_aghu).length" class="px-3 py-2.5 text-sm text-gray-500">Nenhum cassete nesta amostra.</p>
      <ul v-else class="divide-y divide-gray-100">
        <li
          v-for="{ c, i } in doCassete(amostra.amostra_aghu)"
          :key="i"
          class="grid grid-cols-[2.25rem_1fr] gap-x-3 gap-y-2 px-3 py-2.5 lg:grid-cols-[2.25rem_minmax(0,1fr)_11rem_auto] lg:items-center"
        >
          <span class="flex h-9 w-9 items-center justify-center rounded-md bg-blue-800 font-mono text-sm font-semibold text-white" :aria-label="`Cassete ${c.identificacao}`">
            {{ c.identificacao }}
          </span>
          <input
            :value="c.descricao"
            :disabled="disabled"
            :aria-label="`Descrição do cassete ${c.identificacao}`"
            placeholder="Descrição (ex.: base direita)"
            class="min-w-0 rounded-md border border-gray-300 bg-white px-3 py-2 disabled:bg-gray-50"
            @input="alterar(i, { descricao: valorDe($event) })"
          />
          <select
            :value="c.fragmentos_varios ? 'varios' : (c.fragmentos ?? '')"
            :disabled="disabled"
            :aria-label="`Fragmentos do cassete ${c.identificacao}`"
            class="col-start-2 rounded-md border border-gray-300 bg-white px-2 py-2 disabled:bg-gray-50 lg:col-start-auto"
            @change="definirFragmentos(i, valorDe($event))"
          >
            <option value="" disabled>Fragmentos</option>
            <option v-for="n in MAX_FRAGMENTOS" :key="n" :value="n">{{ n }} {{ n === 1 ? 'fragmento' : 'fragmentos' }}</option>
            <option value="varios">Vários (+ de 10)</option>
          </select>
          <button
            v-if="!disabled"
            type="button"
            class="col-start-2 justify-self-start text-sm text-gray-500 hover:text-red-700 lg:col-start-auto"
            @click="remover(i)"
          >Remover</button>
        </li>
      </ul>
    </section>

    <div v-if="lista.length && erros.length" class="rounded-md border border-amber-300 bg-amber-50 p-3 text-amber-900" role="alert">
      <p class="font-medium">Ajuste os cassetes para poder concluir:</p>
      <ul class="ml-5 list-disc">
        <li v-for="e in erros" :key="e">{{ e }}</li>
      </ul>
    </div>

  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { PropType } from 'vue';
import {
  MAX_FRAGMENTOS, amostrasOrdenadas, letrar, validarCassetes,
  type AmostraAghu, type Cassete,
} from '../services/cassetes';

const props = defineProps({
  modelValue: { type: Array as PropType<Cassete[] | null>, default: null },
  amostras: { type: Array as PropType<AmostraAghu[]>, default: () => [] },
  disabled: { type: Boolean, default: false },
});
const emit = defineEmits<{ (e: 'update:modelValue', lista: Cassete[]): void }>();

/** Sempre com as letras do sistema: os índices da tela são os da lista. */
const lista = computed<Cassete[]>(() => letrar(props.modelValue ?? [], props.amostras));
const amostrasDaLista = computed<AmostraAghu[]>(() => {
  const ordenadas = amostrasOrdenadas(props.amostras);
  const conhecidas = new Set(ordenadas.map((a) => String(a.amostra_aghu)));
  const orfas = [...new Set(lista.value.map((c) => c.amostra_aghu ?? '').filter((a) => !conhecidas.has(a)))];
  return [...ordenadas, ...orfas.map((a): AmostraAghu => ({ amostra_aghu: a || '?', descricao: 'Amostra não encontrada nesta solicitação' }))];
});
const erros = computed(() => validarCassetes(props.amostras, lista.value));

function doCassete(amostra: string | number): { c: Cassete; i: number }[] {
  const alvo = String(amostra);
  return lista.value.map((c, i) => ({ c, i })).filter(({ c }) => (c.amostra_aghu ?? '?') === alvo);
}

const valorDe = (e: Event): string => (e.target as HTMLInputElement).value;

function emitir(nova: Cassete[]): void {
  emit('update:modelValue', letrar(nova, props.amostras));
}
function alterar(indice: number, parte: Partial<Cassete>): void {
  emitir(lista.value.map((c, i) => (i === indice ? { ...c, ...parte } : c)));
}
function definirFragmentos(indice: number, valor: string): void {
  alterar(indice, valor === 'varios' ? { fragmentos: null, fragmentos_varios: true } : { fragmentos: Number(valor), fragmentos_varios: false });
}
function remover(indice: number): void {
  emitir(lista.value.filter((_, i) => i !== indice));
}
function adicionar(amostra: string | number): void {
  emitir([...lista.value, {
    identificacao: '', amostra_aghu: String(amostra), descricao: '', fragmentos: null, fragmentos_varios: false,
  }]);
}
</script>
