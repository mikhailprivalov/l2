<template>
  <div class="requests-journal">
    <div class="filters-sticky">
      <div class="panel panel-default panel-flt filters-panel">
        <div
          class="panel-body"
          style="overflow: visible;"
        >
          <div class="row">
            <div class="col-xs-6">
              <div class="filter-pair">
                <span class="filter-line__label filter-pair__c1">Дата</span>
                <div class="filter-line__date filter-pair__c2">
                  <DateRange v-model="dateRange" />
                </div>
                <span class="filter-line__label filter-pair__c4">Больница</span>
                <div class="filter-line__hospital filter-pair__c5">
                  <Treeselect
                    v-model="filters.hospitalId"
                    :multiple="false"
                    :disable-branch-nodes="true"
                    :options="hospitals"
                    placeholder="Все"
                    :clearable="false"
                    class="treeselect-wide filter-line__treeselect"
                    :append-to-body="true"
                  />
                </div>
                <span class="filter-line__label filter-pair__c1">Номер</span>
                <div class="filter-line__number filter-pair__c2">
                  <input
                    v-model.trim="directionNumber"
                    type="text"
                    class="form-control"
                    inputmode="numeric"
                    autocomplete="off"
                    @keyup.enter="searchByDirectionNumber"
                  >
                  <button
                    type="button"
                    class="filter-line__number-btn"
                    title="Найти"
                    @click="searchByDirectionNumber"
                  >
                    <i class="fa fa-check" />
                  </button>
                </div>
                <span class="filter-line__label filter-pair__c4">Пациент</span>
                <div class="filter-line__patient filter-pair__c5">
                  <input
                    v-model.trim="patientQuery"
                    type="text"
                    class="form-control"
                    placeholder="поиск"
                  >
                </div>
              </div>
            </div>
            <div class="col-xs-6">
              <div class="input-group treeselect-noborder-left filter-row--first">
                <span class="input-group-addon">Врач</span>
                <Treeselect
                  v-model="filters.doctorId"
                  :multiple="false"
                  :disable-branch-nodes="true"
                  :options="doctors"
                  placeholder="Все"
                  :clearable="false"
                  class="treeselect-wide"
                  :append-to-body="true"
                />
              </div>
              <div class="filter-row__right">
                <div class="status-filters">
                  <label
                    v-for="status in statusOptions"
                    :key="status.id"
                    class="status-filter"
                  >
                    <input
                      v-model="selectedStatuses"
                      type="checkbox"
                      :value="status.id"
                    >
                    {{ status.label }}
                  </label>
                  <a
                    class="a-under status-filters__reset"
                    href="#"
                    @click.prevent="resetFilters"
                  >Сбросить</a>
                </div>
                <div class="filters-pagination">
                  <select
                    v-model.number="pageSize"
                    class="form-control page-size-select"
                  >
                    <option
                      v-for="size in pageSizeOptions"
                      :key="size"
                      :value="size"
                    >
                      {{ size }}
                    </option>
                  </select>
                  <Paginate
                    v-model="page"
                    :page-count="pages"
                    :page-range="2"
                    :margin-pages="1"
                    :click-handler="load"
                    prev-text="Назад"
                    next-text="Вперёд"
                    container-class="pagination"
                  />
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div
      v-if="loading && !loaded"
      class="not-loaded"
    >
      Загрузка...
    </div>
    <div
      v-else
      class="data"
    >
      <table class="table table-bordered table-condensed table-hover table-list">
        <colgroup>
          <col>
          <col width="72">
          <col width="12%">
          <col width="18%">
          <col width="105">
          <col width="105">
          <col width="105">
          <col width="14%">
          <col>
        </colgroup>
        <thead>
          <tr>
            <th>Больница</th>
            <th>№ заявки</th>
            <th>ФИО пациента</th>
            <th>Услуга</th>
            <th
              class="table-list__sortable table-list__date"
              @click="toggleSort('created')"
            >
              Создана
              <i :class="sortIcon('created')" />
            </th>
            <th
              class="table-list__sortable table-list__date"
              @click="toggleSort('accepted')"
            >
              Принята
              <i :class="sortIcon('accepted')" />
            </th>
            <th
              class="table-list__sortable table-list__date"
              @click="toggleSort('confirmed')"
            >
              Исполнена
              <i :class="sortIcon('confirmed')" />
            </th>
            <th class="table-list__doctor">
              ФИО врача
            </th>
            <th
              class="table-list__sortable"
              @click="toggleSort('status')"
            >
              Статус
              <i :class="sortIcon('status')" />
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in filteredRows"
            :key="row.id"
            :class="{ 'row-cito': row.cito }"
          >
            <td>{{ row.hospital }}</td>
            <td>
              <a
                class="a-under"
                :href="getDescriptiveHref(row.id)"
              >{{ row.id }}</a>
            </td>
            <td>{{ row.patient }}</td>
            <td>{{ row.research || '—' }}</td>
            <td class="table-list__date">
              {{ row.createdAt }}
            </td>
            <td class="table-list__date">
              <div class="accepted-cell">
                <span>{{ row.acceptedAt || '—' }}</span>
                <button
                  v-if="row.canCancelAccept"
                  class="btn btn-xs btn-default status-hide-btn"
                  title="Отменить принятие"
                  :disabled="togglingId === row.id"
                  @click.stop="cancelAccept(row)"
                >
                  отмена
                </button>
              </div>
            </td>
            <td class="table-list__date">
              {{ row.confirmedAt || '—' }}
            </td>
            <td class="table-list__doctor">
              {{ row.doctorFio }}
            </td>
            <td :class="statusCellClass(row.status)">
              <div class="status-cell">
                <span class="status-cell__label">
                  <span
                    v-if="row.cito && !row.hidden"
                    class="cito-badge"
                  >CITO</span>
                  {{ row.status }}
                </span>
                <button
                  v-if="row.canHide"
                  class="btn btn-xs btn-default status-hide-btn"
                  title="Скрыть заявку"
                  :disabled="togglingId === row.id"
                  @click.stop="toggleRequestCancel(row)"
                >
                  скр
                </button>
                <button
                  v-if="row.hidden"
                  class="btn btn-xs btn-default status-hide-btn"
                  title="Вернуть в работу"
                  :disabled="togglingId === row.id"
                  @click.stop="toggleRequestCancel(row)"
                >
                  показать
                </button>
              </div>
            </td>
          </tr>
          <tr v-if="filteredRows.length === 0">
            <td
              colspan="9"
              class="text-center"
            >
              нет данных
            </td>
          </tr>
        </tbody>
      </table>
      <div class="pagination-row">
        <div class="pagination-controls">
          <select
            v-model.number="pageSize"
            class="form-control page-size-select"
          >
            <option
              v-for="size in pageSizeOptions"
              :key="size"
              :value="size"
            >
              {{ size }}
            </option>
          </select>
          <Paginate
            v-model="page"
            :page-count="pages"
            :page-range="4"
            :margin-pages="2"
            :click-handler="load"
            prev-text="Назад"
            next-text="Вперёд"
            container-class="pagination"
          />
        </div>
      </div>
      <div class="founded">
        Найдено записей: <strong>{{ total }}</strong>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import {
  computed,
  onMounted,
  ref,
  watch,
} from 'vue';
import moment from 'moment';
import _ from 'lodash';
import Treeselect from '@riophae/vue-treeselect';
import Paginate from 'vuejs-paginate';
import '@riophae/vue-treeselect/dist/vue-treeselect.css';

import DateRange from '@/ui-cards/DateRange.vue';
import api from '@/api';
import useNotify from '@/hooks/useNotify';

interface FilterOption {
  id: number;
  label: string;
}

interface JournalRow {
  id: number;
  hospital: string;
  patient: string;
  research: string;
  doctorFio: string;
  createdAt: string;
  acceptedAt: string | null;
  confirmedAt: string | null;
  status: string;
  cito: boolean;
  hidden: boolean;
  canHide: boolean;
  canCancelAccept?: boolean;
}

const pageSizeOptions = [50, 100, 150];

type SortField = 'created' | 'accepted' | 'confirmed' | 'status';
type SortDir = 'asc' | 'desc';

const statusOptions = [
  { id: 'new', label: 'Новые' },
  { id: 'cito', label: 'CITO' },
  { id: 'accepted', label: 'В работе' },
  { id: 'confirmed', label: 'Исполнены' },
  { id: 'hidden', label: 'Скрытые' },
];

const getDefaultDateRange = (): [string, string] => {
  const today = moment().format('DD.MM.YYYY');
  return [today, today];
};

const notify = useNotify();

const maxPeriodDays = ref(40);
const selectedStatuses = ref<string[]>([]);
const dateRange = ref<[string, string]>(getDefaultDateRange());
const filters = ref({
  hospitalId: -1,
  doctorId: -1,
});
const hospitals = ref<FilterOption[]>([{ id: -1, label: 'Все' }]);
const doctors = ref<FilterOption[]>([{ id: -1, label: 'Все' }]);
const rows = ref<JournalRow[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(50);
const patientQuery = ref('');
const directionNumber = ref('');
const sortBy = ref<SortField | ''>('');
const sortDir = ref<SortDir>('desc');
const loaded = ref(false);
const loading = ref(false);
const togglingId = ref<number | null>(null);

const pages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)));

const parsedDirectionNumber = computed((): number | null | false => {
  const raw = directionNumber.value.trim();
  if (!raw) {
    return null;
  }
  if (!/^\d+$/.test(raw)) {
    return false;
  }
  const value = Number(raw);
  if (!Number.isInteger(value) || value <= 0) {
    return false;
  }
  return value;
});

const filteredRows = computed(() => {
  if (typeof parsedDirectionNumber.value === 'number') {
    return rows.value;
  }
  const query = patientQuery.value.trim().toLocaleLowerCase('ru');
  if (!query) {
    return rows.value;
  }
  return rows.value.filter((row) => (
    row.patient.toLocaleLowerCase('ru').startsWith(query)
  ));
});

const getDescriptiveHref = (pk: number) => (
  `/ui/results/descriptive#${encodeURIComponent(JSON.stringify({ pk }))}`
);

const sortIcon = (field: SortField) => {
  if (sortBy.value !== field) {
    return 'fa fa-sort table-list__sort-icon table-list__sort-icon--inactive';
  }
  return sortDir.value === 'asc'
    ? 'fa fa-sort-asc table-list__sort-icon'
    : 'fa fa-sort-desc table-list__sort-icon';
};

const statusCellClass = (status: string) => {
  if (status === 'CITO') {
    return 'table-list__status--cito';
  }
  if (status === 'В работе') {
    return 'table-list__status--accepted';
  }
  if (status === 'Исполнена') {
    return 'table-list__status--confirmed';
  }
  if (status === 'Скрыта') {
    return 'table-list__status--hidden';
  }
  return '';
};

const clampDateRange = (): boolean => {
  const from = moment(dateRange.value[0], 'DD.MM.YYYY', true);
  const to = moment(dateRange.value[1], 'DD.MM.YYYY', true);

  if (!from.isValid() || !to.isValid()) {
    return true;
  }

  const start = from.isAfter(to) ? to : from;
  const end = from.isAfter(to) ? from : to;

  if (end.diff(start, 'days') <= maxPeriodDays.value) {
    if (from.isAfter(to)) {
      dateRange.value = [start.format('DD.MM.YYYY'), end.format('DD.MM.YYYY')];
      return true;
    }
    return false;
  }

  notify.error(`Период не может превышать ${maxPeriodDays.value} дней`);
  dateRange.value = [
    end.clone().subtract(maxPeriodDays.value, 'days').format('DD.MM.YYYY'),
    end.format('DD.MM.YYYY'),
  ];
  return true;
};

const isDateRangeValid = () => {
  const from = moment(dateRange.value[0], 'DD.MM.YYYY', true);
  const to = moment(dateRange.value[1], 'DD.MM.YYYY', true);
  return from.isValid() && to.isValid();
};

const load = async (targetPage = 1) => {
  const directionPk = parsedDirectionNumber.value;
  const searchByNumber = typeof directionPk === 'number';

  if (!searchByNumber && !isDateRangeValid()) {
    return;
  }

  const payload: Record<string, unknown> = {
    hospitalId: filters.value.hospitalId,
    doctorId: filters.value.doctorId,
    statuses: selectedStatuses.value,
    sortBy: sortBy.value,
    sortDir: sortDir.value,
    offset: (targetPage - 1) * pageSize.value,
    limit: pageSize.value,
  };

  if (searchByNumber) {
    payload.directionNumber = directionPk;
  } else {
    payload.dateFrom = moment(dateRange.value[0], 'DD.MM.YYYY').format('DD.MM.YYYY');
    payload.dateTo = moment(dateRange.value[1], 'DD.MM.YYYY').format('DD.MM.YYYY');
  }

  page.value = targetPage;
  loading.value = true;

  try {
    const response = await api('requests/all-list', payload);

    if (response.error) {
      notify.error(response.error);
      return;
    }

    if (response.maxPeriodDays) {
      maxPeriodDays.value = response.maxPeriodDays;
    }

    rows.value = response.rows || [];
    total.value = response.total || 0;
    hospitals.value = response.hospitals || [{ id: -1, label: 'Все' }];
    doctors.value = response.doctors || [{ id: -1, label: 'Все' }];
    loaded.value = true;
  } catch (error) {
    notify.error('Ошибка загрузки журнала заявок');
    // eslint-disable-next-line no-console
    console.error('Ошибка загрузки журнала заявок:', error);
  } finally {
    loading.value = false;
  }
};

const toggleSort = (field: SortField) => {
  if (sortBy.value === field) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc';
  } else {
    sortBy.value = field;
    sortDir.value = 'asc';
  }
  load(1);
};

const debouncedLoad = _.debounce(() => {
  load(1);
}, 300);

const searchByDirectionNumber = () => {
  if (parsedDirectionNumber.value === false) {
    return;
  }
  debouncedLoad.cancel();
  load(1);
};

const onFiltersChange = () => {
  if (typeof parsedDirectionNumber.value === 'number') {
    return;
  }
  if (clampDateRange()) {
    return;
  }
  debouncedLoad();
};

const resetFilters = () => {
  selectedStatuses.value = [];
  dateRange.value = getDefaultDateRange();
  patientQuery.value = '';
  directionNumber.value = '';
  sortBy.value = '';
  sortDir.value = 'desc';
  filters.value = {
    hospitalId: -1,
    doctorId: -1,
  };
};

const cancelAccept = async (row: JournalRow) => {
  togglingId.value = row.id;
  try {
    const response = await api('requests/cancel-accept', {
      requestId: row.id,
      hospitalId: filters.value.hospitalId,
    });
    if (response.ok) {
      notify.ok('Принятие заявки отменено');
      await load(page.value);
      return;
    }
    notify.error(response.message || 'Нельзя отменить принятие');
  } catch (error) {
    notify.error('Ошибка при отмене принятия заявки');
    // eslint-disable-next-line no-console
    console.error('Ошибка при отмене принятия заявки:', error);
  } finally {
    togglingId.value = null;
  }
};

const toggleRequestCancel = async (row: JournalRow) => {
  togglingId.value = row.id;
  const wasHidden = row.hidden;
  try {
    const response = await api('directions/cancel', { pk: row.id });
    if (response.ok) {
      notify.ok(wasHidden ? 'Заявка возвращена в работу' : 'Заявка скрыта');
      await load(page.value);
      return;
    }
    if (response.forbidden) {
      notify.error('Нет прав на изменение заявки');
      return;
    }
    notify.error(response.message || (wasHidden ? 'Нельзя вернуть заявку в работу' : 'Нельзя скрыть заявку'));
  } catch (error) {
    notify.error(wasHidden ? 'Ошибка при возврате заявки в работу' : 'Ошибка при скрытии заявки');
    // eslint-disable-next-line no-console
    console.error('Ошибка при изменении статуса заявки:', error);
  } finally {
    togglingId.value = null;
  }
};

watch(selectedStatuses, onFiltersChange, { deep: true });
watch(() => filters.value.hospitalId, (newHospitalId, oldHospitalId) => {
  if (newHospitalId !== oldHospitalId) {
    filters.value.doctorId = -1;
  }
  onFiltersChange();
});
watch(() => filters.value.doctorId, onFiltersChange);
watch(dateRange, onFiltersChange, { deep: true });
watch(directionNumber, () => {
  if (parsedDirectionNumber.value === false) {
    return;
  }
  debouncedLoad();
});
watch(pageSize, () => {
  load(1);
});

onMounted(() => {
  load(1);
});
</script>

<style lang="scss" scoped>
.requests-journal {
  padding: 0 6px 6px;
}

.filters-sticky {
  position: sticky;
  top: 0;
  z-index: 20;
  background: #f5f5f5;
  padding-bottom: 2px;
}

.filters-panel {
  margin: 0;

  .panel-body {
    padding: 4px 6px;
  }

  .input-group > .input-group-addon {
    width: 82px;
    min-width: 82px;
    text-align: left;
    white-space: nowrap;
  }
}

$filter-label-width: 82px;

.filter-pair {
  display: grid;
  grid-template-columns: $filter-label-width max-content 8px $filter-label-width minmax(0, 1fr);
  row-gap: 4px;
  align-items: stretch;

  &__c1 {
    grid-column: 1;
  }

  &__c2 {
    grid-column: 2;
  }

  &__c4 {
    grid-column: 4;
  }

  &__c5 {
    grid-column: 5;
  }
}

.filter-line {
  display: flex;
  align-items: stretch;
  width: 100%;

  &__label {
    flex: 0 0 $filter-label-width;
    width: $filter-label-width;
    min-width: $filter-label-width;
    max-width: $filter-label-width;
    box-sizing: border-box;
    display: flex;
    align-items: center;
    padding: 6px 12px;
    font-size: 14px;
    font-weight: 400;
    line-height: 1.42857143;
    color: #fff;
    text-align: left;
    background-color: #aab2bd;
    border: 1px solid #96a0ad;
    border-radius: 4px 0 0 4px;
    white-space: nowrap;
  }

  &__control {
    flex: 1 1 0;
    min-width: 0;
    display: flex;
    align-items: stretch;

    &--split {
      gap: 8px;
    }
  }

  &__treeselect {
    flex: 1 1 0;
    min-width: 0;

    :deep(.vue-treeselect__control) {
      border-left: none !important;
      border-radius: 0 4px 4px 0 !important;
      height: 34px !important;
    }

    :deep(.vue-treeselect__placeholder),
    :deep(.vue-treeselect__single-value) {
      line-height: 34px !important;
    }
  }

  &__hospital {
    width: 100%;
    min-width: 0;
    display: flex;

    .filter-line__treeselect {
      width: 100%;
    }
  }

  &__number {
    display: flex;
    align-items: stretch;
    width: 0;
    min-width: 100%;
    overflow: hidden;

    .form-control {
      flex: 1 1 auto;
      width: auto;
      min-width: 0;
      height: 34px;
      border-left: none;
      border-radius: 0;
    }
  }

  &__number-btn {
    flex: 0 0 34px;
    width: 34px;
    height: 34px;
    margin: 0;
    padding: 0;
    border: 1px solid #ccc;
    border-left: none;
    border-radius: 0 4px 4px 0;
    background: #fff;
    color: #555;
    line-height: 32px;
  }

  &__date {
    width: max-content;
    justify-self: start;

    :deep(.input-daterange) {
      display: inline-flex;
      width: auto;
      margin: 0;

      .form-control {
        width: 80px;
        height: 34px;
        padding: 5px;
        border-radius: 0;
      }

      .form-control:first-child {
        border-left: none;
        border-radius: 0;
      }

      .form-control:last-child {
        border-radius: 0 4px 4px 0;
      }

      > .input-group-addon {
        display: flex;
        align-items: center;
        justify-content: center;
        min-width: 24px;
        height: 34px;
        padding: 5px 6px;
        border-radius: 0;
      }
    }
  }

  &__patient {
    min-width: 0;
    width: 100%;
    display: flex;
    align-items: stretch;

    .form-control {
      flex: 1 1 0;
      min-width: 0;
      height: 34px;
      border-left: none;
      border-radius: 0 4px 4px 0;
    }
  }
}

.filter-row {
  &--first {
    margin-bottom: 4px;
  }

  &__right {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    flex-wrap: nowrap;
    min-height: 34px;
    width: 100%;
    overflow-x: auto;
  }
}

.filters-pagination {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
  flex: 0 0 auto;
  white-space: nowrap;

  :deep(.pagination) {
    margin: 0;

    > li > a,
    > li > span {
      padding: 4px 8px;
      font-size: 12px;
    }
  }
}

.page-size-select {
  width: auto;
  min-width: 58px;
  height: 26px;
  padding: 2px 6px;
  flex: 0 0 auto;
}

.status-filters {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 4px 8px;
  flex: 1 1 auto;
  min-width: 0;

  &__reset {
    white-space: nowrap;
  }
}

.status-filter {
  margin: 0;
  font-weight: normal;
  cursor: pointer;
  white-space: nowrap;
  font-size: 13px;

  input {
    margin-right: 3px;
  }
}

.not-loaded {
  text-align: center;
  color: grey;
  padding: 20px;
}

.data {
  margin-top: 4px;
}

.pagination-row {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  margin-top: 8px;
  margin-bottom: 4px;
}

.pagination-controls {
  display: inline-flex;
  align-items: center;
  gap: 8px;

  :deep(.pagination) {
    margin: 0;
  }
}

.founded {
  text-align: center;
  padding: 5px;
}

.table-list {
  table-layout: fixed;
  margin-bottom: 0;

  td:nth-child(2) {
    text-align: center;
    white-space: nowrap;
  }

  td:nth-child(3) {
    word-break: break-word;
  }

  td:nth-child(4) {
    word-break: break-word;
  }

  &__date {
    white-space: nowrap;
    font-size: 12px;
    padding-left: 4px;
    padding-right: 4px;
  }

  &__doctor {
    word-break: break-word;
  }

  &__sortable {
    cursor: pointer;
    user-select: none;
    white-space: nowrap;
  }

  &__sort-icon {
    margin-left: 4px;
    font-size: 11px;

    &--inactive {
      opacity: 0.45;
    }
  }

  &__status--cito {
    border-right: 6px solid #d9534f;
  }

  &__status--accepted {
    border-right: 6px solid #046d93;
  }

  &__status--confirmed {
    border-right: 6px solid #049372;
  }

  &__status--hidden {
    border-right: 6px solid #aab2bd;
  }
}

.status-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;

  &__label {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }
}

.status-hide-btn {
  flex: 0 0 auto;
  padding: 0 4px;
  font-size: 10px;
  line-height: 1.4;
}

.accepted-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}

.row-cito {
  background-color: #fff8f0;
}

.cito-badge {
  display: inline-block;
  margin-right: 4px;
  padding: 0 4px;
  border-radius: 2px;
  background: #d9534f;
  color: #fff;
  font-size: 10px;
  font-weight: 700;
  vertical-align: middle;
}
</style>
