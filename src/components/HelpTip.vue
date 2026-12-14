<script setup>
import { ref, nextTick, onBeforeUnmount } from 'vue'

defineProps({
  title: { type: String, default: '' },
  text: { type: String, required: true },
  size: { type: String, default: 'md' }
})

const triggerEl = ref(null)
const tipEl = ref(null)
const visible = ref(false)
const posStyle = ref({ top: '0px', left: '0px' })

async function show() {
  visible.value = true
  await nextTick()
  const trigger = triggerEl.value
  const tip = tipEl.value
  if (!trigger || !tip) return

  const rect = trigger.getBoundingClientRect()
  const tipRect = tip.getBoundingClientRect()
  const pad = 10
  const gap = 8

  let left = rect.left + rect.width / 2 - tipRect.width / 2
  left = Math.max(pad, Math.min(left, window.innerWidth - tipRect.width - pad))

  let top = rect.bottom + gap
  if (top + tipRect.height > window.innerHeight - pad) {
    top = Math.max(pad, rect.top - tipRect.height - gap)
  }

  posStyle.value = {
    top: `${Math.round(top)}px`,
    left: `${Math.round(left)}px`
  }
}

function hide() {
  visible.value = false
}

onBeforeUnmount(hide)
</script>

<template>
  <span class="help-anchor">
    <button
      ref="triggerEl"
      type="button"
      class="help-trigger"
      :class="`help-trigger--${size}`"
      :aria-label="title ? `${title} 使用说明` : '使用说明'"
      @mouseenter="show"
      @mouseleave="hide"
      @focus="show"
      @blur="hide"
    >
      ?
    </button>

    <Teleport to="body">
      <div
        v-if="visible"
        ref="tipEl"
        class="help-popover"
        :style="posStyle"
        role="tooltip"
      >
        <div v-if="title" class="help-popover__title">{{ title }}</div>
        <div class="help-popover__text">{{ text }}</div>
      </div>
    </Teleport>
  </span>
</template>

<style scoped>
.help-anchor {
  display: inline-flex;
  align-items: center;
  flex: 0 0 auto;
}

.help-trigger {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 1px solid #CBD5E1;
  border-radius: 50%;
  background: #F8FAFC;
  color: #64748B;
  font-family: var(--font-family-base, sans-serif);
  font-weight: 600;
  line-height: 1;
  cursor: help;
  transition: border-color 0.15s, background 0.15s, color 0.15s;
}

.help-trigger--md {
  width: 15px;
  height: 15px;
  font-size: 10px;
}

.help-trigger--sm {
  width: 13px;
  height: 13px;
  font-size: 9px;
}

.help-trigger:hover,
.help-trigger:focus-visible {
  outline: none;
  border-color: #93C5FD;
  background: #EFF6FF;
  color: #2563EB;
}
</style>

<style>
.help-popover {
  position: fixed;
  z-index: 9999;
  max-width: 280px;
  padding: 9px 11px;
  border-radius: 8px;
  border: 1px solid #E2E8F0;
  background: rgba(255, 255, 255, 0.98);
  box-shadow: 0 10px 28px rgba(15, 23, 42, 0.12), 0 2px 6px rgba(15, 23, 42, 0.06);
  pointer-events: none;
  color: #334155;
  font-family: var(--font-family-base, 'Microsoft YaHei', sans-serif);
  font-size: 12px;
  line-height: 1.55;
}

.help-popover__title {
  margin-bottom: 3px;
  font-size: 12px;
  font-weight: 600;
  color: #0F172A;
}

.help-popover__text {
  color: #475569;
  word-break: break-word;
}
</style>
