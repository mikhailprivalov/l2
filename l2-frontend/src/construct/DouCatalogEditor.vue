<template>
  <div class="root">
    <div class="top-editor oneLine">
      <div class="left">
        <div class="input-group">
          <div class="field-slot field-slot--title">
            <span class="input-group-addon">Название</span>
            <input
              v-model="title"
              type="text"
              class="form-control"
            >
          </div>
          <div
            v-if="kind === 'place' || kind === 'section'"
            class="field-slot field-slot--code"
          >
            <span class="input-group-addon">Колонки</span>
            <input
              v-model.number="columnsCount"
              type="number"
              min="1"
              max="12"
              class="form-control"
            >
          </div>
          <div
            v-if="kind === 'place'"
            class="field-slot field-slot--place"
          >
            <span class="input-group-addon">Тип раздела</span>
            <Treeselect
              v-model="typeSectionId"
              class="treeselect-wide treeselect-34px template-select"
              :multiple="false"
              :options="sectionTypeOptions"
              placeholder="Не выбран"
              :append-to-body="true"
              :clearable="true"
            />
          </div>
          <template v-if="kind === 'type' || kind === 'case'">
            <div class="field-slot field-slot--code">
              <span class="input-group-addon">Код</span>
              <input
                v-model="code"
                type="text"
                class="form-control"
                :disabled="kind === 'type' && isTestDefaulta"
              >
            </div>
            <div
              v-if="kind === 'type'"
              class="field-slot field-slot--group"
            >
              <span class="input-group-addon">Группа</span>
              <select
                v-model.number="groupId"
                class="form-control"
                :disabled="isTestDefaulta"
              >
                <option :value="-1">
                  Не выбрана
                </option>
                <option
                  v-for="group in groups || []"
                  :key="group.id"
                  :value="group.id"
                >
                  {{ group.title }}
                </option>
              </select>
            </div>
            <div
              v-if="kind === 'type' || kind === 'case'"
              class="field-slot field-slot--place"
            >
              <span class="input-group-addon">Подраздел/место</span>
              <select
                v-model.number="placeSectionId"
                class="form-control"
                :disabled="kind === 'type' && isTestDefaulta"
              >
                <option :value="-1">
                  Не выбран
                </option>
                <option
                  v-for="place in places || []"
                  :key="place.id"
                  :value="place.id"
                >
                  {{ place.title }}
                </option>
              </select>
            </div>
          </template>
        </div>
      </div>
    </div>
    <div class="content-editor">
      <div
        v-if="kind === 'type'"
        class="templates-block"
      >
        <div class="template-row">
          <div
            class="row-part"
            :class="{ 'is-locked': planLocked || isTestDefaulta }"
          >
            <span class="input-group-addon">План</span>
            <label class="plan-flag">
              <input
                v-model="isPlan"
                type="checkbox"
                :disabled="planLocked || isTestDefaulta"
              >
            </label>
          </div>
          <div class="row-part">
            <span class="input-group-addon">Это тест по умолчанию</span>
            <label class="plan-flag">
              <input
                v-model="isTestDefaulta"
                type="checkbox"
              >
            </label>
          </div>
        </div>
        <div class="template-row">
          <div
            class="row-part row-part--half"
            :class="{ 'is-locked': monitoringLocked || isTestDefaulta }"
          >
            <span class="input-group-addon">Ссылка на мониторинг</span>
            <Treeselect
              v-model="monitoringId"
              class="treeselect-wide treeselect-34px template-select"
              :multiple="false"
              :disable-branch-nodes="true"
              :options="monitoringOptions"
              placeholder="Не выбрана"
              :append-to-body="true"
              :clearable="true"
              :disabled="monitoringLocked || isTestDefaulta"
            />
          </div>
          <div
            class="row-part row-part--half"
            :class="{ 'is-locked': testLocked || isTestDefaulta }"
          >
            <span class="input-group-addon">Ссылка на тест</span>
            <Treeselect
              v-model="testId"
              class="treeselect-wide treeselect-34px template-select"
              :multiple="false"
              :disable-branch-nodes="true"
              :options="testOptions"
              placeholder="Не выбран"
              :append-to-body="true"
              :clearable="true"
              :disabled="testLocked || isTestDefaulta"
            />
          </div>
        </div>
        <div
          class="template-row"
          :class="{ 'is-locked': templatesLocked || isTestDefaulta }"
        >
          <span class="input-group-addon">Шаблоны документа</span>
          <Treeselect
            v-model="templateToAdd"
            class="treeselect-wide treeselect-34px template-select"
            :multiple="false"
            :disable-branch-nodes="true"
            :options="availableTemplates"
            placeholder="Добавить шаблон"
            :append-to-body="true"
            :clearable="true"
            :disabled="templatesLocked || isTestDefaulta"
            @select="onSelectTemplate"
          />
        </div>
        <div
          v-if="selectedTemplates.length === 0"
          class="empty-templates"
        >
          Шаблоны не выбраны
        </div>
        <div
          v-for="(row, index) in selectedTemplates"
          :key="row.id"
          class="template-item"
          :class="{ 'is-locked': templatesLocked || isTestDefaulta }"
        >
          <span class="template-item-title">{{ row.label }}</span>
          <button
            class="btn btn-blue-nb template-item-btn"
            type="button"
            :disabled="templatesLocked || isTestDefaulta || index === 0"
            title="Выше"
            @click="moveTemplate(index, -1)"
          >
            <i class="glyphicon glyphicon-arrow-up" />
          </button>
          <button
            class="btn btn-blue-nb template-item-btn"
            type="button"
            :disabled="templatesLocked || isTestDefaulta || index === selectedTemplates.length - 1"
            title="Ниже"
            @click="moveTemplate(index, 1)"
          >
            <i class="glyphicon glyphicon-arrow-down" />
          </button>
          <button
            class="btn btn-blue-nb template-item-btn"
            type="button"
            title="Удалить"
            :disabled="templatesLocked || isTestDefaulta"
            @click="removeTemplate(index)"
          >
            <i class="glyphicon glyphicon-remove" />
          </button>
        </div>
        <div
          class="template-row"
          :class="{ 'is-locked': isTestDefaulta }"
        >
          <span class="input-group-addon">Шаблон печати</span>
          <div class="print-template-body">
            <template v-if="isTestDefaulta">
              Файл не выбран
            </template>
            <template v-else-if="itemId <= 0">
              Сохраните вид документа, чтобы прикрепить docx
            </template>
            <template v-else>
              <a
                v-if="printTemplateName"
                class="a-under print-template-link"
                :href="printTemplateHref"
                download
              >{{ printTemplateName }}</a>
              <span v-else>Файл не выбран</span>
              <a
                href="#"
                class="a-under"
                @click.prevent="pickPrintTemplate"
              >{{ printTemplateName ? 'Заменить' : 'Добавить docx' }}</a>
              <a
                v-if="printTemplateName"
                href="#"
                class="a-under"
                @click.prevent="removePrintTemplate()"
              >Удалить</a>
            </template>
          </div>
        </div>
        <div
          v-pre
          class="empty-templates"
        >
          В файле: {{id}}.
          Для наставляемого и наставника ещё
          {{id_fio}},
          {{id_dolzhnost}},
          {{id_podrazdelenie}}.
          Штамп ЭЦП: {{stamp_user}}
        </div>
        <div class="template-row">
          <span class="input-group-addon">Согласовать</span>
          <label class="plan-flag">
            <input
              v-model="showApprove"
              type="checkbox"
            >
          </label>
          <span class="input-group-addon">ЭЦП</span>
          <label class="plan-flag">
            <input
              v-model="approveEcp"
              type="checkbox"
              :disabled="!showApprove"
            >
          </label>
        </div>
        <div class="template-row">
          <span class="input-group-addon">На подпись</span>
          <label class="plan-flag">
            <input
              v-model="showSign"
              type="checkbox"
            >
          </label>
        </div>
        <div
          class="template-row"
          :class="{ 'is-locked': isTestDefaulta }"
        >
          <span class="input-group-addon">Создатели</span>
          <AddresseeField
            class="creators-field"
            header="Создатели"
            hide-preview
            :disabled="isTestDefaulta"
            :value="creatorsJson"
            @input="onCreatorsInput"
          />
        </div>
        <div
          v-if="creators.length === 0"
          class="empty-templates"
        >
          Создатели не указаны — доступен всем
        </div>
        <div
          v-for="row in creators"
          :key="row.id"
          class="template-item"
        >
          <span class="template-item-title">{{ row.fio }}</span>
          <button
            class="btn btn-blue-nb template-item-btn"
            type="button"
            title="Удалить"
            :disabled="isTestDefaulta"
            @click="removeCreator(row.id)"
          >
            <i class="glyphicon glyphicon-remove" />
          </button>
        </div>
        <div
          class="template-row"
          :class="{ 'is-locked': isTestDefaulta }"
        >
          <span class="input-group-addon">Журнал куда отнести</span>
          <select
            v-model.number="journalId"
            class="form-control journal-select"
            :disabled="isTestDefaulta"
          >
            <option :value="-1">
              Не выбран
            </option>
            <option
              v-for="journal in journals || []"
              :key="journal.id"
              :value="journal.id"
            >
              {{ journal.title }}
            </option>
          </select>
        </div>
        <div class="template-row">
          <span class="input-group-addon">ЭЦП</span>
          <label class="plan-flag">
            <input
              v-model="creatorEcp"
              type="checkbox"
            >
          </label>
        </div>
      </div>
      <div
        v-else-if="kind === 'case'"
        class="templates-block"
      >
        <div class="template-row">
          <span class="input-group-addon">Документ по умолчанию</span>
          <Treeselect
            v-model="defaultTypeDocumentId"
            class="treeselect-wide treeselect-34px template-select"
            :multiple="false"
            :disable-branch-nodes="true"
            :options="documentTypeOptions"
            placeholder="Выберите вид документа"
            :append-to-body="true"
            :clearable="false"
          />
        </div>
      </div>
      <div
        v-else-if="kind === 'place' || kind === 'section'"
        class="templates-block"
      >
        <div class="template-row access-mode-row">
          <span class="input-group-addon">Доступ</span>
          <label
            class="access-check"
            @click.prevent="accessMode = 'white'"
          >
            <input
              type="checkbox"
              :checked="accessMode === 'white'"
              tabindex="-1"
            >
            <span>Белые</span>
          </label>
          <label
            class="access-check"
            @click.prevent="accessMode = 'black'"
          >
            <input
              type="checkbox"
              :checked="accessMode === 'black'"
              tabindex="-1"
            >
            <span>Черные</span>
          </label>
        </div>
        <div class="template-row">
          <span class="input-group-addon">{{ accessMode === 'white' ? 'Кому доступно' : 'Кому недоступно' }}</span>
          <AddresseeField
            class="creators-field"
            :header="accessMode === 'white' ? 'Белые' : 'Черные'"
            hide-preview
            :value="accessMembersJson"
            @input="onAccessMembersInput"
          />
        </div>
        <div
          v-if="accessMembers.length === 0"
          class="empty-templates"
        >
          {{ accessMode === 'white' ? 'Список пуст — не видит никто' : 'Список пуст — видят все' }}
        </div>
        <div
          v-for="row in accessMembers"
          :key="row.id"
          class="template-item"
        >
          <span class="template-item-title">{{ row.fio }}</span>
          <button
            class="btn btn-blue-nb template-item-btn"
            type="button"
            title="Удалить"
            @click="removeAccessMember(row.id)"
          >
            <i class="glyphicon glyphicon-remove" />
          </button>
        </div>
      </div>
    </div>
    <div class="footer-editor">
      <button
        class="btn btn-blue-nb"
        type="button"
        @click="$emit('cancel')"
      >
        Отмена
      </button>
      <button
        class="btn btn-blue-nb"
        type="button"
        :disabled="!canSave"
        @click="save"
      >
        Сохранить
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import {
  computed, getCurrentInstance, nextTick, onMounted, ref, watch,
} from 'vue';
import Treeselect from '@riophae/vue-treeselect';

import { useStore } from '@/store';
import * as actions from '@/store/action-types';
import api from '@/api';
import { selectFile } from '@/utils';
import AddresseeField from '@/forms/Fields/AddresseeField.vue';

import '@riophae/vue-treeselect/dist/vue-treeselect.css';

interface CatalogGroup {
  id: number;
  title: string;
}

interface LayoutTemplateOption {
  id: number;
  label: string;
  hasNested?: boolean;
  isDisabled?: boolean;
}

interface CreatorPerson {
  id: number;
  fio: string;
  department?: string;
}

const props = defineProps<{
  kind: 'group' | 'type' | 'journal' | 'case' | 'place' | 'section';
  itemId: number;
  titleValue?: string;
  codeValue?: string;
  groupIdValue?: number | null;
  layoutTemplateIdValue?: number | null;
  layoutTemplateIdsValue?: number[];
  layoutTemplatesValue?: LayoutTemplateOption[];
  monitoringIdValue?: number | null;
  monitoringTitleValue?: string;
  testIdValue?: number | null;
  testTitleValue?: string;
  isPlanValue?: boolean;
  isTestDefaultaValue?: boolean;
  showApproveValue?: boolean;
  approveEcpValue?: boolean;
  showSignValue?: boolean;
  creatorEcpValue?: boolean;
  testDefaultOwnerTitle?: string;
  creatorsValue?: CreatorPerson[];
  defaultTypeDocumentIdValue?: number | null;
  placeSectionIdValue?: number | null;
  journalIdValue?: number | null;
  columnsCountValue?: number | null;
  typeSectionIdValue?: number | null;
  accessModeValue?: string | null;
  accessMembersValue?: CreatorPerson[];
  printTemplateNameValue?: string;
  groups?: CatalogGroup[];
  places?: CatalogGroup[];
  journals?: CatalogGroup[];
  sectionTypes?: CatalogGroup[];
}>();

// eslint-disable-next-line no-spaced-func,func-call-spacing
const emit = defineEmits<{
  (e: 'saved', payload: { id: number }): void;
  (e: 'print-template', payload: { id: number; printTemplateName: string }): void;
  (e: 'cancel'): void;
}>();

const store = useStore();
const root = getCurrentInstance().proxy.$root;

const title = ref('');
const code = ref('');
const groupId = ref<number>(-1);
const templateToAdd = ref<number | null>(null);
const layoutTemplates = ref<LayoutTemplateOption[]>([]);
const selectedTemplates = ref<LayoutTemplateOption[]>([]);
const monitoringId = ref<number | null>(null);
const monitoringOptions = ref<LayoutTemplateOption[]>([]);
const testId = ref<number | null>(null);
const testOptions = ref<LayoutTemplateOption[]>([]);
const isPlan = ref(false);
const isTestDefaulta = ref(false);
const showApprove = ref(true);
const approveEcp = ref(false);
const showSign = ref(true);
const creatorEcp = ref(false);
const creators = ref<CreatorPerson[]>([]);
const defaultTypeDocumentId = ref<number>(-1);
const placeSectionId = ref<number>(-1);
const journalId = ref<number>(-1);
const typeSectionId = ref<number | null>(null);
const columnsCount = ref<number>(10);
const accessMode = ref<'white' | 'black'>('black');
const accessMembers = ref<CreatorPerson[]>([]);
const documentTypeOptions = ref<LayoutTemplateOption[]>([]);
const printTemplateName = ref('');
const printTemplateBusy = ref(false);
const printTemplateHref = computed(() => (
  `${window.location.origin}/api/document-manager/types/print-template-file?id=${props.itemId}`
));

const canSave = computed(() => {
  if (!title.value.trim()) {
    return false;
  }
  if (props.kind === 'case' && Number(placeSectionId.value) <= 0) {
    return false;
  }
  if (props.kind === 'place' || props.kind === 'section') {
    const n = Number(columnsCount.value);
    if (!Number.isFinite(n) || n < 1 || n > 12) {
      return false;
    }
  }
  return true;
});

const creatorsJson = computed(() => JSON.stringify(creators.value.map(row => ({
  id: row.id,
  fio: row.fio,
}))));

const accessMembersJson = computed(() => JSON.stringify(accessMembers.value.map(row => ({
  id: row.id,
  fio: row.fio,
}))));

const sectionTypeOptions = computed(() => (props.sectionTypes || []).map(row => ({
  id: row.id,
  label: row.title,
})));

const templatesLocked = computed(() => Boolean(monitoringId.value || testId.value || isPlan.value || isTestDefaulta.value));
const planLocked = computed(() => isTestDefaulta.value || (
  (Boolean(monitoringId.value) || Boolean(testId.value)) && !isPlan.value
));
const monitoringLocked = computed(() => isTestDefaulta.value || ((Boolean(testId.value) || isPlan.value) && !monitoringId.value));
const testLocked = computed(() => isTestDefaulta.value || ((Boolean(monitoringId.value) || isPlan.value) && !testId.value));

const availableTemplates = computed(() => {
  const selected = new Set(selectedTemplates.value.map(row => row.id));
  return layoutTemplates.value
    .filter(row => !selected.has(row.id))
    .map(row => ({
      ...row,
      isDisabled: Boolean(row.isDisabled || row.hasNested),
    }));
});

const applySelectedTemplates = () => {
  if (props.layoutTemplatesValue?.length) {
    selectedTemplates.value = props.layoutTemplatesValue.map(row => ({
      id: row.id,
      label: row.label,
    }));
    return;
  }
  let ids = props.layoutTemplateIdsValue || [];
  if (!ids.length && props.layoutTemplateIdValue) {
    ids = [props.layoutTemplateIdValue];
  }
  selectedTemplates.value = ids.filter(Boolean).map((id) => {
    const option = layoutTemplates.value.find(row => row.id === id);
    return { id, label: option?.label || String(id) };
  });
};

const ensureMonitoringOption = () => {
  const id = monitoringId.value;
  if (!id || monitoringOptions.value.some(row => row.id === id)) {
    return;
  }
  monitoringOptions.value = [
    { id, label: props.monitoringTitleValue || String(id) },
    ...monitoringOptions.value,
  ];
};

const ensureTestOption = () => {
  const id = testId.value;
  if (!id || testOptions.value.some(row => row.id === id)) {
    return;
  }
  testOptions.value = [
    { id, label: props.testTitleValue || String(id) },
    ...testOptions.value,
  ];
};

const clearTestDefaultFields = () => {
  code.value = '';
  groupId.value = -1;
  placeSectionId.value = -1;
  journalId.value = -1;
  isPlan.value = false;
  monitoringId.value = null;
  testId.value = null;
  templateToAdd.value = null;
  selectedTemplates.value = [];
  creators.value = [];
  printTemplateName.value = '';
};

const fill = () => {
  title.value = props.titleValue || '';
  code.value = props.codeValue || '';
  groupId.value = props.groupIdValue ?? -1;
  applySelectedTemplates();
  const linkedMonitoring = Number(props.monitoringIdValue);
  monitoringId.value = Number.isFinite(linkedMonitoring) && linkedMonitoring > 0 ? linkedMonitoring : null;
  ensureMonitoringOption();
  const linkedTest = Number(props.testIdValue);
  testId.value = Number.isFinite(linkedTest) && linkedTest > 0 ? linkedTest : null;
  ensureTestOption();
  isPlan.value = Boolean(props.isPlanValue);
  isTestDefaulta.value = Boolean(props.isTestDefaultaValue);
  showApprove.value = props.showApproveValue !== false;
  approveEcp.value = showApprove.value && Boolean(props.approveEcpValue);
  showSign.value = props.showSignValue !== false;
  creatorEcp.value = Boolean(props.creatorEcpValue);
  creators.value = (props.creatorsValue || []).map(row => ({
    id: row.id,
    fio: row.fio || '',
    department: row.department || '',
  }));
  defaultTypeDocumentId.value = props.defaultTypeDocumentIdValue != null && Number(props.defaultTypeDocumentIdValue) > 0
    ? Number(props.defaultTypeDocumentIdValue)
    : -1;
  placeSectionId.value = props.placeSectionIdValue || -1;
  journalId.value = props.journalIdValue && Number(props.journalIdValue) > 0
    ? Number(props.journalIdValue)
    : -1;
  typeSectionId.value = props.typeSectionIdValue || null;
  const n = Number(props.columnsCountValue);
  columnsCount.value = Number.isFinite(n) && n >= 1 ? n : 10;
  accessMode.value = props.accessModeValue === 'white' ? 'white' : 'black';
  printTemplateName.value = props.printTemplateNameValue || '';
  accessMembers.value = (props.accessMembersValue || []).map(row => ({
    id: row.id,
    fio: row.fio || '',
    department: row.department || '',
  }));
  if (isTestDefaulta.value) {
    clearTestDefaultFields();
  }
};

watch(
  () => [
    props.itemId,
    props.titleValue,
    props.codeValue,
    props.groupIdValue,
    props.layoutTemplateIdValue,
    props.layoutTemplateIdsValue,
    props.layoutTemplatesValue,
    props.monitoringIdValue,
    props.monitoringTitleValue,
    props.testIdValue,
    props.testTitleValue,
    props.isPlanValue,
    props.isTestDefaultaValue,
    props.showApproveValue,
    props.approveEcpValue,
    props.showSignValue,
    props.creatorEcpValue,
    props.creatorsValue,
    props.defaultTypeDocumentIdValue,
    props.placeSectionIdValue,
    props.journalIdValue,
    props.typeSectionIdValue,
    props.columnsCountValue,
    props.accessModeValue,
    props.accessMembersValue,
  ],
  fill,
  { immediate: true },
);

watch(showApprove, (value) => {
  if (!value) {
    approveEcp.value = false;
  }
});

const addTemplateById = (id: number) => {
  const option = layoutTemplates.value.find(row => row.id === id);
  if (!option) {
    root.$emit('msg', 'error', 'Шаблон не найден');
    return;
  }
  if (option.hasNested || option.isDisabled) {
    root.$emit('msg', 'error', 'Нельзя выбрать шаблон с вложенностью');
    return;
  }
  if (selectedTemplates.value.some(row => row.id === option.id)) {
    root.$emit('msg', 'error', 'Шаблон уже добавлен');
    return;
  }
  selectedTemplates.value = [
    ...selectedTemplates.value,
    { id: option.id, label: option.label },
  ];
};

const onSelectTemplate = (node: LayoutTemplateOption) => {
  if (templatesLocked.value) {
    return;
  }
  if (node?.id) {
    addTemplateById(node.id);
  }
  nextTick(() => {
    templateToAdd.value = null;
  });
};

const moveTemplate = (index: number, delta: number) => {
  if (templatesLocked.value) {
    return;
  }
  const nextIndex = index + delta;
  if (nextIndex < 0 || nextIndex >= selectedTemplates.value.length) {
    return;
  }
  const rows = [...selectedTemplates.value];
  const [row] = rows.splice(index, 1);
  rows.splice(nextIndex, 0, row);
  selectedTemplates.value = rows;
};

const removeTemplate = (index: number) => {
  if (templatesLocked.value) {
    return;
  }
  selectedTemplates.value = selectedTemplates.value.filter((_, current) => current !== index);
};

const onCreatorsInput = (value: string) => {
  if (isTestDefaulta.value) {
    return;
  }
  try {
    const parsed = JSON.parse(value || '[]');
    if (!Array.isArray(parsed)) {
      creators.value = [];
      return;
    }
    creators.value = parsed
      .map((item) => {
        const id = Number(item?.id);
        if (!id) {
          return null;
        }
        return {
          id,
          fio: item.fio || '',
          department: item.department || '',
        };
      })
      .filter(Boolean) as CreatorPerson[];
  } catch {
    creators.value = [];
  }
};

const removeCreator = (id: number) => {
  if (isTestDefaulta.value) {
    return;
  }
  creators.value = creators.value.filter(row => row.id !== id);
};

const parsePeople = (value: string): CreatorPerson[] => {
  try {
    const parsed = JSON.parse(value || '[]');
    if (!Array.isArray(parsed)) {
      return [];
    }
    return parsed
      .map((item) => {
        const id = Number(item?.id);
        if (!id) {
          return null;
        }
        return {
          id,
          fio: item.fio || '',
          department: item.department || '',
        };
      })
      .filter(Boolean) as CreatorPerson[];
  } catch {
    return [];
  }
};

const onAccessMembersInput = (value: string) => {
  accessMembers.value = parsePeople(value);
};

const removeAccessMember = (id: number) => {
  accessMembers.value = accessMembers.value.filter(row => row.id !== id);
};

const rememberPrintTemplate = (name: string) => {
  printTemplateName.value = name;
  if (props.itemId > 0) {
    emit('print-template', { id: props.itemId, printTemplateName: name });
  }
};

const pickPrintTemplate = async () => {
  if (isTestDefaulta.value || props.itemId <= 0 || printTemplateBusy.value) {
    return;
  }
  const file = await selectFile('.docx');
  if (!file) {
    return;
  }
  const name = (file.name || '').toLowerCase();
  if (!name.endsWith('.docx')) {
    root.$emit('msg', 'error', 'Нужен файл .docx');
    return;
  }
  if (file.size > 5 * 1024 * 1024) {
    root.$emit('msg', 'error', 'Файл больше 5 МБ');
    return;
  }
  const formData = new FormData();
  formData.append('file', file);
  formData.append('id', String(props.itemId));
  printTemplateBusy.value = true;
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/types/print-template', null, null, null, formData);
    if (result?.ok) {
      rememberPrintTemplate(result.fileName || file.name);
      root.$emit('msg', 'ok', 'Шаблон печати сохранён');
    } else {
      root.$emit('msg', 'error', result?.message || 'Не удалось сохранить шаблон');
    }
  } finally {
    printTemplateBusy.value = false;
    await store.dispatch(actions.DEC_LOADING);
  }
};

const removePrintTemplate = async (force = false) => {
  if (props.itemId <= 0 || printTemplateBusy.value || (!printTemplateName.value && !force)) {
    return;
  }
  printTemplateBusy.value = true;
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/types/print-template-delete', { id: props.itemId });
    if (result?.ok) {
      rememberPrintTemplate('');
      root.$emit('msg', 'ok', 'Шаблон печати удалён');
    } else {
      root.$emit('msg', 'error', result?.message || 'Не удалось удалить шаблон');
    }
  } finally {
    printTemplateBusy.value = false;
    await store.dispatch(actions.DEC_LOADING);
  }
};

watch(isTestDefaulta, (enabled, wasEnabled) => {
  if (!enabled || wasEnabled) {
    return;
  }
  const ownerTitle = (props.testDefaultOwnerTitle || '').trim();
  if (ownerTitle) {
    isTestDefaulta.value = false;
    root.$emit('msg', 'error', `Тест по умолчанию уже задан у вида «${ownerTitle}»`);
    return;
  }
  const hadPrintFile = Boolean(printTemplateName.value) && props.itemId > 0;
  clearTestDefaultFields();
  if (hadPrintFile) {
    removePrintTemplate(true);
  }
});

const loadTests = async () => {
  if (props.kind !== 'type') {
    return;
  }
  const { result } = await api('document-manager/tests/list');
  testOptions.value = (result || []).map((row: { id: number; title: string; shortTitle?: string }) => ({
    id: row.id,
    label: row.shortTitle || row.title,
  }));
  ensureTestOption();
};

const loadMonitorings = async () => {
  if (props.kind !== 'type') {
    return;
  }
  const { rows } = await api('document-manager/monitorings/list');
  monitoringOptions.value = rows || [];
  ensureMonitoringOption();
};

const loadLayoutTemplates = async () => {
  if (props.kind !== 'type') {
    return;
  }
  const { rows } = await api('layout-template/list-treeselect', { pk: -1 });
  layoutTemplates.value = rows || [];
  applySelectedTemplates();
};

const loadDocumentTypes = async () => {
  if (props.kind !== 'case') {
    return;
  }
  const { result } = await api('document-manager/types/list');
  documentTypeOptions.value = [
    { id: -1, label: 'Без документа' },
    ...(result || []).map((row: { id: number; title: string }) => ({
      id: row.id,
      label: row.title,
    })),
  ];
};

onMounted(() => {
  loadLayoutTemplates();
  loadMonitorings();
  loadTests();
  loadDocumentTypes();
});

const save = async () => {
  let endpoint = 'document-manager/types/update';
  if (props.kind === 'group') {
    endpoint = 'document-manager/groups/update';
  } else if (props.kind === 'journal') {
    endpoint = 'document-manager/journals/update';
  } else if (props.kind === 'place') {
    endpoint = 'document-manager/places/update';
  } else if (props.kind === 'section') {
    endpoint = 'document-manager/section-types/update';
  } else if (props.kind === 'case') {
    endpoint = 'document-manager/cases/update';
  }
  await store.dispatch(actions.INC_LOADING);
  try {
    let payload: Record<string, unknown> = {
      id: props.itemId,
      title: title.value,
    };
    if (props.kind === 'place' || props.kind === 'section') {
      payload = {
        ...payload,
        columnsCount: columnsCount.value,
      };
      if (props.kind === 'place') {
        payload.typeSectionId = typeSectionId.value ?? -1;
      }
      payload.accessMode = accessMode.value;
      payload.accessMemberIds = accessMembers.value.map(row => row.id);
    } else if (props.kind === 'case') {
      payload = {
        ...payload,
        code: code.value,
        defaultTypeDocumentId: defaultTypeDocumentId.value,
        placeSectionId: placeSectionId.value,
      };
    } else if (props.kind === 'type') {
      payload = {
        ...payload,
        code: code.value,
        groupId: groupId.value,
        placeSectionId: placeSectionId.value,
        journalId: journalId.value,
        layoutTemplateId: selectedTemplates.value[0]?.id ?? null,
        layoutTemplateIds: selectedTemplates.value.map(row => row.id),
        monitoringId: monitoringId.value,
        testId: testId.value,
        isPlan: isPlan.value,
        isTestDefaulta: isTestDefaulta.value,
        showApprove: showApprove.value,
        approveEcp: showApprove.value && approveEcp.value,
        showSign: showSign.value,
        creatorEcp: creatorEcp.value,
        creatorIds: creators.value.map(row => row.id),
      };
    }
    const result = await api(endpoint, payload);
    if (result?.ok) {
      root.$emit('msg', 'ok', 'Сохранено');
      emit('saved', { id: result.id });
    } else {
      root.$emit('msg', 'error', result?.message || 'Ошибка сохранения');
    }
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};
</script>

<style scoped lang="scss">
.root {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  height: 100%;
  background-color: #f8f7f7;
}

.top-editor {
  display: flex;
  flex: 0 0 34px;
  align-self: stretch;
  width: 100%;
  min-width: 0;
  height: 34px;

  .left {
    flex: 1 1 auto;
    width: 100%;
    min-width: 0;
  }

  .input-group {
    display: flex !important;
    flex-wrap: nowrap;
    align-items: stretch;
    width: 100%;
    margin-bottom: 0;
    height: 34px;
  }

  .input-group-addon {
    display: flex !important;
    align-items: center;
    flex: 0 0 auto;
    float: none !important;
    width: auto;
    height: 34px;
    padding: 0 10px;
    line-height: 22px;
    font-size: 14px;
    font-weight: normal;
    color: #FFF;
    white-space: nowrap;
    background-color: #aab2bd;
    border-top: none;
    border-left: none;
    border-right: none;
    border-bottom: 1px solid #96a0ad;
    border-radius: 0;
  }

  .form-control {
    flex: 1 1 0;
    float: none !important;
    width: auto !important;
    min-width: 0;
    height: 34px;
    padding: 0 10px;
    line-height: 22px;
    font-size: 14px;
    color: #434A54;
    border-top: none;
    border-left: 1px solid #96a0ad;
    border-right: 1px solid #96a0ad;
    border-bottom: 1px solid #96a0ad;
    border-radius: 0;
    display: block !important;
    box-shadow: none;
  }

  .field-slot {
    display: flex;
    flex: 1 1 0;
    min-width: 0;
    align-items: stretch;
  }

  .field-slot--title,
  .field-slot--place {
    flex: 4 1 0;
  }

  .field-slot--code {
    flex: 1 1 0;
  }

  .field-slot--group {
    flex: 3 1 0;
  }

  .field-slot:last-child .form-control {
    border-right: none;
  }
}

.content-editor {
  flex: 1;
  min-height: 0;
  align-self: stretch;
  overflow-y: auto;
}

.templates-block {
  display: flex;
  flex-direction: column;
}

.access-mode-row {
  align-items: stretch;
  background: #fff;
}

.access-check {
  display: flex;
  align-items: center;
  gap: 4px;
  height: 34px;
  margin: 0;
  padding: 0 10px;
  font-size: 14px;
  font-weight: normal;
  cursor: pointer;

  input {
    margin: 0;
    pointer-events: none;
  }
}

.template-row,
.template-item {
  &.is-locked {
    opacity: 0.55;
  }
}

.plan-flag {
  display: flex;
  align-items: center;
  height: 34px;
  padding: 0 10px;
  background: #fff;
  border: 1px solid #ccc;
  border-left: 0;
}

.row-part {
  display: flex;
  align-items: stretch;
  flex: 0 0 auto;
  min-width: 0;

  &.is-locked {
    opacity: 0.55;
  }
}

.row-part--half {
  flex: 1 1 50%;
  max-width: 50%;
}

.journal-select {
  flex: 1 1 0;
  min-width: 0;
  height: 34px;
  padding: 0 10px;
  line-height: 22px;
  font-size: 14px;
  color: #434A54;
  background: #fff;
  border-top: none;
  border-left: 1px solid #96a0ad;
  border-right: none;
  border-bottom: 1px solid #96a0ad;
  border-radius: 0;
  box-shadow: none;
}

.template-row {
  display: flex;
  align-items: stretch;
  height: 34px;

  .input-group-addon {
    display: flex;
    align-items: center;
    flex: 0 0 auto;
    flex-shrink: 0;
    width: auto !important;
    height: 34px;
    padding: 0 10px;
    line-height: 22px;
    font-size: 14px;
    font-weight: normal;
    color: #FFF;
    white-space: nowrap;
    background-color: #aab2bd;
    border-top: none;
    border-left: none;
    border-right: none;
    border-bottom: 1px solid #96a0ad;
    border-radius: 0;
  }
}

.template-select {
  flex: 1 1 0;
  min-width: 0;
}

.creators-field {
  flex: 1 1 0;
  min-width: 0;
}

:deep(.creators-field.addressee-field) {
  height: 34px;
}

:deep(.creators-field.addressee-field--button-only) {
  flex: 0 0 auto;
  background: #fff;
  border-bottom: 1px solid #96a0ad;
}

:deep(.creators-field .addressee-field__btn) {
  flex: 0 0 auto;
  width: auto;
  min-width: 88px;
  padding: 0 12px;
  border-top: none !important;
  border-bottom: none !important;
  border-right: none !important;
  border-left: 1px solid #96a0ad;
}

:deep(.template-select .vue-treeselect__control) {
  height: 34px;
  border-top: none;
  border-left: 1px solid #96a0ad;
  border-right: none;
  border-bottom: 1px solid #96a0ad;
  border-radius: 0;
}

.empty-templates {
  padding: 10px;
  color: #656d78;
}

.print-template-body {
  display: flex;
  flex: 1 1 0;
  align-items: center;
  gap: 12px;
  min-width: 0;
  padding: 0 10px;
  background: #fff;
  border-bottom: 1px solid #96a0ad;

  span,
  .print-template-link {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.template-item {
  display: flex;
  align-items: stretch;
  min-height: 34px;
  border-bottom: 1px solid #b1b1b1;
}

.template-item-title {
  flex: 1 1 0;
  min-width: 0;
  display: flex;
  align-items: center;
  padding: 0 10px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.template-item-btn {
  flex: 0 0 34px;
  width: 34px;
  height: 34px;
  padding: 0;
  border-radius: 0 !important;
  border-top: none !important;
  border-bottom: none !important;
  border-right: none !important;
}

.footer-editor {
  flex: 0 0 34px;
  display: flex;
  justify-content: flex-end;
  align-self: stretch;
  background-color: #f4f4f4;
  border-top: 1px solid #b1b1b1;

  .btn {
    border-radius: 0 !important;
    height: 34px;
    padding: 0 10px;
    line-height: 22px;
    font-size: 14px;
  }
}
</style>
