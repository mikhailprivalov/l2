<template>
  <div class="requests-journal">
    <div class="filters-sticky">
      <div class="panel panel-default panel-flt filters-panel">
        <div
          class="panel-body"
          style="overflow: visible;"
          @keyup.enter="search"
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
                  >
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
              <div class="filter-doctor-row">
                <div class="input-group treeselect-noborder-left filter-doctor-row__select">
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
                <div class="input-group treeselect-noborder-left filter-doctor-row__sign">
                  <span class="input-group-addon">Подпись МО</span>
                  <Treeselect
                    v-model="moSignFilter"
                    :multiple="false"
                    :disable-branch-nodes="true"
                    :options="moSignOptions"
                    placeholder="Не использовать"
                    :clearable="false"
                    class="treeselect-wide"
                    :append-to-body="true"
                  />
                </div>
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
                <button
                  type="button"
                  class="btn filters-search-btn"
                  :disabled="loading"
                  @click="search"
                >
                  Найти
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div
      v-if="loading"
      class="not-loaded"
    >
      Загрузка...
    </div>
    <div
      v-else-if="searched"
      class="data"
    >
      <div
        v-if="moSignMode"
        class="mo-sign-bar"
      >
        <div
          v-if="!hasCP"
          class="mo-sign-bar__status"
        >
          Плагин CSP не настроен
        </div>
        <select
          v-else-if="certificatesDisplay.length > 0"
          v-model="selectedCertificate"
          class="form-control mo-sign-bar__cert"
        >
          <option
            v-for="certificate in certificatesDisplay"
            :key="certificate.thumbprint"
            :value="certificate.thumbprint"
          >
            {{ certificate.name }}
          </option>
        </select>
        <div
          v-else
          class="mo-sign-bar__status"
        >
          Нет сертификатов
        </div>
        <button
          type="button"
          class="btn btn-default btn-primary-nb"
          :disabled="!hasAnyChecked || !selectedCertificate || signingProcess.progress"
          @click="listSign"
        >
          Подписать списком
        </button>
      </div>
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
          <col
            v-if="moSignMode"
            width="25"
          >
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
            <td
              v-if="moSignMode"
              :key="`check_${globalCheckStatus}`"
              class="x-cell"
            >
              <label
                v-if="hasToCheck"
                @click.prevent="toggleGlobalCheck"
              >
                <input
                  type="checkbox"
                  :checked="globalCheckStatus"
                >
              </label>
            </td>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in rows"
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
            <td
              v-if="moSignMode"
              class="x-cell"
            >
              <label v-if="canCheckRow(row)">
                <input
                  v-model="row.checked"
                  type="checkbox"
                >
              </label>
            </td>
          </tr>
          <tr v-if="rows.length === 0">
            <td
              :colspan="moSignMode ? 10 : 9"
              class="text-center"
            >
              нет данных
            </td>
          </tr>
        </tbody>
      </table>
      <div class="founded">
        Найдено записей: <strong>{{ total }}</strong>
      </div>
    </div>

    <div
      v-if="signingProcess.active"
      class="signing-root"
    >
      <div class="signing-inner">
        <div class="signing-header">
          Создание подписей как Медицинская организация
          <i
            v-if="signingProcess.progress"
            class="fa fa-spinner"
          />
          <i
            v-else
            class="fa fa-check"
          />
        </div>
        <ProgressBar
          size="large"
          :val="signPercent"
          :text="signProgressText"
          bar-transition="all 0.1s linear"
          text-position="bottom"
          text-align="left"
          :font-size="14"
          text-fg-color="#fff"
          bar-color="#049372"
        />
        <button
          type="button"
          class="btn btn-default btn-primary-nb"
          :disabled="signingProcess.progress"
          @click="closeSigning"
        >
          Закрыть и перезагрузить список
        </button>
        <table class="table table-condensed table-bordered">
          <thead>
            <tr>
              <th>Направление</th>
              <th>Документ</th>
              <th>Статус</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in signingProcess.log"
              :key="`${item.direction}_${item.type}`"
              :class="item.status ? 'tr-ok' : 'tr-error'"
            >
              <td>{{ item.direction }}</td>
              <td>{{ item.type }}</td>
              <td :class="item.status ? 'm-ok' : 'm-error'">
                {{ item.status ? 'ОК' : 'ОШИБКА' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import {
  computed,
  getCurrentInstance,
  onMounted,
  ref,
  watch,
} from 'vue';
import moment from 'moment';
import Treeselect from '@riophae/vue-treeselect';
import '@riophae/vue-treeselect/dist/vue-treeselect.css';
import ProgressBar from 'vue-simple-progress';
import {
  createDetachedSignature,
  createHash,
  getCertificate,
  getSystemInfo,
  getUserCertificates,
} from 'crypto-pro';

import DateRange from '@/ui-cards/DateRange.vue';
import api from '@/api';
import useNotify from '@/hooks/useNotify';
import { useStore } from '@/store';
import { convertSubjectNameToCertObject, convertSubjectNameToTitle, subjectNameHasOGRN } from '@/utils';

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
  totallySigned?: boolean;
  hasSnils?: boolean;
  checked?: boolean;
}

interface SignCertificate {
  thumbprint: string;
  name: string;
  subjectName: string;
}

interface SignLogItem {
  direction: number;
  type: string;
  status: boolean;
}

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
const store = useStore();
const root = getCurrentInstance()?.proxy?.$root as {
  $dialog: { confirm: (message: string) => Promise<unknown> };
} | undefined;
const MO_SIGN_ROLE = 'Медицинская организация';
const moSignOptions = [
  { id: 'none', label: 'Не использовать' },
  { id: 'required', label: 'Требуется' },
  { id: 'signed', label: 'Подписаны' },
];

const maxPeriodDays = ref(40);
const selectedStatuses = ref<string[]>([]);
const moSignFilter = ref('none');
const dateRange = ref<[string, string]>(getDefaultDateRange());
const filters = ref({
  hospitalId: -1,
  doctorId: -1,
});
const hospitals = ref<FilterOption[]>([{ id: -1, label: 'Все' }]);
const doctors = ref<FilterOption[]>([{ id: -1, label: 'Все' }]);
const rows = ref<JournalRow[]>([]);
const total = ref(0);
const patientQuery = ref('');
const directionNumber = ref('');
const sortBy = ref<SortField | ''>('');
const sortDir = ref<SortDir>('desc');
const searched = ref(false);
const loading = ref(false);
const togglingId = ref<number | null>(null);
const hasCP = ref(false);
const certificates = ref<Array<{ thumbprint: string; subjectName: string }>>([]);
const selectedCertificate = ref<string | null>(null);
const signingProcess = ref({
  active: false,
  progress: false,
  totalDocuments: 0,
  currentDocument: 0,
  currentOperation: '',
  log: [] as SignLogItem[],
});

interface SearchPayload {
  hospitalId: number;
  doctorId: number;
  statuses: string[];
  moSignFilter?: 'required' | 'signed';
  directionNumber?: number;
  dateFrom?: string;
  dateTo?: string;
  patientFamily?: string;
}

const searchPayload = ref<SearchPayload | null>(null);

const moSignMode = computed(() => searchPayload.value?.moSignFilter === 'required');

const canCheckRow = (row: JournalRow) => Boolean(row.hasSnils && !row.totallySigned);

const selectableRows = computed(() => rows.value.filter(canCheckRow));

const hasAnyChecked = computed(() => selectableRows.value.some(row => row.checked));

const rowsChecked = computed(() => selectableRows.value.filter(row => row.checked));

const globalCheckStatus = computed(() => (
  selectableRows.value.length > 0 && selectableRows.value.every(row => row.checked)
));

const hasToCheck = computed(() => selectableRows.value.length > 0);

const certificatesDisplay = computed((): SignCertificate[] => certificates.value
  .filter((certificate) => {
    const certObject = convertSubjectNameToCertObject(certificate.subjectName);
    return Boolean(certObject.OGRN || certObject['ОГРН']);
  })
  .map(certificate => ({
    thumbprint: certificate.thumbprint,
    name: convertSubjectNameToTitle(null, certificate.subjectName),
    subjectName: certificate.subjectName,
  })));

const selectedCertificateObject = computed(() => (
  certificates.value.find(certificate => certificate.thumbprint === selectedCertificate.value) || null
));

const noOGRN = computed(() => {
  if (!selectedCertificateObject.value) {
    return false;
  }
  return !subjectNameHasOGRN(null, selectedCertificateObject.value.subjectName);
});

const signPercent = computed(() => {
  if (!signingProcess.value.totalDocuments) {
    return 0;
  }
  return Math.ceil((signingProcess.value.currentDocument / signingProcess.value.totalDocuments) * 1000) / 10;
});

const signProgressText = computed(() => {
  const current = signingProcess.value.currentDocument;
  const documentTotal = signingProcess.value.totalDocuments;
  return `${signPercent.value}% – ${current}/${documentTotal} ${signingProcess.value.currentOperation}`;
});

const canSignAsMo = computed(() => (
  (store.getters.user_data?.eds_allowed_sign || []).includes(MO_SIGN_ROLE)
));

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

const applyFilterOptions = (response: {
  maxPeriodDays?: number;
  hospitals?: FilterOption[];
  doctors?: FilterOption[];
}) => {
  if (response.maxPeriodDays) {
    maxPeriodDays.value = response.maxPeriodDays;
  }
  if (response.hospitals) {
    hospitals.value = response.hospitals;
  }
  if (response.doctors) {
    doctors.value = response.doctors;
  }
};

const loadOptions = async () => {
  try {
    const response = await api('requests/all-list', {
      optionsOnly: true,
      hospitalId: filters.value.hospitalId,
    });
    if (response.error) {
      notify.error(response.error);
      return;
    }
    applyFilterOptions(response);
  } catch (error) {
    // eslint-disable-next-line no-console
    console.error('Ошибка загрузки фильтров журнала заявок:', error);
  }
};

const load = async () => {
  if (!searchPayload.value) {
    return;
  }

  loading.value = true;

  try {
    const response = await api('requests/all-list', {
      ...searchPayload.value,
      sortBy: sortBy.value,
      sortDir: sortDir.value,
    });

    if (response.error) {
      notify.error(response.error);
      return;
    }

    applyFilterOptions(response);
    rows.value = (response.rows || []).map((row: JournalRow) => ({ ...row, checked: false }));
    total.value = response.total || 0;
    searched.value = true;
  } catch (error) {
    notify.error('Ошибка загрузки журнала заявок');
    // eslint-disable-next-line no-console
    console.error('Ошибка загрузки журнала заявок:', error);
  } finally {
    loading.value = false;
  }
};

const search = () => {
  const directionPk = parsedDirectionNumber.value;
  if (directionPk === false) {
    notify.error('Некорректный номер');
    return;
  }

  const searchByNumber = typeof directionPk === 'number';
  if (!searchByNumber) {
    const from = moment(dateRange.value[0], 'DD.MM.YYYY', true);
    const to = moment(dateRange.value[1], 'DD.MM.YYYY', true);
    if (!from.isValid() || !to.isValid()) {
      return;
    }
    const start = from.isAfter(to) ? to : from;
    const end = from.isAfter(to) ? from : to;
    if (end.diff(start, 'days') > maxPeriodDays.value) {
      clampDateRange();
      return;
    }
    if (from.isAfter(to)) {
      dateRange.value = [start.format('DD.MM.YYYY'), end.format('DD.MM.YYYY')];
    }
  }

  const payload: SearchPayload = {
    hospitalId: filters.value.hospitalId,
    doctorId: filters.value.doctorId,
    statuses: [...selectedStatuses.value],
  };
  if (moSignFilter.value === 'required' || moSignFilter.value === 'signed') {
    payload.moSignFilter = moSignFilter.value;
  }
  if (searchByNumber) {
    payload.directionNumber = directionPk;
  } else {
    const [dateFrom, dateTo] = dateRange.value;
    payload.dateFrom = dateFrom;
    payload.dateTo = dateTo;
    const patientFamily = patientQuery.value.trim();
    if (patientFamily) {
      payload.patientFamily = patientFamily;
    }
  }

  searchPayload.value = payload;
  load();
};

const toggleGlobalCheck = () => {
  const newStatus = !globalCheckStatus.value;
  rows.value = rows.value.map(row => ({
    ...row,
    checked: newStatus && canCheckRow(row),
  }));
};

const loadEdsCertificates = async () => {
  try {
    await getSystemInfo();
    hasCP.value = true;
    try {
      certificates.value = await getUserCertificates();
    } catch (error) {
      certificates.value = [];
      // eslint-disable-next-line no-console
      console.error(error);
    }
  } catch (error) {
    hasCP.value = false;
    certificates.value = [];
    // eslint-disable-next-line no-console
    console.error(error);
  }
};

const closeSigning = async () => {
  signingProcess.value.active = false;
  signingProcess.value.progress = false;
  signingProcess.value.currentOperation = '';
  await load();
};

const listSign = async () => {
  if (!canSignAsMo.value) {
    notify.error('Нет роли для подписи от медицинской организации');
    return;
  }
  if (!selectedCertificate.value) {
    notify.error('Не выбран сертификат');
    return;
  }
  if (noOGRN.value) {
    notify.error('Отсутствует ОГРН в сертификате');
    return;
  }
  if (!hasAnyChecked.value || signingProcess.value.active) {
    return;
  }
  try {
    await root?.$dialog.confirm(`Подтвердите подпись всех выбранных документов как "${MO_SIGN_ROLE}"`);
  } catch (error) {
    return;
  }

  signingProcess.value = {
    active: true,
    progress: true,
    totalDocuments: 0,
    currentDocument: 0,
    currentOperation: '',
    log: [],
  };

  const certificate = await getCertificate(selectedCertificate.value);

  for (const row of rowsChecked.value) {
    try {
      signingProcess.value.currentOperation = `${row.id} получение документов`;
      const response = await api('/directions/eds/documents', { pk: row.id });
      if (response.error || !response.documents) {
        notify.error(response.message || `Ошибка подписи ${row.id}`);
        signingProcess.value.totalDocuments += 1;
        signingProcess.value.log.push({
          direction: row.id,
          type: '???',
          status: false,
        });
        signingProcess.value.currentDocument += 1;
        continue;
      }

      signingProcess.value.totalDocuments += response.documents.length;

      for (const document of response.documents) {
        if (document.signatures?.[MO_SIGN_ROLE]) {
          signingProcess.value.currentDocument += 1;
          continue;
        }
        const docTitle = `${row.id} ${document.type}`;
        const docToLog: SignLogItem = {
          direction: row.id,
          type: document.type,
          status: false,
        };
        try {
          let body = document.fileContent;
          if (document.type === 'PDF') {
            body = Uint8Array.from(atob(body), (char: string) => char.charCodeAt(0));
          }
          const bodyEncoded = typeof body === 'string' ? body : new Uint8Array(body);
          signingProcess.value.currentOperation = `${docTitle} создание подписи`;
          const hash = await createHash(bodyEncoded);
          const sign = await createDetachedSignature(selectedCertificate.value, hash);
          signingProcess.value.currentOperation = `${docTitle} отправка подписи`;
          const signResponse = await api('/directions/eds/add-sign', {
            pk: document.pk,
            sign,
            mode: MO_SIGN_ROLE,
            certThumbprint: selectedCertificate.value,
            certDetails: certificate ? {
              subjectName: certificate.subjectName,
              validFrom: certificate.validFrom,
              validTo: certificate.validTo,
            } : null,
          });
          if (signResponse.ok) {
            docToLog.status = true;
          }
        } catch (error) {
          notify.error('Ошибка создания подписи!');
          // eslint-disable-next-line no-console
          console.error(error);
        }
        signingProcess.value.log.push(docToLog);
        signingProcess.value.currentDocument += 1;
      }
    } catch (error) {
      notify.error(`Ошибка подписи ${row.id}`);
      signingProcess.value.totalDocuments += 1;
      signingProcess.value.currentDocument += 1;
      signingProcess.value.log.push({
        direction: row.id,
        type: '???',
        status: false,
      });
      // eslint-disable-next-line no-console
      console.error(error);
    }
  }

  signingProcess.value.progress = false;
  signingProcess.value.currentOperation = '';
};

const toggleSort = (field: SortField) => {
  if (sortBy.value === field) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc';
  } else {
    sortBy.value = field;
    sortDir.value = 'asc';
  }
  if (searched.value) {
    load();
  }
};

const resetFilters = () => {
  selectedStatuses.value = [];
  moSignFilter.value = 'none';
  dateRange.value = getDefaultDateRange();
  patientQuery.value = '';
  directionNumber.value = '';
  sortBy.value = '';
  sortDir.value = 'desc';
  filters.value = {
    hospitalId: -1,
    doctorId: -1,
  };
  searchPayload.value = null;
  rows.value = [];
  total.value = 0;
  searched.value = false;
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
      await load();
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
      await load();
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

watch(certificatesDisplay, (list) => {
  if (!list.length) {
    selectedCertificate.value = null;
    return;
  }
  if (!list.some(certificate => certificate.thumbprint === selectedCertificate.value)) {
    selectedCertificate.value = list[0].thumbprint;
  }
});

watch(dateRange, () => {
  clampDateRange();
}, { deep: true });
watch(() => filters.value.hospitalId, (newHospitalId, oldHospitalId) => {
  if (newHospitalId === oldHospitalId) {
    return;
  }
  filters.value.doctorId = -1;
  loadOptions();
});

onMounted(() => {
  loadOptions();
  loadEdsCertificates();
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
      border-radius: 0 4px 4px 0;
    }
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

.filter-doctor-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  margin-bottom: 4px;

  &__select {
    flex: 0 0 50%;
    width: 50%;
    max-width: 50%;
    min-width: 0;
    margin-bottom: 0;
  }

  &__sign {
    flex: 1 1 auto;
    min-width: 220px;
    margin-bottom: 0;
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

.filters-search-btn {
  flex: 0 0 auto;
  height: 34px;
  padding: 6px 16px;
  background-color: #049372;
  border-color: #049372;
  color: #fff;

  &:hover,
  &:focus,
  &:active {
    background-color: #037a60;
    border-color: #037a60;
    color: #fff;
  }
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

.mo-sign-bar {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  margin-bottom: 4px;

  &__cert {
    max-width: 520px;
    height: 34px;
  }

  &__status {
    color: #cf3a24;
    white-space: nowrap;
  }
}

.signing-root {
  position: fixed;
  width: 100%;
  height: 100%;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background-color: rgba(0, 0, 0, 0.8);
  z-index: 100000;
}

.signing-inner {
  margin: 0 auto;
  max-width: 1200px;
  width: 100%;
  padding: 50px 10px;
  height: 100%;
  overflow-y: auto;

  .btn {
    width: auto !important;
    margin: 10px auto 20px auto !important;
    display: block;
  }

  .table {
    background: #fff;
  }
}

.signing-header {
  text-align: center;
  margin-bottom: 10px;
  color: #fff;
  font-size: 20px;
  font-weight: bold;
}

.tr-ok {
  background-color: rgba(#049372, 0.1);
}

.tr-error {
  background-color: rgba(#930425, 0.1);
}

.m-ok {
  font-weight: bold;
  color: #049372;
}

.m-error {
  font-weight: bold;
  color: #930425;
}
</style>
