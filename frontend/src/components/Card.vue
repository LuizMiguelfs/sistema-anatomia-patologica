<template>
  <div class="rounded-lg border border-gray-200 bg-white">
    <div v-if="$slots.header" class="border-b border-gray-200 px-6 py-4">
      <slot name="header"></slot>
    </div>
    <div class="p-6">
      <slot></slot>
    </div>
    <div v-if="$slots.footer" class="border-t border-gray-200 px-6 py-4">
      <slot name="footer"></slot>
    </div>
  </div>
</template>

<script setup lang="ts">
</script>
