<script setup>
// SettingsToggle — công tắc bật/tắt (markup copy từ design, VD dòng 2431)
defineProps({
  on: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false }
})
defineEmits(['toggle'])
</script>

<template>
  <button :disabled="disabled" :style="{ cursor: disabled ? 'not-allowed' : 'pointer', opacity: disabled ? .55 : 1 }" style="border:none;background:transparent;padding:0" @click="!disabled && $emit('toggle')">
    <span :style="{ background: on ? 'var(--primary)' : 'var(--border2)' }" style="display:block;width:34px;height:19px;border-radius:99px;position:relative;transition:background .15s">
      <span :style="{ left: (on ? 17 : 2) + 'px' }" style="position:absolute;top:2px;width:15px;height:15px;border-radius:99px;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.25);transition:left .15s"></span>
    </span>
  </button>
</template>
