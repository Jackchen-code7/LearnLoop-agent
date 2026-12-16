<script setup>
defineProps({
  value: { type: Number, default: 0 },
  indeterminate: { type: Boolean, default: false },
  tone: { type: String, default: 'primary' },
})
</script>

<template>
  <div class="track" :class="{ striped: indeterminate }">
    <div class="fill" :data-tone="tone" :style="{ width: `${indeterminate ? 100 : value}%` }" />
  </div>
</template>

<style scoped>
.track {
  height: 6px;
  border-radius: 999px;
  background: #eef1f6;
  overflow: hidden;
}
.fill {
  height: 100%;
  border-radius: 999px;
  background: var(--c-primary);
  transition: width 0.35s ease;
}
.fill[data-tone='ok'] { background: var(--c-success); }
.fill[data-tone='warn'] { background: var(--c-warn); }
.fill[data-tone='danger'] { background: var(--c-danger); }

.striped .fill {
  background-image: linear-gradient(
    90deg,
    rgba(37, 99, 235, 0.9) 0%,
    rgba(37, 99, 235, 0.55) 50%,
    rgba(37, 99, 235, 0.9) 100%
  );
  background-size: 200% 100%;
  animation: slide 1.4s linear infinite;
}
@keyframes slide {
  from { background-position: 200% 0; }
  to { background-position: 0 0; }
}
</style>
