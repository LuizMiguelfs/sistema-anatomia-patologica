<!--
  Amostras de uma solicitação numa lista de fila: uma por linha, com o número do AGHU
  (<solicitação>-<n>), que é como o setor distingue qual amostra é qual.
  Props: `amostras` (id_aghu, descricao) e `quantidade` (para quando a lista vier vazia).
-->
<template>
  <ul v-if="amostras.length" class="space-y-0.5">
    <li v-for="a in amostras" :key="a.id_aghu ?? String(a.amostra_aghu)" class="flex gap-2 leading-snug">
      <span class="shrink-0 font-mono text-xs font-medium text-gray-900">{{ a.id_aghu ?? a.amostra_aghu }}</span>
      <span class="block min-w-0 max-w-[7.5rem] truncate xl:max-w-[8rem] 2xl:max-w-[14rem] text-xs text-gray-600" :title="a.descricao || ''">{{ a.descricao || 'Sem descrição no AGHU' }}</span>
    </li>
  </ul>
  <span v-else class="text-xs text-gray-500">{{ quantidade ? `${quantidade} amostra(s)` : 'Sem amostras' }}</span>
</template>

<script setup lang="ts">
import type { PropType } from 'vue';

defineProps({
  amostras: {
    type: Array as PropType<{ amostra_aghu: string | number; id_aghu?: string; descricao?: string | null }[]>,
    default: () => [],
  },
  quantidade: { type: Number, default: 0 },
});
</script>
