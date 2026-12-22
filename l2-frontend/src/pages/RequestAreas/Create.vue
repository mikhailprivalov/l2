<template>
  <PageInnerLayout>
    <TwoSidedLayout :left-width-px="800">
      <template #left>
        <TopBottomLayout :top-height-px="200">
          <template #top>
            <AreaPatientPicker
              v-model="cardId"
              :title-for-base="'Пациент'"
              @base="onPatientBase"
            />
          </template>
          <template #bottom>
            <TopBottomLayout
              :top-height-percent="100"
              :split-half="!areasActive || !!(cardId && cardId !== -1 && research && research !== -1)"
              bottom-scrollable
            >
              <template #top>
                <ResearchesPicker
                  v-model="research"
                  :hidetemplates="true"
                  oneselect
                  :autoselect="false"
                  kk="request_creation_areas"
                  just_search
                  :types-only="[3]"
                  hide-type-picker
                  use-hospital-synonym
                  allow-anatomy
                  areas-default
                  @areas-mode="areasActive = $event"
                />
              </template>
              <template #bottom>
                <RequestFields
                  v-if="cardId && cardId !== -1 && research && research !== -1"
                  :value="requestFields"
                  :base-pk="cardBasePk"
                  @input="onRequestFieldsInput"
                  @create:request="createRequest"
                />
              </template>
            </TopBottomLayout>
          </template>
        </topbottomlayout>
        <div
          v-if="isSelectionMode"
          class="selection-overlay"
        />
      </template>
      <template #right>
        <TwoSidedLayout :left-width-px="300">
          <template #left>
            <RequestHistory
              ref="requestHistoryRef"
              key="requestHistoryKey"
              allow-anatomy
              areas-default
              :card-id="cardId"
              :highlighted-request-ids="hoveredRequestIds"
              @request-selected="onRequestSelectedForLink"
              @cancel-selection="onCancelSelection"
              @request-hover="onRequestHover"
            />
          </template>
          <template #right>
            <RequestImageBinding
              ref="requestImageBindingRef"
              key="requestImageBindingKey"
              :is-selection-mode="isSelectionMode"
              :current-image-for-link="currentImageForLink"
              :highlighted-image-id="hoveredRequestId"
              @image-linked="onImageLinked"
              @image-unlinked="onImageUnlinked"
              @request-link-needed="onRequestLinkNeeded"
              @cancel-selection="onCancelSelection"
              @image-hover="onImageHover"
            />
          </template>
        </TwoSidedLayout>
      </template>
    </TwoSidedLayout>
  </PageInnerLayout>
</template>

<script setup lang="ts">
import {
  provide, reactive, ref, watch,
} from 'vue';
import moment from 'moment';

import PageInnerLayout from '@/layouts/PageInnerLayout.vue';
import TwoSidedLayout from '@/layouts/TwoSidedLayout.vue';
import TopBottomLayout from '@/layouts/TopBottomLayout.vue';
import useLoader from '@/hooks/useLoader';
import useNotify from '@/hooks/useNotify';
import api from '@/api';

import type { Directory } from './regions';
import AreaPatientPicker from './AreaPatientPicker.vue';
import ResearchesPicker from './ResearchesPicker.vue';
import RequestImageBinding from '../RequestCreation/RequestImageBinding.vue';
import RequestHistory from './RequestHistory.vue';
import RequestFields from '../RequestCreation/RequestFields.vue';

// Share the directory with both the new request and its details dialog.
const areaCatalog = reactive({
  directory: {} as Directory,
  failed: false,
  async reload() {
    const response = await api('request-areas/catalog');
    areaCatalog.failed = !response?.directory;
    areaCatalog.directory = response?.directory || {};
  },
});
provide('areaCatalog', areaCatalog);
areaCatalog.reload();

const areasActive = ref(true);
const cardId = ref(null);
const cardBasePk = ref<number | null>(null);
const research = ref(null);
const requestHistoryRef = ref();
const requestImageBindingRef = ref();
const isSelectionMode = ref(false);
const currentImageForLink = ref(null);
const hoveredRequestId = ref(null);
const hoveredRequestIds = ref<Array<number | string>>([]);

const loader = useLoader();
const notify = useNotify();

const defaultRequestFields = () => ({
  date: moment().format('YYYY-MM-DD'),
  time: moment().format('HH:mm'),
  modality: '',
  anatomy: '',
  visitReason: '',
  side: '',
  contrast: '',
  contrastAmount: '',
  requestCode: '',
  finSource: null as number | null,
  dose: '',
  cito: false,
  isDynamic: false,
  isExpress: false,
  anamnesis: '',
  comment: '',
  files: [] as any[],
});

type RequestFieldsValue = ReturnType<typeof defaultRequestFields>;

const requestFields = ref<RequestFieldsValue>(defaultRequestFields());

const onRequestFieldsInput = (value: RequestFieldsValue) => {
  requestFields.value = value;
};

const onPatientBase = (pk: number) => {
  cardBasePk.value = pk;
};

async function createRequest() {
  if (!requestFields.value.finSource) {
    notify.error('Не выбран источник финансирования');
    return;
  }
  loader.inc();
  try {
    const files = requestFields.value.files || [];

    const { ok, message } = await api('requests/create', {
      patientId: cardId.value,
      researchId: research.value,
      requestFields: {
        ...requestFields.value,
        files,
      },
    });
    if (!ok) {
      notify.error(message);
    } else {
      notify.ok(message || 'Заявка успешно создана');
      requestFields.value = defaultRequestFields();

      if (requestHistoryRef.value?.handleNewRequestCreated) {
        await requestHistoryRef.value.handleNewRequestCreated();
      } else if (requestHistoryRef.value?.refreshRequests) {
        await requestHistoryRef.value.refreshRequests();
      }
    }
  } catch (error) {
    // eslint-disable-next-line no-console
    console.error(error);
    notify.error('Ошибка при создании заявки');
  } finally {
    loader.dec();
  }
}

const onImageLinked = (requestId: number | string) => {
  if (requestHistoryRef.value?.updateRequestImageStatus) {
    requestHistoryRef.value.updateRequestImageStatus(requestId, true);
  }
};

const onImageUnlinked = (payload: { requestId: number | string; hasImage: boolean } | number | string) => {
  const requestId = typeof payload === 'object' ? payload.requestId : payload;
  const hasImage = typeof payload === 'object' ? payload.hasImage : false;
  if (requestHistoryRef.value?.updateRequestImageStatus) {
    requestHistoryRef.value.updateRequestImageStatus(requestId, hasImage);
  }
};

const onRequestLinkNeeded = (image: any) => {
  if (requestHistoryRef.value?.enterSelectionMode) {
    isSelectionMode.value = true;
    currentImageForLink.value = image;
    requestHistoryRef.value.enterSelectionMode(image);
  }
};

const onRequestSelectedForLink = (request: any) => {
  if (requestHistoryRef.value?.currentImageForLink && requestImageBindingRef.value?.linkImageToRequest) {
    requestImageBindingRef.value.linkImageToRequest(requestHistoryRef.value.currentImageForLink, request);
    requestHistoryRef.value.exitSelectionMode();
    isSelectionMode.value = false;
    currentImageForLink.value = null;
  }
};

const onCancelSelection = () => {
  isSelectionMode.value = false;
  currentImageForLink.value = null;
};

const onRequestHover = (request: any) => {
  if (request?.hasImage) {
    hoveredRequestId.value = request.id;
  } else {
    hoveredRequestId.value = null;
  }
};

const onImageHover = (image: any) => {
  if (image?.requestIds?.length) {
    hoveredRequestIds.value = image.requestIds;
    return;
  }
  if (image?.requestId) {
    hoveredRequestIds.value = [image.requestId];
    return;
  }
  hoveredRequestIds.value = [];
};

watch(cardId, () => {
  requestFields.value = defaultRequestFields();
});
</script>

<style scoped>
.selection-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(255, 255, 255, 0.7);
  z-index: 1000;
  pointer-events: all;
}
</style>
