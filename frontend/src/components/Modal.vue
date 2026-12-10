<template>
  <teleport to="body">
    <!-- Overlay com Blur -->
    <transition name="fade">
      <div 
        v-if="show" 
        class="fixed inset-0 z-40 bg-gray-900/40 transition-opacity" 
        @click="close"
      ></div>
    </transition>

    <!-- Container do Modal -->
    <transition name="modal-scale">
      <div 
        v-if="show" 
        class="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6"
      >
        <div 
          :class="larguraClasse"
          class="w-full transform overflow-hidden rounded-lg border border-gray-200 bg-white shadow-[0_24px_48px_-12px_rgb(19_22_28/0.25)] transition-all"
          @click.stop
        >
          <!-- Header -->
          <div class="flex items-center justify-between gap-4 border-b border-gray-200 px-6 py-4">
            <h2 class="text-base font-semibold text-gray-900">
              <slot name="header">Título do Modal</slot>
            </h2>
            <button 
              @click="close" 
              type="button"
              aria-label="Fechar"
              class="-mr-2 rounded-md p-1.5 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-700"
            >
              <XMarkIcon class="h-5 w-5" />
            </button>
          </div>

          <!-- Body -->
          <div class="max-h-[70vh] overflow-y-auto px-6 py-5 text-gray-700">
            <slot></slot>
          </div>

          <!-- Footer -->
          <div v-if="$slots.footer" class="flex justify-end gap-2 border-t border-gray-200 bg-gray-50 px-6 py-3">
            <slot name="footer"></slot>
          </div>
        </div>
      </div>
    </transition>
  </teleport>
</template>

<script lang="ts">
/** Modais abertos, do mais antigo ao mais recente. */
const pilha: symbol[] = [];
</script>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, watch } from 'vue';
import { XMarkIcon } from '@heroicons/vue/24/outline';

const props = defineProps({
  show: { type: Boolean, default: false },
  /** Largura do modal: 'lg' (padrão) ou 'xl' (formulários das fases). */
  largura: { type: String, default: 'lg' },
});

const larguraClasse = computed(() => (props.largura === 'xl' ? 'max-w-3xl' : 'max-w-lg'));

const emit = defineEmits(['close']);
const close = () => emit('close');

// Modais podem abrir um sobre o outro (ex.: "Registrar ocorrência" dentro de "Ocorrências e
// histórico"): só o de cima responde ao Esc, e o corpo só volta a rolar quando o último fecha.
const id = Symbol('modal');

function abrir(): void {
  if (!pilha.includes(id)) pilha.push(id);
  document.body.style.overflow = 'hidden';
}

function soltar(): void {
  const i = pilha.indexOf(id);
  if (i >= 0) pilha.splice(i, 1);
  if (!pilha.length) document.body.style.overflow = '';
}

watch(() => props.show, (aberto) => (aberto ? abrir() : soltar()));

const handleEscape = (e: KeyboardEvent) => {
  if (e.key === 'Escape' && props.show && pilha[pilha.length - 1] === id) {
    e.stopImmediatePropagation();
    close();
  }
};

onMounted(() => {
  document.addEventListener('keydown', handleEscape);
  if (props.show) abrir();
});
onUnmounted(() => {
  document.removeEventListener('keydown', handleEscape);
  soltar();
});
</script>

<style scoped>
.fade-enter-active, .fade-leave-active { transition: opacity 0.2s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }

.modal-scale-enter-active { transition: all 0.18s ease-out; }
.modal-scale-leave-active { transition: all 0.12s ease-in; }
.modal-scale-enter-from { opacity: 0; transform: translateY(6px); }
.modal-scale-leave-to { opacity: 0; }
</style>
