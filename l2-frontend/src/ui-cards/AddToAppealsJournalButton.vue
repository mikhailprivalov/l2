<template>
  <button
    v-if="canAdd"
    v-tippy="{ placement: 'bottom', arrow: true }"
    type="button"
    class="btn last btn-blue-nb nbr journal-add-btn"
    title="Добавить в журнал обращений"
    :disabled="saving"
    @click="addToJournal"
  >
    <i class="far fa-newspaper" />
  </button>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';

import api from '@/api';
import useNotify from '@/hooks/useNotify';
import { useStore } from '@/store';

const props = defineProps<{
  cardPk?: number | null;
}>();

const store = useStore();
const notify = useNotify();
const saving = ref(false);

const canAdd = computed(() => {
  const groups = store.getters.user_groups || [];
  const cardPk = Number(props.cardPk);
  return cardPk > 0 && (groups.includes('Журнал обращений') || groups.includes('Admin'));
});

const addToJournal = async () => {
  const cardPk = Number(props.cardPk);
  if (!canAdd.value || saving.value || cardPk <= 0) {
    return;
  }
  saving.value = true;
  try {
    const response = await api('journals/create-from-card', null, null, { cardPk });
    if (!response.ok) {
      notify.error(response.message || 'Не удалось добавить в журнал');
      return;
    }
    const surname = (response.row?.patientFio || '').trim().split(/\s+/)[0];
    notify.ok(surname ? `${surname} добавлено` : 'добавлено');
  } catch (error) {
    notify.error('Не удалось добавить в журнал');
    // eslint-disable-next-line no-console
    console.error(error);
  } finally {
    saving.value = false;
  }
};
</script>

<style scoped>
.journal-add-btn {
  margin-left: 4px;
  padding: 0 4px;
  line-height: 1;
  vertical-align: middle;
}
</style>
