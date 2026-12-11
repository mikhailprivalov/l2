<template>
  <div class="root">
  <div class="body">
    <div
      v-if="linkParentId"
      class="link-freeze"
      @click="cancelLink"
    />
    <TwoSidedLayout
      :left-width-px="leftWidthPx"
      :min-left-width-px="MIN_LEFT_WIDTH_PX"
      :min-right-width-px="360"
      resizable
      cover-gutter
      @update:left-width-px="onLeftWidthChange"
    >
      <template #left>
        <aside class="side">
      <div class="side-filters">
        <div class="side-filter-row">
          <label
            v-for="item in roleButtons"
            :key="item.id"
            class="filter-check side-check"
            @click.prevent="toggleRole(item.id)"
          >
            <input
              type="checkbox"
              :checked="roleFilter === item.id"
              tabindex="-1"
            >
            <span>{{ item.label }}</span>
          </label>
        </div>
        <div class="side-filter-row">
          <label
            class="filter-check side-check"
            @click.prevent="toggleRole('toReview')"
          >
            <input
              type="checkbox"
              :checked="roleFilter === 'toReview'"
              tabindex="-1"
            >
            <span>Новые {{ pendingReviewCount }}</span>
          </label>
          <label
            class="filter-check side-check"
            @click.prevent="toggleRole('recent')"
          >
            <input
              type="checkbox"
              :checked="roleFilter === 'recent'"
              tabindex="-1"
            >
            <span>Последние</span>
          </label>
          <label
            class="filter-check side-check"
            @click.prevent="toggleRole('toBeAgreed')"
          >
            <input
              type="checkbox"
              :checked="roleFilter === 'toBeAgreed'"
              tabindex="-1"
            >
            <span>Согласовать {{ pendingApprovalCount }}</span>
          </label>
          <label
            class="filter-check side-check"
            @click.prevent="toggleRole('onSignature')"
          >
            <input
              type="checkbox"
              :checked="roleFilter === 'onSignature'"
              tabindex="-1"
            >
            <span>Подписать {{ pendingSignatureCount }}</span>
          </label>
        </div>
        <div class="side-check-line">
          <label
            class="filter-check side-check side-check-hidden"
            @click.prevent="toggleMyCases"
          >
            <input
              type="checkbox"
              :checked="showMyCases"
              tabindex="-1"
            >
            <span>Мои дела</span>
          </label>
          <label
            v-if="canViewHidden"
            class="filter-check side-check side-check-hidden"
            @click.prevent="toggleHidden"
          >
            <input
              type="checkbox"
              :checked="showHidden"
              tabindex="-1"
            >
            <span>Скрытые</span>
          </label>
          <label
            class="filter-check side-check side-check-hidden"
            @click.prevent="toggleParticipant"
          >
            <input
              type="checkbox"
              :checked="showParticipant"
              tabindex="-1"
            >
            <span>Участник</span>
          </label>
          <label
            class="filter-check side-check side-check-hidden"
            @click.prevent="toggleTests"
          >
            <input
              type="checkbox"
              :checked="showTests"
              tabindex="-1"
            >
            <span>Тесты</span>
          </label>
          <label
            class="filter-check side-check side-check-hidden"
            @click.prevent="toggleTopics"
          >
            <input
              type="checkbox"
              :checked="showTopics"
              tabindex="-1"
            >
            <span>Блоки</span>
          </label>
          <button
            v-if="showTopics && canCreateBlocks"
            class="blocks-add"
            type="button"
            @click="openBlockModal"
          >
            <i class="fa-regular fa-square-plus" />
          </button>
        </div>
      </div>
      <div
        v-if="listFilterActive"
        class="list-filter-row"
      >
        <input
          v-model="listQuery"
          class="form-control list-filter"
          type="text"
          placeholder="Фильтр"
          spellcheck="false"
        >
        <div
          v-if="showParticipant"
          class="side-check-line list-filter-kinds"
        >
          <label
            class="filter-check side-check side-check-hidden"
            @click.prevent="toggleParticipantPlans"
          >
            <input
              type="checkbox"
              :checked="participantPlans"
              tabindex="-1"
            >
            <span>Планы</span>
          </label>
          <label
            class="filter-check side-check side-check-hidden"
            @click.prevent="participantDocuments = !participantDocuments"
          >
            <input
              type="checkbox"
              :checked="participantDocuments"
              tabindex="-1"
            >
            <span>Документы</span>
          </label>
          <label
            class="filter-check side-check side-check-hidden"
            @click.prevent="toggleParticipantCases"
          >
            <input
              type="checkbox"
              :checked="participantCases"
              tabindex="-1"
            >
            <span>Дела</span>
          </label>
        </div>
      </div>
      <div
        ref="docsEl"
        class="doc-list"
        @scroll="onDocumentsScroll"
      >
        <template v-if="showTests">
          <div
            v-for="test in visibleTests"
            :key="`test-${test.id}`"
            class="doc-row"
          >
            <button
              class="doc-btn"
              :class="{ 'active-button': selectedTest === test.id }"
              type="button"
              @click="selectTest(test.id)"
            >
              <span class="doc-title">{{ test.shortTitle || test.title }}</span>
            </button>
          </div>
        </template>
        <template v-else-if="showTopics">
          <div
            v-for="block in visibleBlocks"
            :key="`block-${block.id}`"
            class="doc-row"
          >
            <button
              class="doc-btn"
              :class="{ 'active-button': selectedBlock === block.id }"
              type="button"
              @click="selectBlock(block.id)"
            >
              <span class="doc-title">{{ blockLabel(block) }}</span>
            </button>
          </div>
        </template>
        <template v-else-if="caseSearch">
          <div
            v-for="row in visibleDocuments"
            :key="row.isPlan ? `plan-${row.documentId}-${row.planId}` : `case-${row.id}`"
            class="doc-row"
          >
            <button
              v-if="row.isPlan"
              class="doc-btn"
              :class="{ 'active-button': planKey(row) === selectedPlanKey }"
              type="button"
              @click="selectParticipantPlan(row)"
            >
              <span class="doc-title doc-title--plan">
                {{ row.title }}<template v-if="row.executors"> — {{ row.executors }}</template>
              </span>
            </button>
            <button
              v-else
              class="doc-btn"
              :class="{ 'active-button': selectedCase === row.id }"
              type="button"
              @click="selectCase(row.id)"
            >
              <span class="doc-title">{{ row.title }}</span>
            </button>
            <button
              v-if="showParticipant && row.isMine === false"
              class="case-mark"
              :class="{ 'case-mark--on': row.inMyCases }"
              type="button"
              :title="row.inMyCases ? 'Убрать из моих дел' : 'В мои дела'"
              @click="toggleMyCase(row)"
            >
              <i :class="row.inMyCases ? 'fa-solid fa-briefcase' : 'fa-regular fa-briefcase'" />
            </button>
            <button
              v-if="showParticipant && row.isFavorite !== undefined"
              class="case-mark"
              :class="{ 'case-mark--on': row.isFavorite }"
              type="button"
              :title="row.isFavorite ? 'Убрать из избранного' : 'В избранное'"
              @click="toggleCaseStar(row)"
            >
              <i class="fa fa-star" />
            </button>
          </div>
        </template>
        <template v-else>
          <div
            v-for="document in visibleDocuments"
            :key="`${document.id}-${document.planId || document.caseId || 0}`"
            class="doc-row"
          >
          <button
            class="doc-btn"
            :class="{
              'active-button': roleFilter === 'onControl'
                ? controlKey(document) === selectedControlKey
                : selectedDocument === document.id,
            }"
            type="button"
            @click="roleFilter === 'onControl' ? selectControl(document) : selectDocument(document.id)"
          >
            <span class="doc-title">{{ document.title }}</span>
            <i
              v-if="roleFilter === 'created' && !document.confirmed"
              class="fa-solid fa-pen doc-draft"
            />
          </button>
          <button
            v-if="showMyCases && document.caseId"
            class="case-mark"
            :class="{ 'case-mark--on': document.isFavorite }"
            type="button"
            :title="document.isFavorite ? 'Убрать из избранного' : 'В избранное'"
            @click="toggleCaseStar(document)"
          >
            <i class="fa fa-star" />
          </button>
          </div>
        </template>
        <div
          v-if="isLoadingMoreRecent"
          class="filter-check"
        >
          Загрузка...
        </div>
      </div>
    </aside>
      </template>
      <template #right>
        <div class="main">
      <div class="top-panel">
        <button
          class="clear-x"
          type="button"
          title="Очистить даты"
          @click="clearDates"
        >
          ×
        </button>
        <div class="search-dates">
          <DateRange
            v-model="dateRange"
            small
            allow-empty
          />
        </div>
        <button
          class="clear-x"
          type="button"
          title="Очистить поиск"
          @click="clearQuery"
        >
          ×
        </button>
        <input
          v-model="query"
          class="form-control search"
          :placeholder="searchPlaceholder"
          :maxlength="byNumber && !byText ? 15 : 128"
          spellcheck="false"
          @keypress.enter="searchDocuments"
        >
        <label
          class="mode-check"
          @click.prevent="toggleMode('number')"
        >
          <input
            type="checkbox"
            :checked="byNumber"
            tabindex="-1"
          >
          <span>по номеру</span>
        </label>
        <label
          class="mode-check"
          @click.prevent="toggleMode('case')"
        >
          <input
            type="checkbox"
            :checked="byCase"
            tabindex="-1"
          >
          <span>по делу</span>
        </label>
        <label
          class="mode-check"
          @click.prevent="toggleMode('text')"
        >
          <input
            type="checkbox"
            :checked="byText"
            tabindex="-1"
          >
          <span>по тексту</span>
        </label>
        <button
          class="btn btn-blue-nb nbr"
          type="button"
          :disabled="!query.trim()"
          @click="searchDocuments"
        >
          Найти
        </button>
      </div>
      <div class="viewer">
        <DocumentTestPanel
          v-if="showTests && !showCreatedForm"
          :test-id="selectedTest"
          answerable
        />
        <DocumentBlockPanel
          v-else-if="showTopics && !showCreatedForm"
          :block-id="selectedBlock"
        />
        <div
          v-else-if="showControlSheet && !showCreatedForm"
          class="control-tasks"
        >
          <div
            v-if="!controlSheet"
            class="control-tasks__empty"
          >
            Выберите план
          </div>
          <template v-else>
            <div class="control-head">
              <div>Документ</div>
              <div>Задача</div>
              <div>План</div>
              <div>Дата</div>
              <div>Исполнитель</div>
              <div>Куратор</div>
              <div
                class="control-head__sort"
                @click="toggleDoneSort"
              >
                Выполнено
                <span
                  v-if="doneSort"
                  class="control-head__arrow"
                >{{ doneSort === 'yes' ? '▲' : '▼' }}</span>
              </div>
              <div>Фактическая дата</div>
            </div>
            <div
              v-for="task in controlTasks"
              :key="task.id"
              class="control-task"
            >
              <a
                v-tippy
                class="control-task__doc a-under"
                :href="controlDocumentHref(controlSheet.id)"
                target="_blank"
                rel="noopener"
                @mouseenter="prepareClipTip"
              >{{ controlSheet.id }}</a>
              <div
                v-tippy
                class="control-task__name"
                @mouseenter="prepareClipTip"
              >
                <template v-if="task.isTest && task.testId">
                  <a
                    class="a-under"
                    :class="task.passedDocumentId ? 'test-letter--passed' : 'test-letter--open'"
                    :href="task.passedDocumentId
                      ? controlDocumentHref(task.passedDocumentId)
                      : testDocumentHref(task.testId, controlSheet.id, task.planTestId)"
                    target="_blank"
                    rel="noopener"
                  >Т</a>
                  <span v-if="task.testTitle"> {{ task.testTitle }}</span>
                </template>
                <template v-else>
                  {{ task.title }}
                </template>
              </div>
              <a
                v-tippy
                class="control-task__plan a-under"
                :href="controlDocumentHref(controlSheet.id)"
                target="_blank"
                rel="noopener"
                @mouseenter="prepareClipTip"
              >{{ controlSheet.planTitle || controlSheet.title }}</a>
              <input
                class="form-control control-task__date"
                type="date"
                readonly
                :value="task.dueDate"
              >
              <AddresseeField
                v-tippy
                class="executor"
                header="Исполнители"
                disabled
                :value="peopleText(task.executors)"
                @mouseenter.native="prepareClipTip"
              />
              <AddresseeField
                class="executor executor--curators"
                header="Куратор"
                disabled
                :value="peopleText(task.curator)"
              />
              <select
                class="form-control control-task__done"
                :value="task.done ? '1' : '0'"
                :disabled="task.isTest"
                @change="onControlDone(task, $event)"
              >
                <option value="0">
                  Нет
                </option>
                <option value="1">
                  Да
                </option>
              </select>
              <input
                class="form-control control-task__date"
                type="date"
                :value="task.doneDate"
                :disabled="task.isTest"
                @change="onControlDoneDate(task, $event)"
              >
            </div>
          </template>
        </div>
        <DocumentViewer
          v-else
          :document-id="viewerDocumentId"
          :case-id="viewerCaseId"
          :show-case-documents="showCaseDocumentsOnViewer"
          :focus-form="showCreatedForm"
          :approval-mode="roleFilter === 'toBeAgreed' && !showCreatedForm"
          :signature-mode="roleFilter === 'onSignature' && !showCreatedForm"
          @visibility-change="onVisibilityChange"
          @reviewed="onReviewed"
          @approved="onApproved"
          @signed="onApproved"
          @link-document="startLink"
        />
      </div>
    </div>
      </template>
    </TwoSidedLayout>
  </div>
  <div
    v-if="ready"
    class="picker"
  >
      <ResearchesPicker
        ref="picker"
        v-model="selectedResearches"
        :hidetemplates="true"
        :types-only="DOU_TYPE"
        :override-departments="overrideDepartments"
        :override-researches="overrideResearches"
        skip-directory-load
        :default-research-columns="10"
        :max-content-rows="2"
        just_search
        kk="dou2"
      >
        <template #search-prefix>
          <button
            class="btn btn-blue-nb create-btn"
            type="button"
            :disabled="!canCreate"
            @click="createDocument"
          >
            Создать
          </button>
          <button
            class="btn btn-blue-nb create-btn"
            type="button"
            :disabled="!canCreate"
            @click="toggleFavorite"
          >
            В избранное
          </button>
        </template>
      </ResearchesPicker>
    </div>
  <Modal
    v-if="caseTopicModalOpen"
    show-footer="true"
    white-bg="true"
    max-width="480px"
    width="100%"
    margin-left-right="auto"
    @close="closeCaseTopicModal"
  >
    <span slot="header">Тема дела</span>
    <div slot="body">
      <label class="case-topic-label">
        <span>Тема дела</span>
        <input
          v-model="caseTopicDraft"
          type="text"
          class="form-control"
          autofocus
          @keyup.enter="confirmCaseTopic"
        >
      </label>
    </div>
    <div
      slot="footer"
      class="case-topic-footer"
    >
      <button
        type="button"
        class="btn btn-blue-nb"
        @click="closeCaseTopicModal"
      >
        Отмена
      </button>
      <button
        type="button"
        class="btn btn-blue-nb"
        :disabled="!caseTopicDraft.trim()"
        @click="confirmCaseTopic"
      >
        Создать
      </button>
    </div>
  </Modal>
  <MonitoringPeriodModal
    :open="monitoringModalOpen"
    :direction-params-id="monitoringDirectionParamsId"
    @close="closeMonitoringModal"
    @confirm="confirmMonitoringPeriod"
  />
  <Modal
    v-if="blockModalOpen"
    show-footer="true"
    white-bg="true"
    max-width="480px"
    width="100%"
    margin-left-right="auto"
    @close="closeBlockModal"
  >
    <span slot="header">Блок</span>
    <div slot="body">
      <label class="case-topic-label">
        <span>Название</span>
        <input
          v-model="blockTitleDraft"
          type="text"
          class="form-control"
          autofocus
          @keyup.enter="confirmBlock"
        >
      </label>
    </div>
    <div
      slot="footer"
      class="case-topic-footer"
    >
      <button
        type="button"
        class="btn btn-blue-nb"
        @click="closeBlockModal"
      >
        Отмена
      </button>
      <button
        type="button"
        class="btn btn-blue-nb"
        :disabled="!blockTitleDraft.trim()"
        @click="confirmBlock"
      >
        Создать
      </button>
    </div>
  </Modal>
  </div>
</template>

<script setup lang="ts">
import {
  computed, getCurrentInstance, onMounted, onUnmounted, ref, watch,
} from 'vue';
import moment from 'moment';

import researchesPoint from '@/api/researches-point';
import api from '@/api';
import { useStore } from '@/store';
import * as actions from '@/store/action-types';
import DateRange from '@/ui-cards/DateRange.vue';
import DocumentViewer from '@/pages/DocumentManagement/DocumentViewer.vue';
import MonitoringPeriodModal from '@/pages/DocumentManagement/MonitoringPeriodModal.vue';
import DocumentBlockPanel from '@/pages/DocumentManagement/DocumentBlockPanel.vue';
import DocumentTestPanel from '@/pages/DocumentManagement/DocumentTestPanel.vue';
import AddresseeField from '@/forms/Fields/AddresseeField.vue';
import TwoSidedLayout from '@/layouts/TwoSidedLayout.vue';
import ResearchesPicker from '@/ui-cards/ResearchesPicker.vue';
import Modal from '@/ui-cards/Modal.vue';

const DOU_TYPE = [10010];
const DOU_RESEARCH_KEY = String(2 - DOU_TYPE[0]);
const DOCUMENT_PK_SHIFT = 1000000000;
const CASE_PK_SHIFT = 2000000000;

const store = useStore();
const root = getCurrentInstance().proxy.$root;
const selectedResearches = ref<number[]>([]);
const picker = ref<{ favoritePks: number[] } | null>(null);
const overrideDepartments = ref<Record<string, unknown>[]>([]);
const overrideResearches = ref<Record<string, unknown>[]>([]);
const ready = ref(false);
const caseTopicModalOpen = ref(false);
const caseTopicDraft = ref('');
const monitoringModalOpen = ref(false);
const monitoringDirectionParamsId = ref(0);

type CreatePayload = {
  typeId: number | null;
  caseId: number | null;
  topic?: string;
  monitoringDirectionParams?: number;
  periodParams?: Record<string, unknown> | null;
  parentDocumentId?: number | null;
};

const pendingCreate = ref<CreatePayload | null>(null);
const linkParentId = ref<number | null>(null);
const query = ref('');
const byNumber = ref(true);
const byCase = ref(false);
const byText = ref(false);
const LIST_FILTER_STORAGE_KEY = 'document-manager-2-list-filter';
const LEFT_WIDTH_STORAGE_KEY = 'document-manager-2-left-width';
const DEFAULT_LEFT_WIDTH_PX = 448;
const MIN_LEFT_WIDTH_PX = 448;
const LIST_ROLE_FILTERS = ['created', 'doing', 'wrote', 'onControl', 'toReview', 'recent', 'toBeAgreed', 'onSignature'];

const readStoredListFilter = (): {
  role: string | null; hidden: boolean; myCases: boolean; topics: boolean; tests: boolean; participant: boolean;
} => {
  try {
    const raw = localStorage.getItem(LIST_FILTER_STORAGE_KEY);
    if (!raw) {
      return {
        role: 'recent', hidden: false, myCases: false, topics: false, tests: false, participant: false,
      };
    }
    const data = JSON.parse(raw);
    const role = LIST_ROLE_FILTERS.includes(data?.role) ? data.role : null;
    const topics = Boolean(data?.topics) && !role;
    const tests = Boolean(data?.tests) && !role && !topics;
    const hidden = Boolean(data?.hidden) && !role && !topics && !tests;
    const myCases = Boolean(data?.myCases) && !hidden && !role && !topics && !tests;
    const participant = Boolean(data?.participant) && !role && !topics && !tests && !hidden && !myCases;
    return {
      role, hidden, myCases, topics, tests, participant,
    };
  } catch {
    return {
      role: 'recent', hidden: false, myCases: false, topics: false, tests: false, participant: false,
    };
  }
};

const openedWithResetFilters = () => {
  try {
    return new URLSearchParams(window.location.search).get('resetFilters') === '1';
  } catch {
    return false;
  }
};

const savedListFilter = readStoredListFilter();
const storedListFilter = openedWithResetFilters()
  ? {
    role: null, hidden: false, myCases: savedListFilter.myCases, topics: false, tests: false, participant: false,
  }
  : savedListFilter;

const readStoredLeftWidth = (): number => {
  try {
    const value = Number(localStorage.getItem(LEFT_WIDTH_STORAGE_KEY));
    if (Number.isFinite(value) && value >= MIN_LEFT_WIDTH_PX) {
      return value;
    }
  } catch {
    // ignore storage errors
  }
  return DEFAULT_LEFT_WIDTH_PX;
};

const leftWidthPx = ref(readStoredLeftWidth());

const onLeftWidthChange = (value: number) => {
  leftWidthPx.value = value;
};
const roleFilter = ref<string | null>(storedListFilter.role);
const showHidden = ref(storedListFilter.hidden);
const showMyCases = ref(storedListFilter.myCases);
const showTopics = ref(storedListFilter.topics);
const showTests = ref(storedListFilter.tests);
const showParticipant = ref(storedListFilter.participant);
const participantPlans = ref(true);
const participantDocuments = ref(true);
const participantCases = ref(true);
const pendingReviewCount = ref(0);
const pendingApprovalCount = ref(0);
const pendingSignatureCount = ref(0);
type ControlTask = {
  id: number;
  title: string;
  dueDate: string;
  done: boolean;
  doneDate: string;
  executors: unknown;
  curator: unknown;
  isTest?: boolean;
  testId?: number | null;
  planTestId?: number | null;
  passedDocumentId?: number | null;
  testTitle?: string;
};
type ListRow = {
  id: number;
  title: string;
  confirmed?: boolean;
  caseId?: number;
  planId?: number;
  planTitle?: string;
  documentId?: number;
  isPlan?: boolean;
  executors?: string;
  isCase?: boolean;
  tasks?: ControlTask[];
  isMine?: boolean;
  inMyCases?: boolean;
  isFavorite?: boolean;
};
const documents = ref<ListRow[]>([]);
const listQuery = ref('');
const blocks = ref<{ id: number; title: string; creator: string; createdAt: string }[]>([]);
const tests = ref<{ id: number; title: string; shortTitle?: string }[]>([]);
const selectedDocument = ref<number | null>(null);
const selectedControlKey = ref<string | null>(null);
const controlKey = (row: ListRow) => `${row.id}-${row.planId || 0}`;
const controlDocumentHref = (id: number) => `/ui/document-manager-2?document=${id}&resetFilters=1`;
const clippedText = (el: HTMLElement) => {
  const preview = el.querySelector('.addressee-field__preview');
  const box = preview instanceof HTMLElement ? preview : el;
  if (box.scrollWidth <= box.clientWidth) {
    return '';
  }
  return (box.textContent || '').replace(/\s+/g, ' ').trim();
};
const prepareClipTip = (event: MouseEvent) => {
  const el = event.currentTarget as HTMLElement;
  const text = clippedText(el);
  if (!text) {
    el.removeAttribute('data-original-title');
    return;
  }
  el.setAttribute('data-original-title', text);
  const host = el as unknown as Record<string, { popper?: HTMLElement } | undefined>;
  const tippyKey = 'tippy'.padStart(6, '_');
  const content = host[tippyKey]?.popper?.querySelector('.tippy-content');
  if (content) {
    content.textContent = text;
  }
};
const testDocumentHref = (testId: number, planDocumentId: number, planTestId?: number | null) => {
  const params = new URLSearchParams({
    openTest: String(testId),
    planDocument: String(planDocumentId),
    resetFilters: '1',
  });
  if (planTestId) {
    params.set('planTest', String(planTestId));
  }
  return `/ui/document-manager-2?${params.toString()}`;
};

const saveControlCompletion = async (task: ControlTask, done: boolean, doneDate: string) => {
  const result = await api('document-manager/documents/control-done', {
    id: task.id,
    done,
    doneDate,
  });
  if (!result?.ok) {
    return;
  }
  const row = documents.value.find(item => item.tasks?.some(entry => entry.id === task.id));
  const tasks = row?.tasks;
  if (!row || !tasks) {
    return;
  }
  const index = tasks.findIndex(entry => entry.id === task.id);
  if (index < 0) {
    return;
  }
  const current = tasks[index];
  if (result.doneDate && !row.isPlan) {
    tasks.splice(index, 1);
    if (!tasks.length) {
      const key = controlKey(row);
      documents.value = documents.value.filter(item => item !== row);
      if (selectedControlKey.value === key) {
        selectedControlKey.value = null;
      }
    }
    return;
  }
  tasks.splice(index, 1, {
    ...current,
    done: Boolean(result.done),
    doneDate: result.doneDate || '',
  });
};

const onControlDone = (task: ControlTask, event: Event) => {
  if (task.isTest) {
    return;
  }
  const value = (event.target as HTMLSelectElement).value === '1';
  saveControlCompletion(task, value, task.doneDate);
};

const onControlDoneDate = (task: ControlTask, event: Event) => {
  if (task.isTest) {
    return;
  }
  saveControlCompletion(task, task.done, (event.target as HTMLInputElement).value);
};
const selectedCase = ref<number | null>(null);
const caseSearch = ref(false);
const showCreatedForm = ref(false);
const selectedBlock = ref<number | null>(null);
const selectedTest = ref<number | null>(null);
const blockModalOpen = ref(false);
const blockTitleDraft = ref('');
const openedFromCaseFavorite = ref(false);
const openedFromDocumentLink = ref(false);
const showCaseDocuments = computed(() => showMyCases.value || openedFromCaseFavorite.value);
const selectedPlanKey = ref<string | null>(null);
const selectedPlanDocument = ref<number | null>(null);
const planKey = (row: ListRow) => `${row.documentId || 0}-${row.planId || 0}`;
const viewerDocumentId = computed(() => {
  if (showCreatedForm.value || !caseSearch.value) {
    return selectedDocument.value;
  }
  return selectedPlanDocument.value;
});
const viewerCaseId = computed(() => {
  if (showCreatedForm.value) {
    return selectedDocument.value ? null : selectedCase.value;
  }
  if (caseSearch.value && selectedPlanDocument.value) {
    return null;
  }
  return caseSearch.value ? selectedCase.value : null;
});
const showCaseDocumentsOnViewer = computed(() => (
  (showCaseDocuments.value || (caseSearch.value && !selectedPlanDocument.value))
  && !showCreatedForm.value
  && !openedFromDocumentLink.value
));
const docsEl = ref<HTMLElement | null>(null);
const recentPage = ref(1);
const recentHasMore = ref(false);
const isLoadingMoreRecent = ref(false);
const RECENT_PAGE_SIZE = 50;
let documentsLoadId = 0;

const roleButtons = [
  { id: 'created', label: 'Создал' },
  { id: 'doing', label: 'Исполняю' },
  { id: 'wrote', label: 'Поручил' },
  { id: 'onControl', label: 'Контроль' },
];

const dateRange = ref<[string, string]>([
  moment().subtract(32, 'day').format('DD.MM.YY'),
  moment().format('DD.MM.YY'),
]);

const toApiDate = (value: string) => {
  const parsed = moment(value, 'DD.MM.YY', true);
  return parsed.isValid() ? parsed.format('YYYY-MM-DD') : value;
};

const toggleMode = (mode: 'number' | 'case' | 'text') => {
  byNumber.value = mode === 'number';
  byCase.value = mode === 'case';
  byText.value = mode === 'text';
};

const searchPlaceholder = computed(() => {
  if (byText.value) {
    return 'Номер или текст';
  }
  if (byCase.value) {
    return 'Тема дела';
  }
  return 'Номер документа';
});

const userGroups = computed(() => store.getters.user_groups || []);
const canViewHidden = computed(() => userGroups.value.includes('Admin') || userGroups.value.includes('Скрытие документа'));
const canCreateBlocks = computed(() => userGroups.value.includes('Admin') || userGroups.value.includes('Создание блоков'));
const listFilterActive = computed(() => Boolean(
  roleFilter.value || showHidden.value || showMyCases.value || showTopics.value || showTests.value || showParticipant.value,
));
if (!canViewHidden.value) {
  showHidden.value = false;
}

const toggleRole = (id: string) => {
  listQuery.value = '';
  const next = roleFilter.value === id ? null : id;
  showMyCases.value = false;
  showTopics.value = false;
  showTests.value = false;
  showParticipant.value = false;
  if (next) {
    showHidden.value = false;
  }
  roleFilter.value = next;
};

const applyListCounts = (data?: {
  pendingReviewCount?: number;
  pendingApprovalCount?: number;
  pendingSignatureCount?: number;
} | null) => {
  pendingReviewCount.value = Number(data?.pendingReviewCount) || 0;
  pendingApprovalCount.value = Number(data?.pendingApprovalCount) || 0;
  pendingSignatureCount.value = Number(data?.pendingSignatureCount) || 0;
};

const loadPendingCount = async () => {
  applyListCounts(await api('document-manager/documents/list', { countOnly: true }));
};

const loadRecent = async (append = false) => {
  const loadId = documentsLoadId;
  if (append) {
    if (!recentHasMore.value || isLoadingMoreRecent.value) {
      return;
    }
    isLoadingMoreRecent.value = true;
  }
  try {
    const nextPage = append ? recentPage.value + 1 : 1;
    const data = await api('document-manager/documents/recent', {
      page: nextPage,
      pageSize: RECENT_PAGE_SIZE,
    });
    if (loadId !== documentsLoadId) {
      return;
    }
    const rows = data.result || [];
    recentPage.value = data.page || nextPage;
    recentHasMore.value = Boolean(data.hasMore);
    documents.value = append ? [...documents.value, ...rows] : rows;
  } finally {
    isLoadingMoreRecent.value = false;
  }
};

const onDocumentsScroll = () => {
  if (roleFilter.value !== 'recent') {
    return;
  }
  const el = docsEl.value;
  if (!el || !recentHasMore.value || isLoadingMoreRecent.value) {
    return;
  }
  if (el.scrollHeight - el.scrollTop - el.clientHeight < 80) {
    loadRecent(true);
  }
};

const loadDocuments = async (keepSelection = false) => {
  const loadId = ++documentsLoadId;
  const previousCase = selectedCase.value;
  const previousPlan = selectedPlanKey.value;
  documents.value = [];
  caseSearch.value = false;
  selectedCase.value = null;
  selectedPlanKey.value = null;
  selectedPlanDocument.value = null;
  recentPage.value = 1;
  recentHasMore.value = false;
  const hasListFilter = roleFilter.value === 'created'
    || roleFilter.value === 'toReview'
    || roleFilter.value === 'recent'
    || roleFilter.value === 'toBeAgreed'
    || roleFilter.value === 'onSignature'
    || roleFilter.value === 'onControl';
  if (showTests.value) {
    selectedDocument.value = null;
    selectedBlock.value = null;
    blocks.value = [];
    await loadPendingCount();
    await store.dispatch(actions.INC_LOADING);
    try {
      const { result } = await api('document-manager/tests/list');
      if (loadId !== documentsLoadId) {
        return;
      }
      tests.value = result || [];
      const stillThere = tests.value.some(row => row.id === selectedTest.value);
      if (selectedTest.value && !stillThere) {
        selectedTest.value = null;
      }
    } finally {
      await store.dispatch(actions.DEC_LOADING);
    }
    return;
  }
  tests.value = [];
  selectedTest.value = null;
  if (showTopics.value) {
    selectedDocument.value = null;
    await loadPendingCount();
    await store.dispatch(actions.INC_LOADING);
    try {
      const { result } = await api('document-manager/blocks/list');
      if (loadId !== documentsLoadId) {
        return;
      }
      blocks.value = result || [];
      const stillThere = blocks.value.some(row => row.id === selectedBlock.value);
      if (selectedBlock.value && !stillThere) {
        selectedBlock.value = null;
      }
    } finally {
      await store.dispatch(actions.DEC_LOADING);
    }
    return;
  }
  blocks.value = [];
  selectedBlock.value = null;
  if (showParticipant.value) {
    await loadPendingCount();
    if (!participantCases.value && !participantPlans.value) {
      return;
    }
    await store.dispatch(actions.INC_LOADING);
    try {
      const data = await api('document-manager/documents/list', {
        participant: true,
        plans: participantPlans.value,
        cases: participantCases.value,
        dateFrom: toApiDate(dateRange.value[0]),
        dateTo: toApiDate(dateRange.value[1]),
      });
      if (loadId !== documentsLoadId) {
        return;
      }
      if (data?.message) {
        root.$emit('msg', 'error', data.message);
      }
      documents.value = data?.result || [];
      caseSearch.value = true;
      applyListCounts(data);
      if (previousCase && documents.value.some(row => row.isCase && row.id === previousCase)) {
        selectedCase.value = previousCase;
      }
      const plan = documents.value.find(row => row.isPlan && planKey(row) === previousPlan);
      if (plan) {
        selectedPlanKey.value = planKey(plan);
        selectedPlanDocument.value = plan.documentId || plan.id;
        selectedDocument.value = selectedPlanDocument.value;
      }
    } finally {
      await store.dispatch(actions.DEC_LOADING);
    }
    return;
  }
  if (!hasListFilter && !showHidden.value && !showMyCases.value) {
    await loadPendingCount();
    return;
  }
  await store.dispatch(actions.INC_LOADING);
  try {
    if (roleFilter.value === 'recent') {
      await loadRecent(false);
      await loadPendingCount();
      return;
    }
    const listFilter = roleFilter.value === 'created'
      || roleFilter.value === 'toReview'
      || roleFilter.value === 'toBeAgreed'
      || roleFilter.value === 'onSignature'
      || roleFilter.value === 'onControl'
      ? roleFilter.value
      : null;
    const data = await api('document-manager/documents/list', {
      filter: listFilter,
      hidden: Boolean(canViewHidden.value && showHidden.value),
      myCases: Boolean(showMyCases.value),
    });
    if (loadId !== documentsLoadId) {
      return;
    }
    documents.value = data?.result || [];
    applyListCounts(data);
    if (
      !keepSelection
      && !openedFromDocumentLink.value
      && selectedDocument.value
      && !documents.value.some(row => row.id === selectedDocument.value)
    ) {
      selectedDocument.value = null;
    }
    if (
      roleFilter.value === 'onControl'
      && selectedControlKey.value
      && !documents.value.some(row => controlKey(row) === selectedControlKey.value)
    ) {
      selectedControlKey.value = null;
    }
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};

const onApproved = () => {
  loadDocuments(true);
};

const toggleHidden = () => {
  if (!canViewHidden.value) {
    return;
  }
  const next = !showHidden.value;
  listQuery.value = '';
  showHidden.value = next;
  selectedDocument.value = null;
  if (next) {
    showMyCases.value = false;
    showTopics.value = false;
    showTests.value = false;
    showParticipant.value = false;
  }
  if (next && roleFilter.value) {
    roleFilter.value = null;
    return;
  }
  loadDocuments();
};

const toggleMyCases = () => {
  listQuery.value = '';
  const next = !showMyCases.value;
  showMyCases.value = next;
  selectedDocument.value = null;
  if (next) {
    showHidden.value = false;
    showTopics.value = false;
    showTests.value = false;
    showParticipant.value = false;
    if (roleFilter.value) {
      roleFilter.value = null;
      return;
    }
  }
  loadDocuments();
};

const toggleParticipantPlans = () => {
  participantPlans.value = !participantPlans.value;
  loadDocuments();
};

const toggleParticipantCases = () => {
  participantCases.value = !participantCases.value;
  loadDocuments();
};

const toggleParticipant = () => {
  listQuery.value = '';
  const next = !showParticipant.value;
  showParticipant.value = next;
  selectedDocument.value = null;
  if (next) {
    participantPlans.value = true;
    participantDocuments.value = true;
    participantCases.value = true;
    showHidden.value = false;
    showMyCases.value = false;
    showTopics.value = false;
    showTests.value = false;
    if (roleFilter.value) {
      roleFilter.value = null;
      return;
    }
  }
  loadDocuments();
};

const toggleTopics = () => {
  listQuery.value = '';
  const next = !showTopics.value;
  showTopics.value = next;
  selectedDocument.value = null;
  openedFromCaseFavorite.value = false;
  if (next) {
    showHidden.value = false;
    showMyCases.value = false;
    showTests.value = false;
    showParticipant.value = false;
    if (roleFilter.value) {
      roleFilter.value = null;
      return;
    }
  }
  loadDocuments();
};

const toggleTests = () => {
  listQuery.value = '';
  const next = !showTests.value;
  showTests.value = next;
  selectedDocument.value = null;
  openedFromCaseFavorite.value = false;
  if (next) {
    showHidden.value = false;
    showMyCases.value = false;
    showTopics.value = false;
    showParticipant.value = false;
    if (roleFilter.value) {
      roleFilter.value = null;
      return;
    }
  }
  loadDocuments();
};

watch([query, byNumber, byCase, byText], () => {
  if (!byNumber.value || byCase.value || byText.value) {
    return;
  }
  const digits = query.value.replace(/[^0-9]/g, '');
  if (digits !== query.value) {
    query.value = digits;
  }
});

const clearDates = () => {
  dateRange.value = ['', ''];
};

const clearQuery = () => {
  query.value = '';
};

const searchDocuments = async () => {
  const text = query.value.trim();
  if (!text) {
    return;
  }
  const listSearch = !byText.value;
  const loadId = listSearch ? ++documentsLoadId : documentsLoadId;
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/documents/search', {
      query: text,
      byNumber: byNumber.value,
      byCase: byCase.value,
      byText: byText.value,
      dateFrom: toApiDate(dateRange.value[0]),
      dateTo: toApiDate(dateRange.value[1]),
    });
    if (listSearch && loadId !== documentsLoadId) {
      return;
    }
    if (result?.ok) {
      showCreatedForm.value = false;
      if (listSearch) {
        const rows = result.result || [];
        const searchingCases = byCase.value;
        showTopics.value = false;
        showTests.value = false;
        selectedBlock.value = null;
        selectedTest.value = null;
        documents.value = rows;
        recentPage.value = 1;
        recentHasMore.value = false;
        openedFromCaseFavorite.value = false;
        caseSearch.value = searchingCases;
        if (searchingCases) {
          selectedDocument.value = null;
          selectedCase.value = rows[0]?.id || null;
        } else {
          selectedCase.value = null;
          selectedDocument.value = rows[0]?.id || null;
        }
      }
      root.$emit('msg', 'ok', result.message || 'Найдено');
    } else {
      if (listSearch) {
        documents.value = [];
        recentHasMore.value = false;
        caseSearch.value = false;
        selectedCase.value = null;
        selectedDocument.value = null;
      }
      root.$emit('msg', 'error', result?.message || 'Документ не найден');
    }
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};

const canCreate = computed(() => selectedResearches.value.length === 1);

const resolveCreate = (pk: number): { typeId: number | null; caseId: number | null } => {
  const row = overrideResearches.value.find(item => Number(item.pk) === Number(pk));
  if (row?.is_dou_case_type) {
    const typeId = Number(row.defaultTypeDocumentId);
    return {
      typeId: typeId > 0 ? typeId : null,
      caseId: pk - CASE_PK_SHIFT,
    };
  }
  if (pk >= DOCUMENT_PK_SHIFT && pk < CASE_PK_SHIFT) {
    return { typeId: pk - DOCUMENT_PK_SHIFT, caseId: null };
  }
  return { typeId: null, caseId: null };
};

const toggleFavorite = async () => {
  const pk = selectedResearches.value[0];
  if (!pk) {
    return;
  }
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/favorites/toggle', { pk });
    if (result?.ok) {
      if (picker.value) {
        picker.value.favoritePks = result.pks || [];
      }
      root.$emit('msg', 'ok', result.favorite ? 'Добавлено в избранное' : 'Убрано из избранного');
    } else {
      root.$emit('msg', 'error', result?.message || 'Не удалось изменить избранное');
    }
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};

const runCreate = async (payload: CreatePayload) => {
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/documents/create', {
      typeId: payload.typeId,
      caseId: payload.caseId,
      topic: payload.topic || '',
      periodParams: payload.periodParams || null,
      parentDocumentId: payload.parentDocumentId || null,
    });
    if (result?.ok) {
      openedFromCaseFavorite.value = false;
      showCreatedForm.value = true;
      if (result.emptyCase) {
        root.$emit('msg', 'ok', 'Дело создано');
        selectedDocument.value = null;
        selectedCase.value = result.caseId;
      } else {
        root.$emit('msg', 'ok', 'Документ создан');
        selectedCase.value = null;
        selectedDocument.value = result.id;
      }
    } else {
      root.$emit('msg', 'error', result?.message || 'Ошибка создания');
    }
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};

const monitoringParamsOf = (pk: number) => {
  const row = overrideResearches.value.find(item => Number(item.pk) === Number(pk));
  const value = Number(row?.monitoringDirectionParams);
  return value > 0 ? value : 0;
};

const openMonitoringModal = (payload: CreatePayload) => {
  pendingCreate.value = payload;
  monitoringDirectionParamsId.value = payload.monitoringDirectionParams || 0;
  monitoringModalOpen.value = true;
};

const closeMonitoringModal = () => {
  monitoringModalOpen.value = false;
  pendingCreate.value = null;
};

const confirmMonitoringPeriod = async (periodParams: Record<string, unknown>) => {
  if (!pendingCreate.value) {
    return;
  }
  const payload = { ...pendingCreate.value, periodParams };
  monitoringModalOpen.value = false;
  pendingCreate.value = null;
  await runCreate(payload);
};

const startLink = () => {
  const parentId = viewerDocumentId.value;
  if (!parentId) {
    return;
  }
  linkParentId.value = parentId;
};

const cancelLink = () => {
  linkParentId.value = null;
};

const onLinkKey = (event: KeyboardEvent) => {
  if (event.key === 'Escape' && linkParentId.value) {
    cancelLink();
  }
};

const createDocument = async () => {
  if (!canCreate.value) {
    return;
  }
  const pk = selectedResearches.value[0];
  const resolved: CreatePayload = {
    ...resolveCreate(pk),
    monitoringDirectionParams: monitoringParamsOf(pk),
    parentDocumentId: linkParentId.value,
  };
  linkParentId.value = null;
  if (resolved.caseId) {
    pendingCreate.value = resolved;
    caseTopicDraft.value = '';
    caseTopicModalOpen.value = true;
    return;
  }
  if (!resolved.typeId) {
    root.$emit('msg', 'error', 'Не указан вид документа');
    return;
  }
  if ((resolved.monitoringDirectionParams || 0) > 0) {
    openMonitoringModal(resolved);
    return;
  }
  await runCreate(resolved);
};

const closeCaseTopicModal = () => {
  caseTopicModalOpen.value = false;
  pendingCreate.value = null;
  caseTopicDraft.value = '';
};

const confirmCaseTopic = async () => {
  const topic = caseTopicDraft.value.trim();
  if (!topic) {
    root.$emit('msg', 'error', 'Укажите тему дела');
    return;
  }
  if (!pendingCreate.value) {
    return;
  }
  const payload = { ...pendingCreate.value, topic };
  caseTopicModalOpen.value = false;
  caseTopicDraft.value = '';
  if (payload.typeId && (payload.monitoringDirectionParams || 0) > 0) {
    openMonitoringModal(payload);
    return;
  }
  pendingCreate.value = null;
  await runCreate(payload);
};

const selectDocument = (id: number) => {
  showCreatedForm.value = false;
  openedFromCaseFavorite.value = false;
  openedFromDocumentLink.value = false;
  caseSearch.value = false;
  selectedCase.value = null;
  selectedDocument.value = id;
};

const selectControl = (row: ListRow) => {
  showCreatedForm.value = false;
  selectedControlKey.value = controlKey(row);
};

const selectedControlRow = computed(() => (
  documents.value.find(row => controlKey(row) === selectedControlKey.value) || null
));
const selectedParticipantPlan = computed(() => (
  showParticipant.value
    ? documents.value.find(row => row.isPlan && planKey(row) === selectedPlanKey.value) || null
    : null
));
const showControlSheet = computed(() => roleFilter.value === 'onControl' || Boolean(selectedParticipantPlan.value));
const controlSheet = computed(() => (
  roleFilter.value === 'onControl' ? selectedControlRow.value : selectedParticipantPlan.value
));
const doneSort = ref<'yes' | 'no' | ''>('');
const controlSheetKey = computed(() => {
  const sheet = controlSheet.value;
  if (!sheet) {
    return '';
  }
  return `${roleFilter.value || ''}:${sheet.id}:${sheet.planId || 0}:${sheet.documentId || 0}`;
});
const controlTasks = computed(() => {
  const tasks = controlSheet.value?.tasks || [];
  if (doneSort.value !== 'yes' && doneSort.value !== 'no') {
    return tasks;
  }
  const yesFirst = doneSort.value === 'yes';
  return tasks
    .map((task, index) => ({ task, index }))
    .sort((left, right) => {
      if (left.task.done === right.task.done) {
        return left.index - right.index;
      }
      return left.task.done === yesFirst ? -1 : 1;
    })
    .map(item => item.task);
});
const toggleDoneSort = () => {
  doneSort.value = doneSort.value === 'yes' ? 'no' : 'yes';
};
watch(controlSheetKey, () => {
  doneSort.value = '';
});

const peopleText = (value: unknown) => (
  typeof value === 'string' ? value || '[]' : JSON.stringify(value || [])
);

const selectParticipantPlan = (row: ListRow) => {
  showCreatedForm.value = false;
  openedFromDocumentLink.value = false;
  selectedCase.value = null;
  selectedPlanKey.value = planKey(row);
  selectedPlanDocument.value = row.documentId || row.id;
  selectedDocument.value = selectedPlanDocument.value;
};

const selectCase = (id: number) => {
  showCreatedForm.value = false;
  openedFromDocumentLink.value = false;
  selectedPlanKey.value = null;
  selectedPlanDocument.value = null;
  selectedCase.value = id;
  selectedDocument.value = null;
};

const patchListRow = (id: number, patch: Partial<ListRow>) => {
  const index = documents.value.findIndex(item => item.isCase && item.id === id);
  if (index < 0) {
    return;
  }
  documents.value.splice(index, 1, { ...documents.value[index], ...patch });
};

const toggleMyCase = async (row: ListRow) => {
  const result = await api('document-manager/cases/my', { id: row.id });
  if (!result?.ok) {
    root.$emit('msg', 'error', result?.message || 'Не удалось изменить мои дела');
    return;
  }
  patchListRow(row.id, { inMyCases: Boolean(result.inMyCases) });
};

const patchCaseFavorite = (caseId: number, favorite: boolean) => {
  documents.value = documents.value.map(item => (
    item.id === caseId || item.caseId === caseId ? { ...item, isFavorite: favorite } : item
  ));
};

const toggleCaseStar = async (row: ListRow) => {
  const caseId = row.caseId || row.id;
  const result = await api('document-manager/record-favorites/toggle', { caseId });
  if (!result?.ok) {
    root.$emit('msg', 'error', result?.message || 'Не удалось изменить избранное');
    return;
  }
  patchCaseFavorite(caseId, Boolean(result.favorite));
  root.$emit('dou-favorites-changed', { caseId, favorite: result.favorite, case: true });
};

const blockLabel = (block: { title: string; creator: string; createdAt: string }) => (
  [block.title, block.creator, block.createdAt].filter(part => (part || '').trim()).join(', ')
);

const folded = (value: string) => (value || '').toLocaleLowerCase();

const visibleDocuments = computed(() => {
  const filterText = folded(listQuery.value.trim());
  if (!filterText) {
    return documents.value;
  }
  return documents.value.filter(row => folded(row.title).includes(filterText));
});

const visibleBlocks = computed(() => {
  const filterText = folded(listQuery.value.trim());
  if (!filterText) {
    return blocks.value;
  }
  return blocks.value.filter(row => folded(blockLabel(row)).includes(filterText));
});

const selectBlock = (id: number) => {
  showCreatedForm.value = false;
  selectedBlock.value = id;
};

const visibleTests = computed(() => {
  const filterText = folded(listQuery.value.trim());
  if (!filterText) {
    return tests.value;
  }
  return tests.value.filter(row => folded(row.shortTitle || row.title).includes(filterText)
    || folded(row.title).includes(filterText));
});

const selectTest = (id: number) => {
  showCreatedForm.value = false;
  selectedTest.value = id;
};

const openBlockModal = () => {
  blockTitleDraft.value = '';
  blockModalOpen.value = true;
};

const closeBlockModal = () => {
  blockModalOpen.value = false;
  blockTitleDraft.value = '';
};

const confirmBlock = async () => {
  const title = blockTitleDraft.value.trim();
  if (!title) {
    root.$emit('msg', 'error', 'Укажите название блока');
    return;
  }
  const result = await api('document-manager/blocks/create', { title });
  if (!result?.ok) {
    root.$emit('msg', 'error', result?.message || 'Не удалось создать блок');
    return;
  }
  closeBlockModal();
  selectedBlock.value = result.id;
  await loadDocuments();
};

const openFavorite = (payload: number | { id?: number; cases?: boolean }) => {
  const id = typeof payload === 'number' ? payload : Number(payload?.id);
  openedFromDocumentLink.value = false;
  openedFromCaseFavorite.value = typeof payload === 'object' && Boolean(payload?.cases);
  if (id) {
    showCreatedForm.value = false;
    const topicsWereOn = showTopics.value || showTests.value;
    showTopics.value = false;
    showTests.value = false;
    selectedBlock.value = null;
    selectedTest.value = null;
    caseSearch.value = false;
    selectedCase.value = null;
    selectedDocument.value = id;
    if (topicsWereOn) {
      loadDocuments();
    }
  }
};

const openDocumentFromQuery = () => {
  const id = Number(new URLSearchParams(window.location.search).get('document'));
  if (id > 0) {
    showCreatedForm.value = false;
    openedFromCaseFavorite.value = false;
    openedFromDocumentLink.value = true;
    showTopics.value = false;
    showTests.value = false;
    selectedBlock.value = null;
    selectedTest.value = null;
    caseSearch.value = false;
    selectedCase.value = null;
    selectedDocument.value = id;
  }
};

const onCaseFavoriteChanged = (payload?: { caseId?: number; favorite?: boolean; case?: boolean }) => {
  if (!payload?.case || !payload.caseId) {
    return;
  }
  patchCaseFavorite(Number(payload.caseId), Boolean(payload.favorite));
};

onMounted(() => {
  openDocumentFromQuery();
  root.$on('open-dou-document', openFavorite);
  root.$on('dou-favorites-changed', onCaseFavoriteChanged);
  window.addEventListener('keydown', onLinkKey);
});

onUnmounted(() => {
  root.$off('open-dou-document', openFavorite);
  root.$off('dou-favorites-changed', onCaseFavoriteChanged);
  window.removeEventListener('keydown', onLinkKey);
});

const openTestFromQuery = async () => {
  const params = new URLSearchParams(window.location.search);
  const testId = Number(params.get('openTest'));
  if (!(testId > 0)) {
    return;
  }
  const planDocumentId = Number(params.get('planDocument'));
  const planTestId = Number(params.get('planTest'));
  const result = await api('document-manager/documents/open-test', {
    testId,
    planDocumentId: planDocumentId > 0 ? planDocumentId : null,
    planTestId: planTestId > 0 ? planTestId : null,
  });
  if (result?.ok && result.id) {
    window.history.replaceState(null, '', `/ui/document-manager-2?document=${result.id}&resetFilters=1`);
    openDocumentFromQuery();
    return;
  }
  root.$emit('msg', 'error', result?.message || 'Не удалось открыть документ');
};

onMounted(async () => {
  await openTestFromQuery();
  await store.dispatch(actions.INC_LOADING);
  try {
    const data = await researchesPoint.getResearches({ params: { dou: 1, hideTestDefault: 1 } });
    overrideDepartments.value = data?.departments || [];
    const researches = data?.researches || {};
    overrideResearches.value = researches[DOU_RESEARCH_KEY] || [];
  } finally {
    ready.value = true;
    await store.dispatch(actions.DEC_LOADING);
  }
  await loadDocuments();
});

watch(roleFilter, () => {
  loadDocuments();
});

watch(dateRange, () => {
  if (showParticipant.value) {
    loadDocuments();
  }
}, { deep: true });

watch([roleFilter, showHidden, showMyCases, showTopics, showTests, showParticipant], () => {
  try {
    localStorage.setItem(LIST_FILTER_STORAGE_KEY, JSON.stringify({
      role: roleFilter.value,
      hidden: showHidden.value,
      myCases: showMyCases.value,
      topics: showTopics.value,
      tests: showTests.value,
      participant: showParticipant.value,
    }));
  } catch {
    // ignore storage errors
  }
});

watch(leftWidthPx, value => {
  try {
    localStorage.setItem(LEFT_WIDTH_STORAGE_KEY, String(value));
  } catch {
    // ignore storage errors
  }
});

const onVisibilityChange = () => {
  loadDocuments();
};

const onReviewed = () => {
  loadPendingCount();
};
</script>

<style scoped lang="scss">
.root {
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  box-sizing: border-box;
  height: calc(100% - 4px);
  margin-bottom: 4px;
  background-color: #f8f7f7;
}

.top-panel {
  display: flex;
  align-items: stretch;
  flex: 0 0 34px;
  width: 100%;
  height: 34px;
  min-height: 34px;
  margin-left: 0;
  padding-left: 0;
  background-color: #f8f7f7;
}

.search-dates {
  flex: 0 0 126px;
  width: 126px;
  height: 34px;

  ::v-deep .input-daterange {
    width: 126px;
  }

  ::v-deep .form-control,
  ::v-deep .input-group-addon {
    border-radius: 0;
  }
}

.search {
  flex: 0 0 31.25%;
  max-width: 31.25%;
  min-width: 120px;
  height: 34px;
  border-radius: 0;
  padding-left: 10px;
}

.top-panel .btn {
  height: 34px;
  border-radius: 0;
}

.clear-x {
  box-sizing: border-box;
  flex: 0 0 34px;
  width: 34px;
  height: 34px;
  margin: 0;
  padding: 0;
  border: 1px solid #aab2bd;
  border-radius: 0;
  background: #aab2bd;
  color: #fff;
  font-size: 16px;
  line-height: 32px;

  &:hover {
    background: #434a54;
    border-color: #434a54;
    color: #fff;
  }
}

.mode-check {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: 0 0 auto;
  margin: 0;
  height: 34px;
  padding: 0 8px;
  font-size: 12px;
  font-weight: normal;
  cursor: pointer;
  white-space: nowrap;

  input {
    margin: 0;
    pointer-events: none;
  }
}

.body {
  position: relative;
  flex: 1 1 auto;
  min-height: 0;
  width: 100%;
}

.main {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
}

.side {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  min-height: 0;
  background-color: #fff;
}

.side-filters {
  display: flex;
  flex-direction: column;
  flex: 0 0 auto;
  gap: 0;
}

.side-filters > .side-filter-row,
.side-filters > .side-check-line {
  height: 25px;
  min-height: 25px;
  max-height: 25px;
  margin: 0;
  align-items: center;
  box-sizing: border-box;
}

.side-filter-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(112px, 1fr));
}

.side-check {
  flex: 0 0 auto;
  width: auto;
  min-width: 0;
  height: 25px;
  padding: 0 2px;
  gap: 3px;
}

.side-check-hidden {
  width: max-content;
}

.viewer {
  flex: 1 1 auto;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  background-color: #fff;
}

.filter-check {
  display: flex;
  align-items: center;
  gap: 4px;
  width: 100%;
  height: 25px;
  margin: 0;
  padding: 0 8px;
  font-size: 12px;
  font-weight: normal;
  cursor: pointer;
  white-space: nowrap;
  overflow: hidden;

  input {
    flex: 0 0 auto;
    margin: 0;
    pointer-events: none;
  }

  span {
    overflow: hidden;
    text-overflow: ellipsis;
  }
}

.side-filter-row .side-check {
  padding: 0 2px;
  gap: 3px;
}

.side-check-line {
  display: flex;
  flex-direction: row;
  align-items: center;
}

.side-check-line .filter-check {
  width: max-content;
  flex: 0 0 auto;
  overflow: visible;
}

.blocks-add {
  align-self: center;
  flex: 0 0 auto;
  margin: 0 4px 0 0;
  padding: 0;
  border: none;
  background: transparent;
  color: #434a54;
  font-size: 14px;
  line-height: 16px;
}

.doc-list {
  flex: 1 1 auto;
  width: 0;
  min-width: 100%;
  min-height: 0;
  overflow-y: auto;
}

.list-filter-row {
  display: flex;
  flex-direction: row;
  align-items: stretch;
  flex: 0 0 34px;
  box-sizing: border-box;
  height: 34px;
  min-width: 0;
  border-top: 1px solid #b1b1b1;
}

.list-filter-kinds {
  flex: 0 0 auto;
  align-items: center;
}

.list-filter {
  flex: 1 1 auto;
  align-self: stretch;
  width: auto;
  min-width: 0;
  height: auto;
  margin: 0;
  border-color: #b1b1b1;
  border-top: 0;
  border-right: 0;
  border-bottom: 0;
  border-radius: 0;
  box-shadow: none;
}

.doc-row {
  display: flex;
  align-items: stretch;
  min-height: 34px;
  border-bottom: 1px solid #b1b1b1;

  &:first-child {
    border-top: 1px solid #b1b1b1;
  }
}

.case-mark {
  flex: 0 0 28px;
  border: none;
  background: transparent;
  color: #aab2bd;
  cursor: pointer;
}

.case-mark--on {
  color: #93046d;
}

.doc-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1 1 auto;
  width: auto;
  min-width: 0;
  min-height: 34px;
  padding: 1px 8px 1px 10px;
  border: none;
  background-color: transparent;
  color: #434a54;
  font-size: 12px;
  line-height: 16px;
  text-align: left;
  overflow: hidden;

  &:hover {
    background-color: #434a54;
    color: #fff;
  }
}

.doc-title {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  overflow-wrap: anywhere;
  text-align: left;
}

.doc-title--plan {
  overflow-wrap: break-word;
}

.control-tasks {
  height: 100%;
  overflow: auto;
  padding: 12px;
  background: #f8f7f7;
  box-sizing: border-box;
}

.control-tasks__empty {
  color: #888;
  font-size: 13px;
}

.control-head,
.control-task {
  display: grid;
  grid-template-columns:
    88px minmax(120px, 1.3fr) minmax(120px, 1fr) 140px
    minmax(140px, 1.1fr) minmax(140px, 1.1fr) 146px 190px;
  align-items: stretch;
  margin-bottom: 0;
  background: #fff;
}

.control-head {
  position: sticky;
  top: 0;
  z-index: 1;
}

.control-head__sort {
  cursor: pointer;
  user-select: none;
}

.control-head__arrow {
  margin-left: 4px;
}

.control-head > div {
  height: 34px;
  padding: 0 8px;
  overflow: hidden;
  color: #fff;
  font-size: 14px;
  line-height: 32px;
  white-space: nowrap;
  text-overflow: ellipsis;
  background: #aab2bd;
  border: 1px solid #96a0ad;
  box-sizing: border-box;
}

.control-head > div + div,
.control-task > * + * {
  margin-left: -1px;
}

.control-task + .control-task,
.control-head + .control-task {
  margin-top: -1px;
}

.control-task__doc,
.control-task__plan {
  display: block;
  min-height: 34px;
  height: auto;
  padding: 0 8px;
  overflow: hidden;
  color: #434a54;
  font-size: 14px;
  line-height: 32px;
  white-space: nowrap;
  text-overflow: ellipsis;
  background: #fff;
  border: 1px solid #96a0ad;
  box-sizing: border-box;
}

.control-task__done {
  width: 100%;
  min-height: 34px;
  height: auto;
  padding: 0 4px;
  color: #434a54;
  border: 1px solid #96a0ad;
  border-radius: 0;
  box-sizing: border-box;
}

.control-task__date {
  width: 100%;
  max-width: none;
  min-height: 34px;
  height: auto;
  padding: 0 8px;
  color: #434a54;
  border: 1px solid #96a0ad;
  border-radius: 0;
  box-sizing: border-box;
}

.test-letter--open {
  color: #da4453;
  font-weight: 700;
}

.test-letter--passed {
  color: #049372;
}

.control-task__name {
  min-width: 0;
  min-height: 34px;
  height: auto;
  padding: 0 10px;
  overflow: hidden;
  color: #434a54;
  font-size: 14px;
  line-height: 32px;
  text-overflow: ellipsis;
  white-space: nowrap;
  border: 1px solid #96a0ad;
  box-sizing: border-box;
}

.executor {
  min-width: 0;
  width: 100%;
}

.executor--curators {
  height: auto;
}

.executor--curators :deep(.addressee-field) {
  height: 100%;
  min-height: 34px;
  align-items: stretch;
}

.executor--curators :deep(.addressee-field__preview) {
  height: auto;
  min-height: 34px;
  line-height: 20px;
  white-space: normal;
  overflow: visible;
  text-overflow: unset;
}

.doc-draft {
  flex: 0 0 auto;
}

.active-button {
  background-color: #049372;
  color: #fff;
}

.picker {
  flex: 0 0 auto;
  flex-shrink: 0;
  width: 100%;
  height: auto;
  position: relative;
  margin-top: auto;
}

.create-btn {
  flex: 0 0 auto;
  height: 34px;
  border-radius: 0;
}

.case-topic-label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
}

.case-topic-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.link-freeze {
  position: absolute;
  z-index: 30;
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
  background: rgba(255, 255, 255, 0.55);
  cursor: default;
}
</style>
