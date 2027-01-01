<template>
  <div class="appeals-journal">
    <div class="panel panel-default panel-flt filters-panel">
      <div
        class="panel-body"
        @keyup.enter="load"
      >
        <div class="filters-row">
          <span class="filters-label">С</span>
          <input
            v-model="dateFrom"
            type="text"
            class="form-control filters-date"
            maxlength="10"
            placeholder="дд.мм.гггг"
          >
          <input
            v-model="timeFrom"
            type="time"
            class="form-control filters-time"
          >
          <span class="filters-label">ПО</span>
          <input
            v-model="dateTo"
            type="text"
            class="form-control filters-date"
            maxlength="10"
            placeholder="дд.мм.гггг"
          >
          <input
            v-model="timeTo"
            type="time"
            class="form-control filters-time"
          >
          <button
            type="button"
            class="btn btn-blue-nb"
            :disabled="loading"
            title="Предыдущие сутки"
            @click="shiftDay(-1)"
          >
            <i class="fa fa-arrow-left" />
          </button>
          <button
            type="button"
            class="btn btn-blue-nb"
            :disabled="loading"
            title="Следующие сутки"
            @click="shiftDay(1)"
          >
            <i class="fa fa-arrow-right" />
          </button>
          <button
            type="button"
            class="btn btn-blue-nb"
            :disabled="loading"
            @click="load"
          >
            Найти
          </button>
          <button
            type="button"
            class="btn btn-blue-nb"
            :disabled="loading"
            @click="addRow"
          >
            Добавить
          </button>
        </div>
      </div>
    </div>

    <div class="table-wrap">
      <table class="table table-bordered table-condensed appeals-table">
        <thead>
          <tr>
            <th class="col-save" />
            <th class="col-num">
              № п.п.
            </th>
            <th class="col-ecp">
              ЕЦП-создано
            </th>
            <th class="col-date">
              Дата
            </th>
            <th class="col-time">
              Время
            </th>
            <th class="col-fio">
              ФИО пациента
            </th>
            <th class="col-birth">
              Дата<br>рождения
            </th>
            <th class="col-address">
              Адрес
            </th>
            <th class="col-ref">
              Кем направлен/доставлен
            </th>
            <th class="col-dep">
              Отделение (где пациент)
            </th>
            <th class="col-attach">
              Прикреплен
            </th>
            <th class="col-ds">
              Ds направ.
            </th>
            <th class="col-ds">
              Ds заключ.
            </th>
            <th class="col-org">
              Организо<br>ванность
            </th>
            <th class="col-policy">
              Полис
            </th>
            <th class="col-note">
              Примечание
            </th>
            <th class="col-actions" />
          </tr>
        </thead>
        <tbody>
          <tr v-if="!rows.length">
            <td
              colspan="17"
              class="empty-cell"
            >
              Нет записей
            </td>
          </tr>
          <tr
            v-for="(row, index) in rows"
            :key="row.id"
            :data-row-id="row.id"
          >
            <td class="col-save">
              <button
                type="button"
                class="btn btn-blue-nb btn-save"
                title="Сохранить"
                @click="saveRowByButton(row)"
              >
                <i class="fa fa-save" />
              </button>
            </td>
            <td class="col-num">
              {{ index + 1 }}
            </td>
            <td
              class="col-ecp"
              :class="{ 'ecp-on': row.ecpCreated }"
            >
              <input
                v-model="row.ecpCreated"
                type="checkbox"
                @change="saveRow(row)"
              >
            </td>
            <td class="col-date">
              <input
                v-model="row.appealDate"
                type="date"
                class="form-control cell-input"
                @change="saveRow(row)"
              >
            </td>
            <td class="col-time">
              <input
                v-model="row.appealTime"
                type="time"
                class="form-control cell-input"
                @change="saveRow(row)"
              >
            </td>
            <td class="col-fio">
              <input
                v-model.trim="row.patientFio"
                type="text"
                class="form-control cell-input"
                @blur="saveRow(row)"
              >
            </td>
            <td class="col-birth">
              <input
                v-model="row.birthDate"
                type="date"
                class="form-control cell-input"
                @change="saveRow(row)"
              >
            </td>
            <td class="col-address">
              <input
                v-model.trim="row.address"
                type="text"
                class="form-control cell-input"
                @blur="saveRow(row)"
              >
            </td>
            <td class="col-ref">
              <input
                v-model.trim="row.referredBy"
                type="text"
                class="form-control cell-input"
                list="appeals-referred-by"
                autocomplete="off"
                @blur="saveRow(row)"
              >
            </td>
            <td class="col-dep">
              <input
                v-model.trim="row.department"
                type="text"
                class="form-control cell-input"
                list="appeals-department"
                autocomplete="off"
                @blur="saveRow(row)"
              >
            </td>
            <td class="col-attach">
              <input
                v-model.trim="row.attachment"
                type="text"
                class="form-control cell-input"
                list="appeals-attachment"
                autocomplete="off"
                @blur="saveRow(row)"
              >
            </td>
            <td class="col-ds">
              <input
                v-model.trim="row.dsReferral"
                type="text"
                class="form-control cell-input"
                list="appeals-ds-referral"
                autocomplete="off"
                @blur="saveRow(row)"
              >
            </td>
            <td class="col-ds">
              <input
                v-model.trim="row.dsFinal"
                type="text"
                class="form-control cell-input"
                list="appeals-ds-final"
                autocomplete="off"
                @blur="saveRow(row)"
              >
            </td>
            <td class="col-org">
              <input
                v-model.trim="row.organization"
                type="text"
                class="form-control cell-input"
                list="appeals-organization"
                autocomplete="off"
                @blur="saveRow(row)"
              >
            </td>
            <td class="col-policy">
              <input
                v-model.trim="row.enp"
                type="text"
                class="form-control cell-input"
                @blur="saveRow(row)"
              >
            </td>
            <td class="col-note">
              <input
                v-model.trim="row.note"
                type="text"
                class="form-control cell-input"
                @blur="saveRow(row)"
              >
            </td>
            <td class="col-actions">
              <button
                type="button"
                class="btn btn-blue-nb btn-delete"
                title="Удалить"
                @click="removeRow(row)"
              >
                ×
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <datalist id="appeals-referred-by">
      <option
        v-for="value in suggestions.referredBy"
        :key="value"
        :value="value"
      />
    </datalist>
    <datalist id="appeals-department">
      <option
        v-for="value in suggestions.department"
        :key="value"
        :value="value"
      />
    </datalist>
    <datalist id="appeals-attachment">
      <option
        v-for="value in suggestions.attachment"
        :key="value"
        :value="value"
      />
    </datalist>
    <datalist id="appeals-ds-referral">
      <option
        v-for="value in suggestions.dsReferral"
        :key="value"
        :value="value"
      />
    </datalist>
    <datalist id="appeals-ds-final">
      <option
        v-for="value in suggestions.dsFinal"
        :key="value"
        :value="value"
      />
    </datalist>
    <datalist id="appeals-organization">
      <option
        v-for="value in suggestions.organization"
        :key="value"
        :value="value"
      />
    </datalist>
  </div>
</template>

<script setup lang="ts">
import {
  getCurrentInstance,
  onMounted,
  onUnmounted,
  ref,
} from 'vue';
import moment from 'moment';

import api from '@/api';
import useNotify from '@/hooks/useNotify';

interface AppealRow {
  id: number;
  ecpCreated: boolean;
  appealDate: string;
  appealTime: string;
  patientFio: string;
  birthDate: string;
  address: string;
  referredBy: string;
  department: string;
  attachment: string;
  dsReferral: string;
  dsFinal: string;
  organization: string;
  enp: string;
  note: string;
}

const notify = useNotify();
const root = getCurrentInstance()?.proxy?.$root as {
  $dialog: { confirm: (message: string) => Promise<unknown> };
} | undefined;

const now = moment();
const dayShift = now.hour() >= 8;
const dateFrom = ref((dayShift ? now : now.clone().subtract(1, 'day')).format('DD.MM.YYYY'));
const dateTo = ref((dayShift ? now.clone().add(1, 'day') : now).format('DD.MM.YYYY'));
const timeFrom = ref('08:00');
const timeTo = ref('07:59');
const rows = ref<AppealRow[]>([]);
const suggestionFields = ['referredBy', 'department', 'attachment', 'dsReferral', 'dsFinal', 'organization'] as const;
const suggestions = ref<Record<typeof suggestionFields[number], string[]>>({
  referredBy: [],
  department: [],
  attachment: [],
  dsReferral: [],
  dsFinal: [],
  organization: [],
});
const loading = ref(false);
const refreshing = ref(false);
const ready = ref(false);
const refreshTimer = ref<number | null>(null);
const appliedFilter = ref({
  dateFrom: dateFrom.value,
  timeFrom: timeFrom.value,
  dateTo: dateTo.value,
  timeTo: timeTo.value,
});
const savingIds = ref<Record<number, boolean>>({});
const pendingSave = ref<Record<number, boolean>>({});
const savedRows = ref<Record<number, string>>({});

const rowSnapshot = (row: AppealRow) => JSON.stringify({
  ecpCreated: !!row.ecpCreated,
  appealDate: row.appealDate || '',
  appealTime: row.appealTime || '',
  patientFio: row.patientFio || '',
  birthDate: row.birthDate || '',
  address: row.address || '',
  referredBy: row.referredBy || '',
  department: row.department || '',
  attachment: row.attachment || '',
  dsReferral: row.dsReferral || '',
  dsFinal: row.dsFinal || '',
  organization: row.organization || '',
  enp: row.enp || '',
  note: row.note || '',
});

const toDateInput = (value: string) => {
  if (!value) {
    return '';
  }
  const parsed = moment(value, ['DD.MM.YYYY', 'YYYY-MM-DD'], true);
  return parsed.isValid() ? parsed.format('YYYY-MM-DD') : '';
};

const normalizeRow = (row: AppealRow): AppealRow => ({
  ...row,
  department: row.department || '',
  ecpCreated: !!row.ecpCreated,
  appealDate: toDateInput(row.appealDate),
  birthDate: toDateInput(row.birthDate),
});

const rememberSuggestions = (row: AppealRow) => {
  const next = { ...suggestions.value };
  suggestionFields.forEach((field) => {
    const value = (row[field] || '').trim();
    if (!value || next[field].includes(value)) {
      return;
    }
    next[field] = [...next[field], value].sort((left, right) => left.localeCompare(right, 'ru'));
  });
  suggestions.value = next;
};

const loadSuggestions = async () => {
  try {
    const response = await api('journals/suggestions', null, null, {});
    if (!response.ok) {
      return;
    }
    const next = { ...suggestions.value };
    suggestionFields.forEach((field) => {
      next[field] = response.suggestions?.[field] || [];
    });
    suggestions.value = next;
  } catch (error) {
    // eslint-disable-next-line no-console
    console.error(error);
  }
};

const fetchRows = async (filter: { dateFrom: string; timeFrom: string; dateTo: string; timeTo: string }) => {
  const response = await api('journals/list', null, null, filter);
  if (!response.ok) {
    throw new Error(response.message || 'Не удалось загрузить журнал');
  }
  return (response.rows || []).map(normalizeRow);
};

const rememberRows = (nextRows: AppealRow[]) => {
  rows.value = nextRows;
  savedRows.value = nextRows.reduce((acc: Record<number, string>, row) => {
    acc[row.id] = rowSnapshot(row);
    return acc;
  }, {});
};

const rowIsBusy = (row: AppealRow) => {
  if (savingIds.value[row.id] || pendingSave.value[row.id]) {
    return true;
  }
  if (savedRows.value[row.id] !== rowSnapshot(row)) {
    return true;
  }
  const active = document.activeElement as HTMLElement | null;
  return active?.closest('tr')?.getAttribute('data-row-id') === String(row.id);
};

const mergeServerRows = (serverRows: AppealRow[]) => {
  const localById = new Map(rows.value.map(row => [row.id, row]));
  const serverIds = new Set(serverRows.map(row => row.id));
  const nextRows: AppealRow[] = [];
  const nextSaved = { ...savedRows.value };
  serverRows.forEach((serverRow) => {
    const local = localById.get(serverRow.id);
    if (local && rowIsBusy(local)) {
      nextRows.push(local);
      return;
    }
    nextRows.push(serverRow);
    nextSaved[serverRow.id] = rowSnapshot(serverRow);
  });
  rows.value.forEach((local) => {
    if (serverIds.has(local.id)) {
      return;
    }
    if (rowIsBusy(local)) {
      nextRows.push(local);
      return;
    }
    delete nextSaved[local.id];
  });
  rows.value = nextRows;
  savedRows.value = nextSaved;
};

const load = async () => {
  loading.value = true;
  ready.value = false;
  try {
    const filter = {
      dateFrom: dateFrom.value,
      timeFrom: timeFrom.value,
      dateTo: dateTo.value,
      timeTo: timeTo.value,
    };
    rememberRows(await fetchRows(filter));
    appliedFilter.value = filter;
    ready.value = true;
  } catch (error) {
    notify.error('Не удалось загрузить журнал');
    // eslint-disable-next-line no-console
    console.error(error);
  } finally {
    loading.value = false;
  }
};

const shiftDay = async (days: number) => {
  const from = moment(dateFrom.value, 'DD.MM.YYYY', true);
  const to = moment(dateTo.value, 'DD.MM.YYYY', true);
  if (!from.isValid() || !to.isValid()) {
    notify.error('Некорректная дата');
    return;
  }
  dateFrom.value = from.add(days, 'day').format('DD.MM.YYYY');
  dateTo.value = to.add(days, 'day').format('DD.MM.YYYY');
  await load();
};

const refresh = async () => {
  if (!ready.value || loading.value || refreshing.value || document.hidden) {
    return;
  }
  refreshing.value = true;
  try {
    mergeServerRows(await fetchRows(appliedFilter.value));
    await loadSuggestions();
  } catch (error) {
    // eslint-disable-next-line no-console
    console.error(error);
  } finally {
    refreshing.value = false;
  }
};

const addRow = async () => {
  loading.value = true;
  try {
    const response = await api('journals/create', null, null, {
      appealDate: moment().format('YYYY-MM-DD'),
      appealTime: moment().format('HH:mm'),
    });
    if (!response.ok) {
      notify.error(response.message || 'Не удалось добавить запись');
      return;
    }
    await load();
  } catch (error) {
    notify.error('Не удалось добавить запись');
    // eslint-disable-next-line no-console
    console.error(error);
  } finally {
    loading.value = false;
  }
};

const saveRow = async (row: AppealRow): Promise<boolean> => {
  if (!ready.value || !row?.id) {
    return false;
  }
  if (savedRows.value[row.id] === rowSnapshot(row)) {
    return true;
  }
  if (savingIds.value[row.id]) {
    pendingSave.value = { ...pendingSave.value, [row.id]: true };
    return false;
  }
  savingIds.value = { ...savingIds.value, [row.id]: true };
  let saved = false;
  try {
    const response = await api('journals/update', null, null, {
      id: row.id,
      ecpCreated: row.ecpCreated,
      appealDate: row.appealDate,
      appealTime: row.appealTime,
      patientFio: row.patientFio,
      birthDate: row.birthDate,
      address: row.address,
      referredBy: row.referredBy,
      department: row.department || '',
      attachment: row.attachment,
      dsReferral: row.dsReferral,
      dsFinal: row.dsFinal,
      organization: row.organization,
      enp: row.enp,
      note: row.note,
    });
    if (!response.ok) {
      notify.error(response.message || 'Не удалось сохранить запись');
      return false;
    }
    Object.assign(row, normalizeRow(response.row));
    savedRows.value = { ...savedRows.value, [row.id]: rowSnapshot(row) };
    rememberSuggestions(row);
    saved = true;
  } catch (error) {
    notify.error('Не удалось сохранить запись');
    // eslint-disable-next-line no-console
    console.error(error);
  } finally {
    const next = { ...savingIds.value };
    delete next[row.id];
    savingIds.value = next;
    if (pendingSave.value[row.id]) {
      const pending = { ...pendingSave.value };
      delete pending[row.id];
      pendingSave.value = pending;
      saved = await saveRow(row);
    }
  }
  return saved;
};

const saveRowByButton = async (row: AppealRow) => {
  if (savingIds.value[row.id]) {
    pendingSave.value = { ...pendingSave.value, [row.id]: true };
    await new Promise(resolve => {
      const timer = window.setInterval(() => {
        if (!savingIds.value[row.id]) {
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
  const surname = (row.patientFio || '').trim().split(/\s+/)[0];
  notify.ok(surname ? `${surname} сохранено` : 'сохранено');
};

const removeRow = async (row: AppealRow) => {
  try {
    await root?.$dialog.confirm('Удалить запись журнала?');
  } catch (_) {
    return;
  }
  try {
    const response = await api('journals/delete', null, null, { id: row.id });
    if (!response.ok) {
      notify.error(response.message || 'Не удалось удалить запись');
      return;
    }
    rows.value = rows.value.filter(item => item.id !== row.id);
    const nextSaved = { ...savedRows.value };
    delete nextSaved[row.id];
    savedRows.value = nextSaved;
  } catch (error) {
    notify.error('Не удалось удалить запись');
    // eslint-disable-next-line no-console
    console.error(error);
  }
};

onMounted(() => {
  load();
  loadSuggestions();
  refreshTimer.value = window.setInterval(() => {
    refresh();
  }, 10000);
});

onUnmounted(() => {
  if (refreshTimer.value !== null) {
    window.clearInterval(refreshTimer.value);
  }
});
</script>

<style lang="scss" scoped>
.appeals-journal {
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

.filters-label {
  font-weight: 600;
}

.filters-date {
  width: 110px;
}

.filters-time {
  width: 110px;
}

.table-wrap {
  overflow: auto;
  max-height: calc(100vh - 140px);
}

.appeals-table {
  margin-bottom: 0;
  min-width: 2100px;
  background: #fff;

  th,
  td {
    vertical-align: middle;
    padding: 4px;
  }

  th {
    white-space: normal;
    text-align: center;
    background: #f5f5f5;
  }
}

.cell-input {
  height: 34px;
  padding: 4px 6px;
  border: none;
  border-radius: 0;
  box-shadow: none;
  background: transparent;

  &:focus {
    border: none;
    box-shadow: none;
    outline: none;
  }
}

.col-save {
  width: 42px;
  text-align: center;
}

.btn-save {
  padding: 2px 8px;
  line-height: 1.2;
}

.col-num {
  width: 56px;
  text-align: center;
}

.col-ecp {
  width: 90px;
  text-align: center;
}

.col-ecp.ecp-on {
  box-shadow: inset 8px 0 0 #27ae60;
}

.col-date,
.col-birth {
  width: 118px;
  min-width: 118px;
  max-width: 118px;
}

.col-date .cell-input,
.col-birth .cell-input {
  padding: 4px 2px;
}

.col-time {
  width: 100px;
}

.col-fio {
  min-width: 180px;
}

.col-ref,
.col-dep {
  width: 90px;
  min-width: 90px;
  max-width: 90px;
}

.appeals-table th.col-attach,
.appeals-table td.col-attach {
  width: 1%;
  white-space: nowrap;
}

.col-address,
.col-note {
  min-width: 200px;
}

.col-ds {
  width: 147px;
  min-width: 147px;
  max-width: 147px;
}

.col-org {
  width: 96px;
  min-width: 96px;
  max-width: 96px;
}

.col-policy {
  min-width: 140px;
}

.col-actions {
  width: 42px;
  text-align: center;
}

.btn-delete {
  padding: 2px 8px;
  line-height: 1.2;
}

.empty-cell {
  text-align: center;
  color: #666;
}
</style>
