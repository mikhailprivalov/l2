<template>
  <div class="request-fields-container">
    <div class="custom-form-container">
      <formulate-form
        v-model="formValues"
        :debounce="100"
        @input="onInput"
      >
        <div class="request-fields">
          <div class="half-width">
            <label class="formulate-input-label date-time-label">Дата и время исследования</label>
            <div class="date-time-fields">
              <FormulateInput
                type="date"
                name="date"
                placeholder="ДД.ММ.ГГГГ"
              />
              <FormulateInput
                type="time"
                name="time"
                placeholder="ЧЧ:ММ"
              />
            </div>
          </div>
          <div class="half-width">
            <FormulateInput
              type="number"
              name="dose"
              label="Доза"
              placeholder="мЗв"
            />
          </div>
          <div
            v-if="showCito || showDynamic || showExpress"
            class="half-width"
            style="padding-top: 25px; display: flex; gap: 20px;"
          >
            <FormulateInput
              v-if="showCito"
              type="checkbox"
              name="cito"
              label="Cito"
            />
            <FormulateInput
              v-if="showDynamic"
              type="checkbox"
              name="isDynamic"
              label="Динамика"
            />
            <FormulateInput
              v-if="showExpress"
              type="checkbox"
              name="isExpress"
              label="Экспресс"
            />
          </div>
        </div>
        <div class="request-fields">
          <div class="third-width">
            <label class="formulate-input-label date-time-label">Контраст</label>
            <treeselect
              v-model="formValues.currentContrast"
              :multiple="false"
              :options="contrastOptions"
              :append-to-body="true"
              placeholder="Выберите контраст"
              @input="onInput"
            />
          </div>
          <FormulateInput
            class="third-width"
            type="number"
            name="contrastAmount"
            placeholder="Объём, мг"
            label="Объём"
          />
          <div class="third-width">
            <label class="formulate-input-label date-time-label">Источник финансирования</label>
            <treeselect
              v-model="formValues.finSource"
              :multiple="false"
              :clearable="false"
              :options="finSourceOptions"
              :append-to-body="true"
              placeholder="Источник финансирования"
              @input="onInput"
              @select="onFinSourcePicked"
            />
          </div>
        </div>

        <div
          v-if="showAnatomicalArea || showCode"
          class="request-fields"
        >
          <FormulateInput
            v-if="showAnatomicalArea"
            :class="clinicalCellClass"
            type="text"
            name="anatomy"
            label="Анатомическая область"
            placeholder="Анатомическая область"
            maxlength="255"
          />
          <FormulateInput
            v-if="showAnatomicalArea"
            :class="clinicalCellClass"
            type="text"
            name="visitReason"
            label="Причина обращения"
            placeholder="Причина обращения"
            maxlength="255"
          />
          <FormulateInput
            v-if="showCode"
            :class="clinicalCellClass"
            type="text"
            name="requestCode"
            placeholder="Код"
            label="Код"
            maxlength="100"
          />
        </div>
        <div class="request-fields">
          <FormulateInput
            class="full-width"
            type="textarea"
            name="anamnesis"
            label="Краткий анамнез"
            placeholder="Анамнез"
          />
        </div>
        <div class="request-fields">
          <FormulateInput
            class="half-width"
            type="textarea"
            name="comment"
            label="Комментарий"
            placeholder="Комментарий"
          />
          <div class="half-width">
            <label class="formulate-input-label">Файлы</label>
            <div class="file-upload-container">
              <input
                ref="fileInput"
                type="file"
                multiple
                :accept="fileAccept"
                style="display: none"
                @change="handleFileChange"
              >
              <div
                class="file-drop-zone"
                @click="openFileDialog"
                @dragover.prevent
                @drop.prevent="handleFileDrop"
              >
                <div class="file-drop-content">
                  <i class="fa fa-cloud-upload" />
                  <span>{{ fileUploadHint }}</span>
                </div>
              </div>
              <div
                v-if="selectedFiles.length"
                class="selected-files"
              >
                <div
                  v-for="(file, index) in selectedFiles"
                  :key="`${file.name}-${file.size}-${index}`"
                  class="selected-file"
                >
                  <div class="file-info">
                    <div class="file-icon">
                      <i class="fa fa-file" />
                    </div>
                    <div class="file-details">
                      <div class="file-name">
                        {{ file.name }}
                      </div>
                      <div class="file-size">
                        {{ formatFileSize(file.size) }}
                      </div>
                    </div>
                  </div>
                  <div class="file-actions">
                    <button
                      type="button"
                      class="btn-remove"
                      title="Удалить файл"
                      @click="removeFile(index)"
                    >
                      <i class="fa fa-times" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </formulate-form>
    </div>
    <div class="bottom-buttons">
      <button
        class="btn btn-blue-nb top-inner-select"
        @click.prevent="createRequest"
      >
        Создать заявку
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import {
  computed, onMounted, ref, watch,
} from 'vue';
import isEqual from 'lodash/isEqual';
import Treeselect from '@riophae/vue-treeselect';
import '@riophae/vue-treeselect/dist/vue-treeselect.css';

import useNotify from '@/hooks/useNotify';
import researchesPoint from '@/api/researches-point';
import { useStore } from '@/store';

import finSourceOptionsForBase from './finSourceOptions';
import {
  requestFileAccept,
  requestFileHint,
  requestFileLimitsFromModules,
  takeRequestFiles,
} from './requestFiles';

const props = defineProps<{
  value: Record<string, any>;
  basePk?: number | null;
}>();

// eslint-disable-next-line no-spaced-func,func-call-spacing
const emit = defineEmits<{
  (e: 'input', id: Record<string, any>): void
  (e: 'create:request'): void
}>();

const formValues = ref({
  ...props.value,
  currentContrast: props.value.currentContrast || null,
  finSource: props.value.finSource ?? null,
});
const selectedFiles = ref<File[]>([]);
const fileInput = ref<HTMLInputElement>();
const notify = useNotify();
const store = useStore();
const finSourceTouched = ref(false);
const showCito = computed(() => store.getters.user_data?.requestAllowCito !== false);
const showDynamic = computed(() => store.getters.user_data?.requestAllowDynamic !== false);
const showExpress = computed(() => store.getters.user_data?.requestAllowExpress !== false);
const showCode = computed(() => !!store.getters.modules.show_code_in_request_creation);
const showAnatomicalArea = computed(() => !!store.getters.modules.show_anatomical_area_in_request_creation);
const clinicalCellClass = computed(() => (showCode.value ? 'third-width' : 'half-width'));
const finSourceOptions = computed(() => finSourceOptionsForBase(store.getters.bases, props.basePk));

function fallbackFinSourceId(options: Array<{ id: number; label: string }>) {
  const oms = options.find((row) => String(row.label).trim().toUpperCase() === 'ОМС');
  return (oms || options[0])?.id ?? null;
}

function preferredFinSourceId(options: Array<{ id: number; label: string }>) {
  const hospitalDefault = store.getters.user_data?.defaultFinSource;
  if (hospitalDefault != null && options.some((row) => row.id === hospitalDefault)) {
    return hospitalDefault;
  }
  return fallbackFinSourceId(options);
}

function onFinSourcePicked() {
  finSourceTouched.value = true;
}

function onInput() {
  emit('input', formValues.value);
}

function ensureFinSource() {
  const options = finSourceOptions.value;
  const current = formValues.value.finSource;
  if (finSourceTouched.value && options.some((row) => row.id === current)) {
    return;
  }
  const next = preferredFinSourceId(options);
  if (next === current || (next == null && (current == null || current === ''))) {
    return;
  }
  formValues.value.finSource = next;
  onInput();
}
const fileLimits = computed(() => requestFileLimitsFromModules(store.getters.modules));
const fileUploadHint = computed(() => requestFileHint(fileLimits.value));
const fileAccept = computed(() => requestFileAccept(fileLimits.value));

const contrastOptions = ref([]);

async function getContrastsCollect() {
  const response = await researchesPoint.getContrastCollect();
  contrastOptions.value = response.data;
}

onMounted(() => {
  getContrastsCollect();
  if (!props.value.currentContrast) {
    formValues.value.currentContrast = -1;
  }
});

function formatFileSize(bytes: number): string {
  if (bytes === 0) return '0 Б';
  const k = 1024;
  const sizes = ['Б', 'КБ', 'МБ', 'ГБ'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${Math.round((bytes / (k ** i)) * 100) / 100} ${sizes[i]}`;
}

function convertFileToBase64(file: File): Promise<{ url: string; name: string; type: string }> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = (e) => {
      resolve({
        url: e.target?.result as string,
        name: file.name,
        type: file.type,
      });
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

async function updateFormFiles() {
  formValues.value.files = await Promise.all(selectedFiles.value.map((file) => convertFileToBase64(file)));
}

function addFiles(incoming: File[]) {
  const { accepted, errors } = takeRequestFiles(incoming, selectedFiles.value, 0, fileLimits.value);
  errors.forEach((message) => notify.error(message));
  selectedFiles.value = accepted;
  updateFormFiles();
}

function handleFileChange(event: Event) {
  const input = event.target as HTMLInputElement;
  addFiles(Array.from(input.files || []));
  input.value = '';
}

function handleFileDrop(event: DragEvent) {
  addFiles(Array.from(event.dataTransfer?.files || []));
}

function removeFile(index: number) {
  selectedFiles.value = selectedFiles.value.filter((_, fileIndex) => fileIndex !== index);
  updateFormFiles();
}

function openFileDialog() {
  fileInput.value?.click();
}

function createRequest() {
  emit('create:request');
}

watch(() => props.value, (val) => {
  if (!isEqual(val, formValues.value)) {
    formValues.value = { ...val, finSource: val.finSource ?? null };
    if (val.finSource == null) {
      finSourceTouched.value = false;
    }
  }

  if (!val.files || val.files.length === 0) {
    selectedFiles.value = [];
  }
  ensureFinSource();
}, { deep: true });

watch(finSourceOptions, () => {
  ensureFinSource();
}, { immediate: true });

watch(() => store.getters.user_data?.defaultFinSource, () => {
  ensureFinSource();
});

watch(() => formValues.value.requestCode, (val) => {
  if (typeof val === 'string' && /[/\\]/.test(val)) {
    formValues.value.requestCode = val.replace(/[/\\]/g, '');
  }
});
</script>

<style lang="scss" scoped>
.custom-form-container {
  background: #fff;
  border: 1px solid #ddd;
  border-radius: 6px;
  padding: 8px;
  width: 100%;
  margin-top: 8px;
  position: absolute;
  top: 0;
  left: 0;
  bottom: 34px;
  right: 0;
  overflow-y: auto;
}
.request-fields-container {
  position: absolute;
  top: 0;
  left: 0;
  bottom: 0;
  right: 0;
}
.request-fields {
  display: flex;
  gap: 12px;
  margin-bottom: 6px;
  flex-wrap: nowrap;
}

.half-width {
  flex: 1 1 0;
  min-width: 0;
}
.third-width {
  flex: 1 1 0;
  min-width: 0;
  max-width: 33%;
}
.full-width {
  flex: 0 0 100%;
  max-width: 100%;
}

.cito-checkbox {
  display: flex;
  max-width: 76px;
}

.file-upload-container {
  margin-top: 5px;
}

.file-drop-zone {
  border: 2px dashed #ccc;
  border-radius: 6px;
  padding: 12px;
  text-align: center;
  cursor: pointer;
  transition: border-color 0.3s ease;
  background-color: #f8f9fa;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 50px;
  color: #666;
  font-size: 14px;
  margin-top: 5px;
}

.file-drop-zone:hover {
  border-color: #6c757d;
  background-color: #e9ecef;
}

.file-drop-content {
  display: flex;
  align-items: center;
  gap: 8px;
}

.file-drop-content i {
  font-size: 18px;
  color: #6c757d;
}

.selected-files {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 5px;
}

.selected-file {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background-color: #f8f9fa;
  border: 1px solid #dee2e6;
  border-radius: 4px;
}

.file-info {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.file-icon {
  font-size: 24px;
  color: #049372;
}

.file-details {
  display: flex;
  flex-direction: column;
}

.file-name {
  font-weight: 600;
  color: #333;
  word-break: break-all;
}

.file-size {
  font-size: 14px;
  color: #666;
}

.file-actions {
  display: flex;
  gap: 5px;
}

.btn-remove {
  background: none;
  border: none;
  color: #dc3545;
  font-size: 18px;
  cursor: pointer;
  padding: 0;
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.btn-remove:hover {
  color: #c82333;
}

.formulate-input-label {
  display: block;
  margin-bottom: 5px;
  font-weight: 600;
  font-size: 14px;
  color: #374151;
}

::v-deep .formulate-input .formulate-input-element {
  max-width: 1000px;
  margin-bottom: 0;
}

.full-width ::v-deep .formulate-input .formulate-input-element {
  max-width: 100%;
}

::v-deep .formulate-input-wrapper {
  padding-bottom: 0;
}

::v-deep .formulate-input-element {
    input {
        &[type="date"], &[type="number"], &[type="text"], &[type="time"], &[type="datetime-local"] {
            min-height: 0;
            height: 34px;
        }
    }

    select {
        height: 34px;
    }
}

::v-deep [data-type="radio"] .formulate-input-wrapper {
    &, .formulate-input-group {
        display: flex;
        gap: 12px;
    }
}

.bottom-buttons {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-content: center;
  align-items: stretch;
  height: 34px;
  background-color: #aab2bd;
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 2;
}

.date-time-fields {
  display: flex;
  gap: 6px;
}

.width-treeselect {
  display: flex;
  width: 100px;
}

.date-time-label {
  line-height: 1.5;
  font-size: 0.9em;
  font-weight: 600;
  margin-bottom: 0.1em;
}
</style>
