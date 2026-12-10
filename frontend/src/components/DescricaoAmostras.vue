<!--
  Descrição macroscópica por amostra, em cards com máscara (HC5 RF015; reunião de 18/11).

  - Um card por amostra da solicitação, até três por linha, todos da mesma altura.
  - Cada card já vem com a máscara do material (biópsia, próstata, pólipo, peça...) e com o que
    veio do AGHU; só o que costuma mudar fica para digitar. A prévia mostra o texto pronto.
  - A quantidade de fragmentos não é digitada aqui: vem dos cassetes da amostra.
  - Trocar a máscara recomeça os campos do card.
  - Amostra sem descrição sai como "idem" no laudo (o setor descreve tudo na primeira).

  Props: `modelValue` (cards), `amostras` (do AGHU), `cassetes` (do formulário), `mascaras` (da API) e `disabled`.
-->
<template>
  <div class="grid auto-rows-fr grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
    <article
      v-for="(card, i) in cards"
      :key="card.amostra_aghu ?? `geral-${i}`"
      class="flex min-w-0 flex-col rounded-lg border bg-white"
      :class="pronto(card) ? 'border-gray-200' : 'border-dashed border-gray-300'"
      :aria-label="tituloCard(card)"
    >
      <header class="border-b border-gray-100 px-3 pb-2 pt-2.5">
        <p class="flex items-baseline gap-2 text-sm">
          <span class="font-medium text-gray-900">{{ tituloCard(card) }}</span>
          <span v-if="amostra(card)?.id_aghu" class="font-mono text-xs text-gray-500">{{ amostra(card)?.id_aghu }}</span>
        </p>
        <p class="truncate text-xs text-gray-600" :title="amostra(card)?.descricao ?? ''">
          {{ amostra(card)?.descricao || (card.amostra_aghu ? 'Sem descrição no AGHU' : 'Descrição registrada antes das máscaras') }}
        </p>
      </header>

      <div class="flex flex-1 flex-col gap-2.5 px-3 py-2.5">
        <label class="block text-xs">
          <span class="mb-0.5 block text-gray-500">Máscara</span>
          <select
            :value="card.mascara"
            :disabled="disabled"
            :aria-label="`Máscara de ${tituloCard(card)}`"
            class="w-full rounded-md border border-gray-300 bg-white px-2 py-1.5 text-sm disabled:bg-gray-50"
            @change="trocarMascara(i, ($event.target as HTMLSelectElement).value)"
          >
            <option v-for="m in mascaras" :key="m.codigo" :value="m.codigo">{{ m.nome }}</option>
          </select>
        </label>

        <p v-if="usaQuantidade(mascaraDe(card))" class="text-xs text-gray-500">
          Fragmentos:
          <span :class="qtd(card) === null ? 'text-amber-800' : 'font-medium text-gray-900'">{{ qtd(card) ?? 'registre nos cassetes' }}</span>
        </p>
        <div class="grid grid-cols-2 gap-2">
          <label
            v-for="campo in mascaraDe(card)?.campos ?? []"
            :key="campo.nome"
            class="block min-w-0 text-xs"
            :class="{ 'col-span-2': campo.tipo === 'texto_longo' || campo.nome === 'complemento' || campo.nome === 'achado' || campo.do_aghu }"
          >
            <span class="mb-0.5 block truncate text-gray-500">{{ campo.rotulo }}<span v-if="campo.obrigatorio && !disabled" class="text-red-600"> *</span></span>
            <select
              v-if="campo.tipo === 'opcao'"
              :value="card.valores[campo.nome] ?? ''"
              :disabled="disabled"
              :aria-label="`${campo.rotulo} — ${tituloCard(card)}`"
              class="w-full rounded-md border border-gray-300 bg-white px-2 py-1.5 text-sm disabled:bg-gray-50"
              @change="alterar(i, campo.nome, ($event.target as HTMLSelectElement).value)"
            >
              <option v-for="o in campo.opcoes" :key="o" :value="o">{{ o }}</option>
            </select>
            <textarea
              v-else-if="campo.tipo === 'texto_longo'"
              :value="String(card.valores[campo.nome] ?? '')"
              :disabled="disabled"
              rows="4"
              :aria-label="`${campo.rotulo} — ${tituloCard(card)}`"
              class="w-full rounded-md border border-gray-300 bg-white px-2 py-1.5 text-sm disabled:bg-gray-50"
              @input="alterar(i, campo.nome, ($event.target as HTMLTextAreaElement).value)"
            ></textarea>
            <input
              v-else
              :value="card.valores[campo.nome] ?? ''"
              :type="campo.tipo === 'numero' ? 'number' : 'text'"
              :min="campo.tipo === 'numero' ? 1 : undefined"
              :placeholder="campo.exemplo ? `ex.: ${campo.exemplo}` : ''"
              :disabled="disabled"
              :aria-label="`${campo.rotulo} — ${tituloCard(card)}`"
              class="w-full rounded-md border border-gray-300 bg-white px-2 py-1.5 text-sm placeholder:text-gray-400 disabled:bg-gray-50"
              @input="alterar(i, campo.nome, ($event.target as HTMLInputElement).value, campo.tipo === 'numero')"
            />
          </label>
        </div>
      </div>

      <footer class="mt-auto border-t border-gray-100 px-3 py-2 text-xs">
        <p v-if="pronto(card)" class="line-clamp-3 text-gray-700" :title="texto(card)">{{ texto(card) }}</p>
        <p v-else-if="algumaPronta" class="text-gray-500">
          Sai como "idem" no laudo.<template v-if="!disabled"> Para descrever: {{ falta(card).join(', ').toLowerCase() }}.</template>
        </p>
        <p v-else class="text-amber-800">Falta: {{ falta(card).join(', ').toLowerCase() }}.</p>
      </footer>
    </article>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { PropType } from 'vue';
import type { AmostraAghu } from '../services/cassetes';
import type { Cassete } from '../services/cassetes';
import {
  MASCARA_LIVRE, faltando, quantidadeDaAmostra, textoDoCard, usaQuantidade, valoresIniciais, type CardMacro, type Mascara,
} from '../services/mascaras';

const props = defineProps({
  modelValue: { type: Array as PropType<CardMacro[] | null>, default: null },
  amostras: { type: Array as PropType<AmostraAghu[]>, default: () => [] },
  cassetes: { type: Array as PropType<Cassete[]>, default: () => [] },
  mascaras: { type: Array as PropType<Mascara[]>, default: () => [] },
  disabled: { type: Boolean, default: false },
});
const emit = defineEmits<{ (e: 'update:modelValue', cards: CardMacro[]): void }>();

const cards = computed<CardMacro[]>(() => props.modelValue ?? []);
const porCodigo = computed(() => new Map(props.mascaras.map((m) => [m.codigo, m])));
const mascaraDe = (card: CardMacro) => porCodigo.value.get(card.mascara) ?? porCodigo.value.get(MASCARA_LIVRE);
const amostra = (card: CardMacro) => props.amostras.find((a) => String(a.amostra_aghu) === card.amostra_aghu);
const tituloCard = (card: CardMacro) => (card.amostra_aghu ? `Amostra ${card.amostra_aghu}` : 'Descrição geral');
const qtd = (card: CardMacro) => quantidadeDaAmostra(props.cassetes, card.amostra_aghu);
const falta = (card: CardMacro) => faltando(mascaraDe(card), card.valores, qtd(card));
const pronto = (card: CardMacro) => !falta(card).length;
const texto = (card: CardMacro) => textoDoCard(mascaraDe(card), card.valores, qtd(card));
const algumaPronta = computed(() => cards.value.some(pronto));

function emitir(i: number, card: CardMacro): void {
  emit('update:modelValue', cards.value.map((c, n) => (n === i ? card : c)));
}
function alterar(i: number, nome: string, valor: string, numero = false): void {
  const card = cards.value[i];
  const v = numero && valor.trim() !== '' ? Number(valor) : valor;
  emitir(i, { ...card, valores: { ...card.valores, [nome]: v } });
}
function trocarMascara(i: number, codigo: string): void {
  const card = cards.value[i];
  emitir(i, { ...card, mascara: codigo, valores: valoresIniciais(porCodigo.value.get(codigo), amostra(card)?.descricao) });
}
</script>
