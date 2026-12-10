<template>
  <PageInnerLayout>
    <div
      class="workbench"
      :class="{ editing }"
    >
      <header class="bar">
        <div class="brand">
          <img
            src="./scanx.svg"
            width="32"
            height="32"
            alt=""
          >
          <strong>ScanX<small>SCAN EXPERT</small></strong>
        </div>
        <template v-if="!editing">
          <nav aria-label="Состояние заявки">
            <button
              v-for="tab in tabs"
              :key="tab.key"
              :aria-pressed="statusFilter === tab.key"
              @click="statusFilter = tab.key"
            >
              {{ tab.title }} <span>{{ tab.count }}</span>
            </button>
          </nav>
          <button
            class="plain"
            @click="openWorkloadReport"
          >
            Моя нагрузка
          </button>
        </template>
        <template v-else>
          <button
            class="plain"
            @click="leaveEditor"
          >
            <i class="fa fa-arrow-left" /> К заявкам
          </button>
          <strong>Протокол исследования</strong>
        </template>
      </header>
      <div
        v-show="!editing"
        class="filters"
      >
        <Treeselect
          v-model="selectedHospitalId"
          :options="hospitals"
          :clearable="false"
          :disabled="hospitalsLoading || busy"
          :multiple="false"
          :disable-branch-nodes="true"
          :append-to-body="true"
          placeholder="Выберите организацию"
          class="clinic"
        />
        <DateRange
          :key="dateRangeResetKey"
          v-model="dateRange"
        />
        <button
          class="plain"
          title="Сбросить период и фильтры"
          @click="resetSettings"
        >
          <i class="fa fa-refresh" />
        </button>
        <form
          class="by-number"
          @submit.prevent="searchByNumber"
        >
          <input
            v-model.trim="numberToSearch"
            :disabled="!ready || busy"
            class="form-control"
            inputmode="numeric"
            placeholder="№ заявки"
            aria-label="Номер заявки"
          >
          <button
            class="plain"
            :disabled="!numberToSearch || busy || !ready"
          >
            Найти по номеру
          </button>
        </form>
      </div>
      <main class="panes">
        <section
          v-show="!editing"
          class="queue panel-box"
        >
          <div class="journal-head">
            <h2>Журнал исследований <small>{{ rows.length }}</small></h2>
            <label>
              <input
                v-model="urgentOnly"
                type="checkbox"
              >
              Только CITO
            </label>
          </div>
          <div class="area-filter">
            <input
              v-model="query"
              type="search"
              class="form-control"
              placeholder="Фамилия, услуга, клиника или номер"
              aria-label="Поиск в списке"
            >
            <select
              v-model="area"
              class="form-control"
              aria-label="Область исследования"
            >
              <option value="">
                Все области
              </option>
              <option
                v-for="name in areas"
                :key="name"
                :value="name"
              >
                {{ name }}
              </option>
            </select>
            <button
              v-if="area || query || urgentOnly || limitedDepartments"
              class="plain"
              @click="clearArea"
            >
              Сбросить
            </button>
          </div>
          <div
            v-if="filterDepartments.length"
            class="departments"
          >
            <button
              class="plain"
              :aria-pressed="!limitedDepartments"
              @click="selectAllDepartments"
            >
              Все отделения
            </button>
            <button
              v-for="department in filterDepartments"
              :key="department"
              class="plain"
              :aria-pressed="limitedDepartments && isDepartmentSelected(department)"
              @click="toggleDepartment(department)"
            >
              {{ department }}
            </button>
          </div>
          <div
            v-if="listError"
            class="warning"
            role="alert"
          >
            {{ listError }}
          </div>
          <div class="requests-list__items">
            <button
              v-for="row in rows"
              :key="row.id"
              class="entry"
              :data-request="row.id"
              :aria-pressed="selectedRequest && row.id === selectedRequest.id ? 'true' : 'false'"
              :disabled="busy"
              @click="choose(row)"
            >
              <span class="time">{{ row.datetime }}<small>{{ row.orderDate }}</small></span>
              <span class="summary">
                <strong>{{ row.patient }}</strong>
                <b
                  v-if="row.cito"
                  class="urgent"
                >CITO</b>
                <span>{{ row.research }}</span>
                <small>{{ row.podrzdeleniye }} · {{ row.clinic }}</small>
                <small v-if="row.waitFill && row.accepted && row.acceptedBy">
                  {{ row.acceptedByCurrentUser ? 'У меня в работе' : 'В работе у врача ' + row.acceptedBy }}
                </small>
              </span>
              <span class="number">№ {{ row.id }}<small>{{ stateLabel(row) }}</small></span>
            </button>
            <div
              v-if="!rows.length && !listError"
              class="placeholder"
            >
              {{ initialLoading || hospitalsLoading ? 'Загрузка…' : 'Нет заявок по выбранным условиям' }}
            </div>
          </div>
        </section>
        <aside
          v-if="selectedRequest && sameDirection"
          class="detail panel-box"
        >
          <div
            :key="selectedRequest.id"
            class="detail-body"
          >
            <div
              v-if="!editing && !selectionInList"
              class="warning"
            >
              Открытая заявка не входит в текущую выборку.
            </div>
            <div class="headline">
              <span>Заявка № {{ selectedRequest.id }}</span>
              <b class="state">{{ stateLabel(selectedRequest) }}</b>
            </div>
            <h1>{{ currentForm?.patient?.fio_age || selectedRequest.patient }}</h1>
            <div class="tags">
              <b
                v-if="selectedRequest.cito || requestParams?.isCito"
                class="urgent"
              >CITO</b>
              <b
                v-if="requestParams?.isDynamic"
                class="urgent"
              >Динамика</b>
              <b
                v-if="requestParams?.isExpress"
                class="urgent"
              >Экспресс</b>
            </div>
            <div class="service-name">
              {{ selectedRequest.research }}
            </div>
            <div
              v-for="item in studyLinks"
              :key="item.pk"
              class="links"
            >
              <span v-if="studyLinks.length > 1">{{ item.title }}</span>
              <a
                v-if="item.pacs"
                :href="item.pacs"
                target="_blank"
                rel="noopener"
                class="plain"
              >
                <i class="fa fa-camera" /> Открыть снимки
              </a>
              <a
                v-if="item.all"
                :href="item.all"
                target="_blank"
                rel="noopener"
                class="plain"
              >Все снимки</a>
            </div>
            <div
              v-if="!editing && previewError"
              class="warning"
            >
              {{ previewError }}
            </div>
            <div
              v-if="!editing && loadingPreview"
              class="muted"
            >
              Загружаю сведения…
            </div>
            <div
              v-if="paramsError"
              class="warning"
            >
              {{ paramsError }}
            </div>
            <button
              v-if="!editing && (previewError || paramsError)"
              class="plain"
              @click="choose(selectedRequest)"
            >
              Обновить
            </button>
            <nav
              v-if="editing && headings.length"
              class="jump"
              aria-label="Перейти к полю протокола"
            >
              <strong>Поля протокола</strong>
              <button
                v-for="(heading, index) in headings"
                :key="index"
                @click="jumpTo(index)"
              >
                {{ heading }}
              </button>
            </nav>
            <dl>
              <dt>Организация</dt><dd>{{ selectedRequest.clinic }}</dd>
              <template v-if="selectedRequest.acceptedBy">
                <dt>Принял</dt><dd>{{ selectedRequest.acceptedBy }} {{ selectedRequest.acceptedAt }}</dd>
              </template>
              <template v-if="requestParams">
                <template v-if="requestParams.researchDate || requestParams.researchTime">
                  <dt>Исследование</dt><dd>{{ requestParams.researchDate }} {{ requestParams.researchTime }}</dd>
                </template>
                <template v-if="requestParams.anamnesis">
                  <dt>Анамнез</dt><dd class="clinical">
                    {{ requestParams.anamnesis }}
                  </dd>
                </template>
                <template v-if="requestParams.comment">
                  <dt>Комментарий</dt><dd class="clinical">
                    {{ requestParams.comment }}
                  </dd>
                </template>
                <template v-if="requestParams.textContrast || requestParams.contrastAmount">
                  <dt>Контраст</dt><dd>
                    {{ requestParams.textContrast }}
                    <span v-if="requestParams.contrastAmount">{{ requestParams.contrastAmount }} мл</span>
                  </dd>
                </template>
                <template v-if="requestParams.dose != null">
                  <dt>Доза</dt><dd>{{ requestParams.dose }} мЗв</dd>
                </template>
                <template v-if="requestParams.requestCode">
                  <dt>Код заявки</dt><dd>{{ requestParams.requestCode }}</dd>
                </template>
                <dt>Создал</dt><dd>{{ requestParams.creator }} {{ requestParams.createdAt }}</dd>
                <dt>Изображения в заявке</dt>
                <dd>
                  <button
                    v-if="requestImages.length"
                    class="plain"
                    @click="showImageModal = true"
                  >
                    Сведения об изображениях ({{ requestImages.length }})
                  </button>
                  <span v-else>{{ requestParams.hasImage ? 'Привязаны' : 'Нет привязанных изображений' }}</span>
                </dd>
                <template v-if="requestParams.files && requestParams.files.length">
                  <dt>Файлы</dt>
                  <dd>
                    <a
                      v-for="file in requestParams.files"
                      :key="file.url"
                      :href="file.url"
                      target="_blank"
                      rel="noopener"
                    >{{ file.name }}</a>
                  </dd>
                </template>
              </template>
            </dl>
          </div>
          <footer class="actions">
            <button
              v-if="canCancel"
              class="plain"
              :disabled="busy"
              @click="setAccepted(false)"
            >
              Отменить принятие
            </button>
            <button
              v-if="selectedRequest.waitFill && !selectedRequest.accepted"
              class="primary"
              :disabled="busy"
              @click="setAccepted(true)"
            >
              Принять в работу
            </button>
            <button
              v-if="!editing"
              :class="selectedRequest.accepted || !selectedRequest.waitFill ? 'primary' : 'plain'"
              :disabled="busy"
              @click="openEditor"
            >
              {{ selectedRequest.waitFill ? 'Открыть протокол' : 'Протокол и печать' }}
            </button>
          </footer>
        </aside>
        <aside
          v-else-if="editing"
          class="panel-box placeholder"
        >
          Сведения о направлении приведены в форме Л2.
        </aside>
        <aside
          v-else
          class="panel-box placeholder"
        >
          Выберите заявку в журнале
        </aside>
        <section
          v-if="editing && selectedRequest"
          ref="native"
          class="native panel-box"
          @input.capture="touched = true"
          @change.capture="touched = true"
        >
          <div
            v-if="!sameDirection"
            class="warning"
          >
            Сейчас открыто другое направление. Сверьте номер и данные пациента в форме Л2.
          </div>
          <div
            v-if="!currentForm?.ok"
            class="placeholder"
          >
            Если форма не открывается, проверьте сообщение Л2 и права на услугу.
          </div>
          <ResultsParaclinic
            ref="editor"
            :key="selectedRequest.id"
            :direction-id-to-open="selectedRequest.id"
            forced-results-top
          >
            <template #before-researches>
              <div
                v-if="missingForms.length"
                class="warning"
              >
                Л2 не вернула полей для заполнения. Проверьте форму услуги в конструкторе.
                {{ missingForms.join(', ') }}
              </div>
            </template>
          </ResultsParaclinic>
        </section>
      </main>
    </div>
    <Modal
      v-if="showImageModal && requestImages.length"
      show-footer="true"
      white-bg="true"
      max-width="700px"
      margin-left-right="auto"
      @close="showImageModal = false"
    >
      <span slot="header">{{ imageModalTitle }}</span>
      <div
        slot="body"
        class="image-modal-body"
      >
        <div
          v-for="image in requestImages"
          :key="image.id"
          class="image-detail-card"
        >
          <div
            v-if="requestImages.length > 1"
            class="section-title"
          >
            Изображение #{{ image.id }}
          </div>
          <div class="details-section">
            <div class="section-title">
              Данные пациента
            </div>
            <div class="detail-row">
              <span class="detail-label">Фамилия:</span>
              <span
                class="detail-value"
                :class="{ 'empty-value': !image.family }"
              >{{ image.family || '(не указана)' }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Имя:</span>
              <span
                class="detail-value"
                :class="{ 'empty-value': !image.name }"
              >{{ image.name || '(не указано)' }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Отчество:</span>
              <span
                class="detail-value"
                :class="{ 'empty-value': !image.patronymic }"
              >{{ image.patronymic || '(не указано)' }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Дата рождения:</span>
              <span
                class="detail-value"
                :class="{ 'empty-value': !image.birthday }"
              >{{ image.birthday || '(не указана)' }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Пол:</span>
              <span
                class="detail-value"
                :class="{ 'empty-value': !image.sex }"
              >{{ image.sex || '(не указан)' }}</span>
            </div>
          </div>

          <div class="details-section">
            <div class="section-title">
              Идентификаторы
            </div>
            <div class="detail-row">
              <span class="detail-label">ID пациента:</span>
              <span
                class="detail-value"
                :class="{ 'empty-value': !image.patientId }"
              >{{ image.patientId || '(отсутствует)' }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">ID заказа:</span>
              <span
                class="detail-value"
                :class="{ 'empty-value': !image.orderId }"
              >{{ image.orderId || '(отсутствует)' }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Study Instance UID:</span>
              <span
                class="detail-value small-text"
                :class="{ 'empty-value': !image.studyInstanceUidTag }"
              >{{ image.studyInstanceUidTag || '(отсутствует)' }}</span>
            </div>
          </div>

          <div class="details-section">
            <div class="section-title">
              Оборудование
            </div>
            <div class="detail-row">
              <span class="detail-label">Название:</span>
              <span
                class="detail-value"
                :class="{ 'empty-value': !image.equipmentTitle }"
              >{{ image.equipmentTitle || '(не определено)' }}</span>
            </div>
          </div>

          <div class="details-section">
            <div class="section-title">
              Даты
            </div>
            <div class="detail-row">
              <span class="detail-label">Создано:</span>
              <span class="detail-value">{{ image.createdAt }}</span>
            </div>
          </div>
        </div>
      </div>
      <div slot="footer">
        <button
          class="btn btn-blue-nb"
          @click="showImageModal = false"
        >
          Закрыть
        </button>
      </div>
    </Modal>
  </PageInnerLayout>
</template>

<script setup lang="ts">
import {
  computed, getCurrentInstance, onBeforeUnmount, onMounted, ref, watch,
} from 'vue';
import { onBeforeRouteLeave } from 'vue-router/composables';
import moment from 'moment';
import Treeselect from '@riophae/vue-treeselect';
import '@riophae/vue-treeselect/dist/vue-treeselect.css';

import Modal from '@/ui-cards/Modal.vue';
import ResultsParaclinic from '@/pages/ResultsParaclinic.vue';
import PageInnerLayout from '@/layouts/PageInnerLayout.vue';
import DateRange from '@/ui-cards/DateRange.vue';
import api from '@/api';
import directionsPoint from '@/api/directions-point';
import useNotify from '@/hooks/useNotify';
import { useStore } from '@/store';

import {
  classify, normalize, ordered, OTHER,
} from './regions';
import type { Request as BaseRequest } from '../RequestsFill/RequestCard.vue';

type Request = BaseRequest & { acceptedBy?: string; acceptedAt?: string };
type Row = {
  pk: number;
  pacs?: string;
  pacsStudies?: string;
  confirmed: boolean;
  research: {
    title: string;
    is_paraclinic: boolean;
    groups?: { fields?: { value: unknown }[] }[];
  };
};
type Form = {
  ok: boolean;
  message?: string;
  direction?: { pk: number; all_confirmed: boolean };
  patient?: { fio_age: string };
  researches?: Row[];
  has_microbiology?: boolean;
};
type StatusFilter = 'new' | 'accepted' | 'done' | 'all';
const store = useStore();
const notify = useNotify();
const root = getCurrentInstance().proxy.$root;
const MAX_PERIOD_DAYS = 40;
const getDefaultDateRange = (): [string, string] => [
  moment().subtract(10, 'days').format('DD.MM.YYYY'), moment().format('DD.MM.YYYY'),
];
const dateRange = ref(getDefaultDateRange());
const dateRangeResetKey = ref(0);
const hospitals = ref<{ id: number; label: string }[]>([]);
const selectedHospitalId = ref(-1);
const hospitalsLoading = ref(true);
const ready = ref(false);
const filterDepartments = ref<string[]>([]);
const selectedDepartments = ref<Set<string>>(new Set());
const statusFilter = ref<StatusFilter>('new');
const requests = ref<Request[]>([]);
const initialLoading = ref(false);
const busy = ref(false);
const listError = ref('');
const paramsError = ref('');
const previewError = ref('');
const loadingPreview = ref(false);
const selectedRequest = ref<Request | null>(null);
const preview = ref<Form | null>(null);
const editing = ref(false);
const editor = ref<{ data: Form; has_changed: boolean } | null>(null);
const currentForm = computed(() => (editing.value ? editor.value?.data : preview.value));
const sameDirection = computed(() => !currentForm.value?.direction
  || Number(currentForm.value.direction.pk) === selectedRequest.value?.id);
const missingForms = computed(() => (currentForm.value?.researches || [])
  .filter(row => !row.confirmed && row.research.is_paraclinic && !row.research.groups?.some(group => group.fields?.length))
  .map(row => row.research.title));
const studyLinks = computed(() => {
  const form = currentForm.value;
  if (!sameDirection.value || !form?.ok || form.has_microbiology) return [];
  return (form.researches || []).filter(r => r.pacs || r.pacsStudies).map(r => ({
    pk: r.pk, title: r.research.title, pacs: r.pacs, all: r.pacsStudies,
  }));
});
// The native form decides which fields are visible. The index only scrolls that form.
const native = ref<HTMLElement | null>(null);
const headings = ref<string[]>([]);
let observer: MutationObserver | undefined;
const visibleTitles = () => Array.from(native.value?.querySelectorAll<HTMLElement>(
  '.results-editor .fields .field-title, .results-editor .fields .wide-field-title',
) || []).filter(el => el.offsetHeight && el.textContent.trim());
const updateTitles = () => {
  const next = visibleTitles().map(el => el.textContent.trim());
  if (next.length !== headings.value.length || next.some((v, i) => headings.value[i] !== v)) headings.value = next;
};
watch(native, (el) => {
  observer?.disconnect();
  updateTitles();
  if (!el) return;
  observer = new MutationObserver(updateTitles);
  observer.observe(el, {
    subtree: true, childList: true, attributes: true, attributeFilter: ['style', 'hidden'],
  });
});
const jumpTo = (index: number) => {
  const label = visibleTitles()[index];
  const scroll = native.value?.querySelector<HTMLElement>('.results-editor');
  if (!label || !scroll || label.textContent.trim() !== headings.value[index]) return;
  const header = label.closest('.results-editor > div')?.querySelector('.research-title');
  const top = label.getBoundingClientRect().top - scroll.getBoundingClientRect().top;
  scroll.scrollTop += top - (header?.getBoundingClientRect().height || 0) - 12;
};

const showImageModal = ref(false);
const requestParams = ref<any>(null);
const requestImages = computed(() => {
  const images = requestParams.value?.images;
  if (Array.isArray(images) && images.length) {
    return images;
  }
  if (requestParams.value?.imageData) {
    return [requestParams.value.imageData];
  }
  return [];
});
const imageModalTitle = computed(() => {
  if (requestImages.value.length > 1) {
    return 'Детали изображений';
  }
  const imageId = requestImages.value[0]?.id;
  if (imageId) {
    return `Детали изображения #${imageId}`;
  }
  return 'Детали изображения';
});
const numberToSearch = ref<string>('');

const area = ref('');
const query = ref('');
const urgentOnly = ref(false);
const zoneOf = (row: Request) => classify(normalize(row.research))?.zone || OTHER;
const areas = computed(() => {
  const present = new Set(requests.value.map(zoneOf));
  if (area.value) present.add(area.value);
  return [...ordered, OTHER].filter(name => present.has(name));
});
const stateOf = (r: Request): 'new' | 'accepted' | 'done' => {
  if (!r.waitFill) return 'done';
  return r.accepted ? 'accepted' : 'new';
};
const stateLabel = (r: Request) => ({
  new: 'Новая', accepted: 'В работе', done: 'Исполнена', all: 'Все',
}[stateOf(r)]);
const isDepartmentSelected = (name: string) => selectedDepartments.value.has(name);
const selectAllDepartments = () => {
  selectedDepartments.value = new Set(filterDepartments.value);
};
const limitedDepartments = computed(() => filterDepartments.value.length !== selectedDepartments.value.size);
const clearArea = () => {
  area.value = '';
  query.value = '';
  urgentOnly.value = false;
  selectAllDepartments();
};
const toggleDepartment = (name: string) => {
  const next = limitedDepartments.value ? new Set(selectedDepartments.value) : new Set<string>();
  if (next.has(name)) next.delete(name);
  else next.add(name);
  if (next.size) selectedDepartments.value = next;
  else selectAllDepartments();
};
const filtered = computed(() => {
  const words = normalize(query.value).split(' ');
  return requests.value.filter(r => {
    if (filterDepartments.value.length && !isDepartmentSelected(r.podrzdeleniye || '-')) return false;
    if (urgentOnly.value && !r.cito) return false;
    if (area.value && zoneOf(r) !== area.value) return false;
    const text = normalize([r.id, r.patient, r.family, r.research, r.clinic].join(' '));
    return words.every(w => text.includes(w));
  });
});
const matchesStatus = (r: Request, key: StatusFilter) => key === 'all' || stateOf(r) === key;
const tabs = computed(() => ([
  { key: 'new', title: 'Новые' },
  { key: 'accepted', title: 'Мои в работе' },
  { key: 'done', title: 'Исполненные' },
  { key: 'all', title: 'Все' },
] as const).map(tab => ({
  ...tab, count: filtered.value.filter(r => matchesStatus(r, tab.key)).length,
})));
const rows = computed(() => filtered.value.filter(r => matchesStatus(r, statusFilter.value)));
const selectionInList = computed(() => rows.value.some(r => r.id === selectedRequest.value?.id));
const resetSettings = () => {
  clearArea();
  numberToSearch.value = '';
  dateRange.value = getDefaultDateRange();
  dateRangeResetKey.value += 1;
};
const clampDateRange = (): boolean => {
  const from = moment(dateRange.value[0], 'DD.MM.YYYY', true);
  const to = moment(dateRange.value[1], 'DD.MM.YYYY', true);

  if (!from.isValid() || !to.isValid()) {
    return false;
  }

  const start = from.isAfter(to) ? to : from;
  const end = from.isAfter(to) ? from : to;

  if (end.diff(start, 'days') <= MAX_PERIOD_DAYS) {
    if (from.isAfter(to)) {
      dateRange.value = [start.format('DD.MM.YYYY'), end.format('DD.MM.YYYY')];
      return true;
    }
    return false;
  }

  notify.error(`Период не может превышать ${MAX_PERIOD_DAYS} дней`);
  dateRange.value = [
    end.clone().subtract(MAX_PERIOD_DAYS, 'days').format('DD.MM.YYYY'),
    end.format('DD.MM.YYYY'),
  ];
  return true;
};

const openWorkloadReport = () => {
  const [dateStart, dateEnd] = dateRange.value;
  window.open(
    `/statistic/xls?type=statistics-workload&date-start=${encodeURIComponent(dateStart)}&date-end=${encodeURIComponent(dateEnd)}`,
    '_blank',
  );
};

let listVersion = 0;
let selectionVersion = 0;
let searchVersion = 0;
let inFlight = false;
const loadAllRequests = async () => {
  if (!ready.value) return;
  const version = ++listVersion;
  inFlight = true;
  initialLoading.value = !requests.value.length;
  const [dateFrom, dateTo] = dateRange.value;
  const hospitalId = selectedHospitalId.value;
  try {
    const results = await Promise.all([false, true].map(isDone => api('requests/by-status', {
      dateFrom, dateTo, hospitalId, isDone,
    })));
    if (version !== listVersion || hospitalId !== selectedHospitalId.value) return;
    if (results.some(res => !Array.isArray(res?.rows) || res.error)) {
      listError.value = results.find(res => res?.error)?.error || 'Журнал не обновился. Проверьте соединение.';
      return;
    }
    const unique = new Map<number, Request>();
    results.forEach(res => res.rows.forEach((r: Request) => unique.set(r.id, r)));
    requests.value = [...unique.values()];
    const names = [...new Set(requests.value.map(r => r.podrzdeleniye || '-'))].sort((a, b) => a.localeCompare(b, 'ru'));
    const active = limitedDepartments.value ? names.filter(isDepartmentSelected) : names;
    filterDepartments.value = names;
    selectedDepartments.value = new Set(active.length ? active : names);
    if (selectedRequest.value && unique.has(selectedRequest.value.id)) {
      selectedRequest.value = unique.get(selectedRequest.value.id);
    }
    listError.value = '';
  } finally {
    if (version === listVersion) {
      initialLoading.value = false;
      inFlight = false;
    }
  }
};

const clearSelection = () => {
  selectionVersion += 1;
  searchVersion += 1;
  selectedRequest.value = null;
  preview.value = null;
  requestParams.value = null;
  showImageModal.value = false;
};

const choose = (row: Request) => {
  if (editing.value) return;
  searchVersion += 1;
  const version = ++selectionVersion;
  const hospitalId = selectedHospitalId.value;
  const current = () => version === selectionVersion && hospitalId === selectedHospitalId.value
    && row.id === selectedRequest.value?.id;
  selectedRequest.value = row;
  requestParams.value = null;
  preview.value = null;
  paramsError.value = '';
  previewError.value = '';
  showImageModal.value = false;
  loadingPreview.value = true;
  api('requests/params', { requestId: row.id, hospitalId }).then(res => {
    if (!current()) return;
    requestParams.value = res?.params || null;
    if (!requestParams.value) paramsError.value = res?.message || 'Не удалось получить сведения о заявке.';
  });
  // Only for the summary and the links returned by L2. The native editor loads its own fresh form.
  directionsPoint.getParaclinicForm({ pk: row.id }).then((form: Form) => {
    if (!current()) return;
    loadingPreview.value = false;
    if (!form?.ok || Number(form.direction?.pk) !== row.id) {
      previewError.value = form?.message || 'Л2 не вернула форму для этой заявки.';
      return;
    }
    preview.value = form;
  });
};

const searchByNumber = async () => {
  if (!ready.value || busy.value || editing.value) return;
  if (!/^\d+$/.test(numberToSearch.value)) {
    notify.error('Введите номер заявки цифрами');
    return;
  }
  clearSelection();
  const version = searchVersion;
  const hospitalId = selectedHospitalId.value;
  const result = await api('requests/by-number', { number: numberToSearch.value, hospitalId });
  if (version !== searchVersion || hospitalId !== selectedHospitalId.value || editing.value || busy.value) return;
  if (result?.request) {
    choose(result.request);
    numberToSearch.value = '';
  } else {
    notify.error(result?.error || 'Заявка не найдена');
  }
};

const now = ref(Date.now());
const canCancel = computed(() => {
  const r = selectedRequest.value;
  return r?.waitFill && r.accepted && r.acceptedByCurrentUser
    && !store.getters.modules.request_accept_doctor_cannot_cancel
    && (!r.doctorCancelAcceptUntilTs || now.value <= r.doctorCancelAcceptUntilTs);
});
const touched = ref(false);
const openEditor = () => {
  searchVersion += 1;
  touched.value = false;
  editing.value = true;
};
const setAccepted = async (accept: boolean) => {
  const r = selectedRequest.value;
  if (!r || busy.value) return;
  // eslint-disable-next-line no-alert
  if (!accept && !window.confirm(`Отменить принятие заявки № ${r.id}?`)) return;
  const hospitalId = selectedHospitalId.value;
  const version = selectionVersion;
  busy.value = true;
  try {
    const result = await api(accept ? 'requests/accept' : 'requests/cancel-accept', { requestId: r.id, hospitalId });
    if (version !== selectionVersion || hospitalId !== selectedHospitalId.value) return;
    if (!result?.ok) {
      notify.error(result?.message || 'Л2 не подтвердила изменение статуса.');
      const fresh = await api('requests/by-number', { number: String(r.id), hospitalId });
      if (version === selectionVersion && hospitalId === selectedHospitalId.value && fresh?.request?.id === r.id) {
        selectedRequest.value = fresh.request;
      }
      return;
    }
    selectedRequest.value = {
      ...r,
      accepted: accept,
      acceptedByCurrentUser: accept,
      acceptedBy: undefined,
      acceptedAt: undefined,
      doctorCancelAcceptUntilTs: accept ? result.doctorCancelAcceptUntilTs : null,
    };
    if (accept) {
      statusFilter.value = 'accepted';
      if (!editing.value) openEditor();
    } else {
      statusFilter.value = 'new';
    }
  } finally {
    busy.value = false;
    loadAllRequests();
  }
};

// Observe native fields for navigation warnings only. Never copy them into a save or print request.
const signature = computed(() => JSON.stringify((editor.value?.data?.researches || [])
  .filter(row => !row.confirmed)
  .map(row => row.research.groups?.map(g => g.fields?.map(f => f.value)))));
let baseline = '';
watch(() => editor.value?.data?.direction?.pk, () => {
  baseline = signature.value;
  touched.value = false;
});
const unsaved = () => editing.value && (touched.value || editor.value?.has_changed || signature.value !== baseline);
const canLeave = () => {
  if (busy.value) return false;
  // eslint-disable-next-line no-alert
  return !unsaved() || window.confirm('В протоколе могут остаться несохранённые изменения. Закрыть его?');
};
const unload = (e: BeforeUnloadEvent) => {
  if (unsaved()) {
    e.preventDefault();
    e.returnValue = '';
  }
};
onBeforeRouteLeave((to, from, next) => {
  if (canLeave()) next();
  else next(false);
});
const leaveEditor = () => {
  if (!editing.value || !canLeave()) return;
  editing.value = false;
  if (selectedRequest.value) choose(selectedRequest.value);
  loadAllRequests();
};
const changed = () => {
  const form = editor.value?.data;
  if (form?.researches?.length === 1 || form?.direction?.all_confirmed) {
    baseline = signature.value;
    touched.value = false;
  }
  if (sameDirection.value && form?.direction && selectedRequest.value) {
    selectedRequest.value = { ...selectedRequest.value, waitFill: !form.direction.all_confirmed };
  }
  loadAllRequests();
};

// Do not leave an unrelated patient selected when the physician changes the list.
watch([query, area, urgentOnly, statusFilter, () => (
  limitedDepartments.value ? [...selectedDepartments.value].sort().join('\n') : ''
)], () => {
  if (!editing.value && !busy.value && !selectionInList.value) clearSelection();
});
watch(dateRange, () => {
  if (!clampDateRange()) {
    if (!editing.value) clearSelection();
    requests.value = [];
    loadAllRequests();
  }
}, { deep: true });
watch(selectedHospitalId, () => {
  filterDepartments.value = [];
  clearArea();
  numberToSearch.value = '';
  requests.value = [];
  clearSelection();
  loadAllRequests();
});
let timer: ReturnType<typeof setInterval>;
onMounted(async () => {
  root.$on('change-document-state', changed);
  root.$on('close-results-paraclinic', leaveEditor);
  window.addEventListener('beforeunload', unload);
  timer = setInterval(() => {
    now.value = Date.now();
    if (!inFlight) loadAllRequests();
  }, 10000);
  const result = await api('requests/permissions-doctor');
  hospitalsLoading.value = false;
  if (!Array.isArray(result?.hospitals) || !result.hospitals.length) {
    listError.value = 'Л2 не вернула доступных организаций. Проверьте права и обновите страницу.';
    return;
  }
  hospitals.value = result.hospitals.map(h => ({ id: h.id, label: h.title }));
  selectedHospitalId.value = hospitals.value[0].id;
  ready.value = true;
  if (selectedHospitalId.value === -1) loadAllRequests();
});
onBeforeUnmount(() => {
  ready.value = false;
  listVersion += 1;
  selectionVersion += 1;
  searchVersion += 1;
  observer?.disconnect();
  clearInterval(timer);
  root.$off('change-document-state', changed);
  root.$off('close-results-paraclinic', leaveEditor);
  window.removeEventListener('beforeunload', unload);
});
</script>

<style lang="scss" scoped>
.workbench {
  display: flex;
  flex-direction: column;
  height: 100%;
  color: #183246;
  background: #f2f6f9;
  font-size: 14px;
}
.bar, .filters, .departments, .actions, .links, .area-filter, .by-number, .headline, .tags {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}
.bar, .filters { padding: 6px 12px; background: white; border-bottom: 1px solid #cad7df; }
.brand { display: flex; align-items: center; gap: 7px; padding-right: 20px; }
.brand strong { font: bold 22px/1 Arial, sans-serif; letter-spacing: -.7px; }
.brand small { display: block; font-size: 8px; letter-spacing: 1.5px; margin-top: 3px; }
.bar nav { display: flex; flex-wrap: wrap; flex: 1; }
.bar nav button {
  background: #aab2bd; color: #152938; padding: 8px 18px; border: 0;
  border-right: 1px solid white;
  span { font-size: 12px; margin-left: 5px; padding: 2px 6px; border-radius: 12px; background: #edf2f5; color: #183246; }
}
.plain, .primary {
  display: inline-block;
  background: white; color: #183246; border: 1px solid #cad7df;
  border-radius: 3px; padding: 6px 12px; text-decoration: none; line-height: 20px;
}
.plain:hover, .entry:hover { background: #e8f4f3; }
.bar nav button[aria-pressed=true], .primary { color: white; background: #049372; border-color: #049372; }
.primary:hover { background: #087762; }
.departments .plain[aria-pressed=true] { background: #dff3ef; color: #075647; border-color: #75b9ac; }
.workbench button:disabled { opacity: .6; cursor: default; }
.workbench button:focus-visible { outline: 2px solid #2574ac; outline-offset: -2px; }
.clinic { flex: 1 1 210px; max-width: 430px; }
.filters ::v-deep .input-daterange {
  width: auto;
  .form-control { width: 104px; height: 34px; padding: 4px; }
  .input-group-addon { width: 30px; padding: 0; }
}
.by-number { margin-left: auto; }
.by-number input { width: 126px; }
.panes { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); flex: 1; min-height: 0; gap: 12px; padding: 12px; }
.editing .panes { grid-template-columns: clamp(245px, 23vw, 385px) minmax(0, 1fr); }
.panel-box { background: white; border: 1px solid #cad7df; border-radius: 4px; min-height: 0; min-width: 0; }
.queue, .detail { display: flex; flex-direction: column; overflow: auto; }
h1, h2 { font-size: 20px; font-weight: 600; margin: 0; line-height: 1.35; }
h2 { padding: 15px 16px 10px; }
.journal-head { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; }
.journal-head label { margin: 0 16px 10px; cursor: pointer; font-weight: 500; }
.journal-head input { accent-color: #049372; vertical-align: middle; margin: 0 4px 2px 0; }
h2 small { color: #516d80; margin-left: 5px; font-size: 14px; }
.jump {
  margin-top: 16px; border: 1px solid #cad7df; border-radius: 3px;
  strong { display: block; padding: 7px 10px; background: #e7f5f2; color: #064c42; }
  button { display: block; width: 100%; text-align: left; padding: 5px 10px;
    background: white; border: 0; border-top: 1px solid #dde6eb; overflow-wrap: anywhere; }
  button:hover, button:focus-visible { background: #dff3ef; }
}
.actions:empty { display: none; }
.area-filter, .departments { padding: 0 16px 10px; }
.area-filter input { flex: 2 1 220px; }
.area-filter select { flex: 1 1 150px; }
.departments { max-height: 110px; overflow-y: auto; flex-shrink: 0; }
.departments button { padding: 3px 12px; }
.requests-list__items { overflow-y: auto; min-height: 105px; border-top: 1px solid #cad7df; }
.entry {
  width: 100%; display: grid; grid-template-columns: 58px minmax(0,1fr) auto; gap: 12px;
  text-align: left; padding: 12px 15px; background: white; border: 0; border-bottom: 1px solid #dde6eb; overflow-wrap: anywhere;
}
.entry small, .summary > span { display: block; margin-top: 3px; }
.entry small, .muted, .headline, dt { color: #516d80; }
.entry[aria-pressed=true] { background: #087762; color: white; }
.entry[aria-pressed=true] small { color: white; }
.number { text-align: right; }
.summary strong { font-size: 15px; }
.urgent, .state { display: inline-block; font-size: 12px; padding: 2px 7px; border-radius: 3px; }
.urgent { color: #a33222; background: #ffebe6; margin-left: 5px; }
.state { color: #075647; background: #dff3ef; }
.headline { justify-content: space-between; margin-bottom: 12px; }
.detail-body { flex: 1; padding: 18px; overflow: auto; overflow-wrap: anywhere; min-height: 90px; }
.tags:not(:empty), .links, .muted { margin-top: 12px; }
.service-name { font-size: 17px; margin: 12px 0; line-height: 1.4; }
dl { border-top: 1px solid #dde6eb; margin: 16px 0 0; }
dt { font-size: 13px; font-weight: 400; margin: 12px 0 3px; }
dd a { display: block; }
.clinical { white-space: pre-wrap; }
.actions { border-top: 1px solid #cad7df; background: #f2f6f9; padding: 12px; }
.actions button { flex: 1 1 auto; }
.placeholder { padding: 30px; text-align: center; color: #516d80; }
.warning { padding: 9px 14px; background: #fff3d4; color: #70480e; }
.native { position: relative; }
.native ::v-deep .results-content.embedded {
  .results-top { height: auto; flex-shrink: 0;
    background: #f2f6f9; padding: 10px; border-color: #cad7df; }
  .results-editor { min-height: 0; height: auto; flex: 1; }
  .research-title {
    background: #e7f5f2; color: #064c42; padding: 9px; gap: 8px;
    flex-wrap: wrap; align-items: center; border-bottom: 1px solid #cad7df;
    .research-left { flex: 1 1 200px; width: auto; overflow-wrap: anywhere; }
    .research-right { width: auto; max-width: 100%; margin: 0; white-space: normal; }
    .btn { margin: 1px; border-radius: 3px; }
  }
}
@media (max-width: 900px) {
  .panes, .editing .panes { grid-template-columns: minmax(0,1fr); grid-template-rows: 45% minmax(0,1fr); padding: 4px; gap: 4px; }
  .editing .panes { grid-template-rows: 25% minmax(0,1fr); }
  .by-number { margin-left: 0; }
  .bar nav button { padding: 6px; }
  .queue, .detail { display: block; }
  .requests-list__items, .detail-body { overflow: visible; }
  .native ::v-deep .research-title { position: relative; }
}
.image-modal-body {
  padding: 15px;
  max-height: 500px;
  overflow-y: auto;
}

.image-detail-card + .image-detail-card {
  margin-top: 16px;
  padding-top: 8px;
  border-top: 1px solid #e0e0e0;
}

.details-section {
  margin-bottom: 15px;
  padding-bottom: 10px;
  border-bottom: 1px solid #eee;

  &:last-child {
    border-bottom: none;
    margin-bottom: 0;
  }
}

.section-title {
  font-weight: 600;
  color: #049372;
  font-size: 13px;
  margin-bottom: 8px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.detail-row {
  display: flex;
  margin-bottom: 4px;
}

.detail-label {
  font-weight: 600;
  color: #333;
  min-width: 140px;
  flex-shrink: 0;
  font-size: 13px;
}

.dynamic-red {
  color: #ff6b6b;
  font-weight: bold;
}

.detail-value {
  color: #666;
  margin-left: 8px;
  flex: 1;
  font-size: 13px;
  word-break: break-word;

  &.small-text {
    font-size: 11px;
    font-family: 'Courier New', monospace;
  }

  &.empty-value {
    color: #999;
    font-style: italic;
  }
}
</style>
