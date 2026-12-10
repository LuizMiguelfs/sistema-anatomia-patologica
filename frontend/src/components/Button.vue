<template>
  <button
    :class="[buttonClass, { 'cursor-not-allowed': loading }]"
    :disabled="loading || disabled"
    class="inline-flex min-h-9 items-center justify-center gap-2 whitespace-nowrap rounded-md px-3.5 py-1.5 text-sm font-medium transition-colors duration-150"
  >

    <span v-if="$slots.icon" class="-ml-0.5 flex">
      <slot name="icon"></slot>
    </span>
    <slot></slot>
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue';

const props = defineProps({
  variant: {
    type: String,
    default: 'primary',
  },
  disabled: {
    type: Boolean,
    default: false,
  },
  loading: {
    type: Boolean,
    default: false,
  },
});

/**
 * Duas famílias: cheio em tinta de hematoxilina para a ação principal da tela (primary, success)
 * e contorno neutro para as demais (info, default). warning e danger ficam para o que pede cuidado.
 */
const buttonClass = computed(() => {
  if (props.disabled || props.loading) {
    return 'border border-gray-200 bg-gray-100 text-gray-400 cursor-not-allowed';
  }
  switch (props.variant) {
    case 'primary':
    case 'success':
      return 'border border-blue-800 bg-blue-800 text-white hover:bg-blue-900 hover:border-blue-900';
    case 'warning':
      return 'border border-amber-300 bg-white text-amber-800 hover:bg-amber-50';
    case 'danger':
      return 'border border-red-600 bg-red-600 text-white hover:bg-red-700 hover:border-red-700';
    case 'info':
    default:
      return 'border border-gray-300 bg-white text-gray-800 hover:bg-gray-50 hover:border-gray-400';
  }
});
</script>
