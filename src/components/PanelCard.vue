<script setup>
defineProps({
  title: { type: String, default: '' },
  note: { type: String, default: '' },
  loading: { type: Boolean, default: false }
})
</script>

<template>
  <section class="panel">
    <header class="panel__head">
      <span class="panel__title">{{ title }}</span>
      <span v-if="note" class="panel__note">{{ note }}</span>
      <div class="panel__actions">
        <slot name="actions" />
      </div>
    </header>
    <div class="panel__body" :class="{ 'is-loading': loading }">
      <slot />
      <div v-if="loading" class="panel__mask">加载中…</div>
    </div>
  </section>
</template>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
  background: var(--bg-panel);
  border: 1px solid var(--border-panel);
  border-radius: 0.5rem;
  box-shadow: inset 0 0 1.5rem rgba(56, 189, 248, 0.06), 0 0.25rem 1rem rgba(0, 0, 0, 0.35);
  overflow: hidden;
}

.panel__head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  height: 2.2rem;
  padding: 0 0.75rem;
  border-bottom: 1px solid var(--border-panel);
  background: linear-gradient(90deg, rgba(56, 189, 248, 0.16), transparent 65%);
}

.panel__head::before {
  content: '';
  width: 0.22rem;
  height: 0.9rem;
  border-radius: 0.1rem;
  background: var(--accent);
  box-shadow: 0 0 0.5rem var(--accent);
}

.panel__title {
  font-size: 0.95rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  white-space: nowrap;
}

.panel__note {
  font-size: 0.72rem;
  color: var(--text-sub);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.panel__actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.panel__body {
  position: relative;
  flex: 1 1 auto;
  min-height: 0;
  padding: 0.6rem 0.7rem;
  overflow: hidden;
}

.panel__mask {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(7, 13, 24, 0.55);
  color: var(--accent);
  font-size: 0.85rem;
}
</style>