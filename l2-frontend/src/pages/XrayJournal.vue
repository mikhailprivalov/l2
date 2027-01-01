<template>
  <div class="xray-journal">
    <div class="panel panel-default panel-flt filters-panel">
      <div class="panel-body">
        <div class="filters-row">
          <input
            v-model.number="year"
            type="number"
            class="form-control filters-year"
            min="1900"
            max="2100"
            :disabled="loading"
            @change="load"
          >
          <select
            v-model.number="month"
            class="form-control filters-month"
            :disabled="loading"
            @change="load"
          >
            <option
              v-for="item in months"
              :key="item.value"
              :value="item.value"
            >
              {{ item.label }}
            </option>
          </select>
          <button
            type="button"
            class="btn btn-blue-nb"
            :disabled="loading"
            title="Предыдущий месяц"
            @click="shiftMonth(-1)"
          >
            <i class="fa fa-arrow-left" />
          </button>
          <button
            type="button"
            class="btn btn-blue-nb"
            :disabled="loading"
            title="Следующий месяц"
            @click="shiftMonth(1)"
          >
            <i class="fa fa-arrow-right" />
          </button>
        </div>
      </div>
    </div>

    <div class="table-wrap">
      <table class="table table-bordered table-condensed xray-table">
        <thead>
          <tr>
            <th class="col-date">
              Дата
            </th>
            <th class="col-text" />
            <th class="col-text" />
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in rows"
            :key="row.date"
          >
            <td class="col-date">
              <button
                type="button"
                class="btn btn-blue-nb btn-save"
                title="Сохранить"
                @click="saveRowByButton(row)"
              >
                <i class="fa fa-save" />
              </button>
              <span class="date-label">{{ row.date }}</span>
            </td>
            <td class="col-text">
              <textarea
                v-model="row.col2"
                class="cell-text"
                rows="1"
                @input="resizeTextarea($event.target)"
                @blur="saveRow(row)"
              />
            </td>
            <td class="col-text">
              <textarea
                v-model="row.col3"
                class="cell-text"
                rows="1"
                @input="resizeTextarea($event.target)"
                @blur="saveRow(row)"
              />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
import {
  nextTick,
  onMounted,
  onUnmounted,
  ref,
} from 'vue';
import moment from 'moment';

import api from '@/api';
import useNotify from '@/hooks/useNotify';

interface XrayRow {
  date: string;
  col2: string;
  col3: string;
}

const months = [
  { value: 1, label: 'Январь' },
  { value: 2, label: 'Февраль' },
  { value: 3, label: 'Март' },
  { value: 4, label: 'Апрель' },
  { value: 5, label: 'Май' },
  { value: 6, label: 'Июнь' },
  { value: 7, label: 'Июль' },
  { value: 8, label: 'Август' },
  { value: 9, label: 'Сентябрь' },
  { value: 10, label: 'Октябрь' },
  { value: 11, label: 'Ноябрь' },
  { value: 12, label: 'Декабрь' },
];

const notify = useNotify();
const now = moment();
const month = ref(now.month() + 1);
const year = ref(now.year());
const rows = ref<XrayRow[]>([]);
const loading = ref(false);
const savedRows = ref<Record<string, string>>({});
const savingDates = ref<Record<string, boolean>>({});
const pendingSave = ref<Record<string, boolean>>({});

const rowSnapshot = (row: XrayRow) => JSON.stringify({
  col2: row.col2 || '',
  col3: row.col3 || '',
});

const resizeTextarea = (target: EventTarget | null) => {
  const el = target as HTMLTextAreaElement | null;
  if (!el) {
    return;
  }
  el.style.height = 'auto';
  el.style.height = `${el.scrollHeight}px`;
};

const resizeAllTextareas = () => {
  document.querySelectorAll<HTMLTextAreaElement>('.xray-journal .cell-text').forEach((el) => {
    resizeTextarea(el);
  });
};

const load = async () => {
  if (!year.value || !month.value) {
    return;
  }
  loading.value = true;
  try {
    const response = await api('journals/xray/list', null, null, {
      year: year.value,
      month: month.value,
    });
    if (!response.ok) {
      notify.error(response.message || 'Не удалось загрузить журнал');
      return;
    }
    rows.value = (response.rows || []).map((row: XrayRow) => ({
      date: row.date,
      col2: row.col2 || '',
      col3: row.col3 || '',
    }));
    const nextSaved: Record<string, string> = {};
    rows.value.forEach((row) => {
      nextSaved[row.date] = rowSnapshot(row);
    });
    savedRows.value = nextSaved;
    await nextTick();
    resizeAllTextareas();
  } catch (error) {
    notify.error('Не удалось загрузить журнал');
    // eslint-disable-next-line no-console
    console.error(error);
  } finally {
    loading.value = false;
  }
};

const shiftMonth = (delta: number) => {
  const next = moment({ year: year.value, month: month.value - 1, day: 1 }).add(delta, 'month');
  year.value = next.year();
  month.value = next.month() + 1;
  load();
};

const saveRow = async (row: XrayRow): Promise<boolean> => {
  const snapshot = rowSnapshot(row);
  if (savedRows.value[row.date] === snapshot) {
    return true;
  }
  if (savingDates.value[row.date]) {
    pendingSave.value = { ...pendingSave.value, [row.date]: true };
    return false;
  }
  savingDates.value = { ...savingDates.value, [row.date]: true };
  let saved = false;
  try {
    const response = await api('journals/xray/save', null, null, {
      date: row.date,
      col2: row.col2 || '',
      col3: row.col3 || '',
    });
    if (!response.ok) {
      notify.error(response.message || 'Не удалось сохранить запись');
      return false;
    }
    savedRows.value = { ...savedRows.value, [row.date]: snapshot };
    saved = true;
  } catch (error) {
    notify.error('Не удалось сохранить запись');
    // eslint-disable-next-line no-console
    console.error(error);
  } finally {
    const nextSaving = { ...savingDates.value };
    delete nextSaving[row.date];
    savingDates.value = nextSaving;
    if (pendingSave.value[row.date]) {
      const nextPending = { ...pendingSave.value };
      delete nextPending[row.date];
      pendingSave.value = nextPending;
      saved = await saveRow(row);
    }
  }
  return saved;
};

const saveRowByButton = async (row: XrayRow) => {
  if (savingDates.value[row.date]) {
    pendingSave.value = { ...pendingSave.value, [row.date]: true };
    await new Promise(resolve => {
      const timer = window.setInterval(() => {
        if (!savingDates.value[row.date]) {
          window.clearInterval(timer);
          resolve(true);
        }
      }, 50);
    });
  }
  const saved = await saveRow(row);
  if (!saved) {
    return;
  }
  notify.ok(`${row.date} сохранено`);
};

onMounted(() => {
  load();
  window.addEventListener('resize', resizeAllTextareas);
});

onUnmounted(() => {
  window.removeEventListener('resize', resizeAllTextareas);
});
</script>

<style lang="scss" scoped>
.xray-journal {
  padding: 8px 10px 16px;
}

.filters-panel {
  margin-bottom: 8px;
}

.filters-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.filters-month {
  width: 160px;
}

.filters-year {
  width: 90px;
}

.table-wrap {
  overflow: auto;
  max-height: calc(100vh - 140px);
}

.xray-table {
  margin-bottom: 0;
  width: 100%;
  table-layout: fixed;
  background: #fff;

  th,
  td {
    vertical-align: top;
    padding: 4px;
  }

  th {
    text-align: center;
    background: #f5f5f5;
  }
}

.col-date {
  width: 156px;
  white-space: nowrap;
  text-align: center;
  vertical-align: middle;
}

.btn-save {
  padding: 2px 8px;
  line-height: 1.2;
  margin-right: 6px;
}

.date-label {
  display: inline-block;
  vertical-align: middle;
}

.col-text {
  width: auto;
}

.cell-text {
  display: block;
  width: 100%;
  min-height: 34px;
  padding: 4px 6px;
  border: none;
  border-radius: 0;
  box-shadow: none;
  background: transparent;
  resize: none;
  overflow: hidden;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  word-break: break-word;
  line-height: 1.35;

  &:focus {
    border: none;
    box-shadow: none;
    outline: none;
  }
}
</style>
