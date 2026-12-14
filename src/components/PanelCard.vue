<script setup>
import HelpTip from './HelpTip.vue'

defineProps({
  title: { type: String, default: '' },
  note: { type: String, default: '' },
  help: { type: String, default: '' },
  loading: { type: Boolean, default: false }
})
</script>

<template>
  <section class="panel">
    <header class="panel__head">
      <span class="panel__title">{{ title }}</span>
      <HelpTip v-if="help" :title="title" :text="help" />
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
  background: var(--bg-panel, #ffffff);
  border: 1px solid var(--border-panel, #e2e8f0);
  border-radius: var(--panel-radius, 10px);
  box-shadow: var(--panel-shadow, 0 1px 3px rgba(15, 23, 42, 0.05));
  overflow: hidden;
}

.panel__head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 0.55rem;
  height: 2.3rem;
  padding: 0 0.85rem;
  border-bottom: 1px solid #F1F5F9;
  background: #FFFFFF;
}

.panel__title {
  font-size: var(--font-size-title, 15px);
  font-weight: 600;
  color: var(--text-primary, #0f172a);
  letter-spacing: 0.01em;
  white-space: nowrap;
}

.panel__note {
  font-size: 0.74rem;
  color: var(--text-muted, #64748b);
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
  padding: 0.55rem 0.75rem 0.65rem;
  overflow: hidden;
}

.panel__mask {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.76);
  backdrop-filter: blur(2px);
  color: var(--metric-avg, #2563eb);
  font-size: 0.85rem;
  font-weight: 500;
}
</style>
