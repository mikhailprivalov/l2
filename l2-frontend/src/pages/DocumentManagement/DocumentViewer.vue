<template>
  <div class="viewer-root">
    <div
      v-if="!documentId && !caseId"
      class="empty"
    >
      Выберите документ
    </div>
    <div
      v-else
      ref="contentEl"
      class="results-content"
    >
      <div
        v-if="!caseListMode"
        class="research-title"
      >
        <div class="research-left">
          <button
            class="favorite-star"
            :class="{ 'favorite-star--on': inFavorite }"
            type="button"
            :title="inFavorite ? 'Убрать из избранного' : 'В избранное'"
            @click="toggleRecordFavorite"
          >
            <i class="fa fa-star" />
          </button>
          <a
            v-if="documentId"
            class="a-under doc-number"
            :href="caseDocumentHref(documentId)"
            target="_blank"
            rel="noopener"
          >{{ documentId }}</a>
          <span class="research-title-text">{{ displayTitle }}</span>
          <span
            v-if="registrationNumber && registrationNumber !== displayTitle"
            class="doc-reg-number"
          >{{ registrationNumber }}</span>
          <span
            v-if="anyApproverRejected"
            class="doc-agreed doc-agreed--no"
          >Не согласован</span>
          <span
            v-else-if="allApproversAgreed"
            class="doc-agreed"
          >Согласован</span>
          <span
            v-if="(showSign && allSignersSigned) || creatorSigned"
            class="doc-agreed"
          >Подписан</span>
        </div>
        <div class="research-right">
          <button
            v-if="research && !formLocked"
            v-tippy
            class="btn btn-blue-nb save-doc-btn"
            type="button"
            title="Сохранить без подтверждения"
            @click="save"
          >
            <i class="fa fa-save" />
          </button>
        </div>
      </div>
      <div
        v-if="!caseListMode && (parentDocument || linkedDocuments.length)"
        class="doc-links"
      >
        <div
          v-if="parentDocument"
          class="doc-links__row"
        >
          <span>Основание</span>
          <a
            class="a-under"
            :href="caseDocumentHref(parentDocument.id)"
            target="_blank"
            rel="noopener"
          >{{ parentDocument.title }}</a>
        </div>
        <div
          v-if="linkedDocuments.length"
          class="doc-links__row"
        >
          <span>Связанные документы</span>
          <span class="doc-links__list">
            <a
              v-for="row in linkedDocuments"
              :key="row.id"
              class="a-under"
              :href="caseDocumentHref(row.id)"
              target="_blank"
              rel="noopener"
            >{{ row.title }}</a>
          </span>
        </div>
      </div>
      <div
        v-if="caseBlock"
        class="case-block"
        :data-document-form="documentId ? null : ''"
      >
        <div class="case-block__label">
          <button
            class="favorite-star"
            :class="{ 'favorite-star--on': caseInFavorite }"
            type="button"
            :title="caseInFavorite ? 'Убрать из избранного' : 'В избранное'"
            @click="toggleCaseFavorite"
          >
            <i class="fa fa-star" />
          </button>
          Дело № {{ caseBlock.id }}
        </div>
        <label class="case-block__topic">
          <span>Тема</span>
          <input
            v-model="caseTopic"
            type="text"
            required
            :disabled="!canEditCaseTopic"
            @blur="saveCaseTopic"
          >
        </label>
        <div class="case-block__meta">
          Дата создания: {{ caseBlock.createdAt || '—' }}
          <span class="case-block__gap" />
          Создатель: {{ caseBlock.creator || '—' }}
        </div>
        <label class="case-block__topic">
          <span>Комментарий</span>
          <textarea
            v-model="caseComment"
            rows="2"
            :disabled="!canEditCase"
            @blur="saveCaseComment"
          />
        </label>
        <div
          v-if="caseClosedAt"
          class="case-block__meta"
        >
          Дата закрытия: {{ caseClosedAt }}
          <span class="case-block__gap" />
          Кто закрыл: {{ caseClosedBy || '—' }}
        </div>
        <div
          v-if="canCloseCase"
          class="case-block__close-row"
        >
          <button
            class="btn btn-blue-nb"
            type="button"
            @click="closeCase"
          >
            Закрыть дело
          </button>
        </div>
        <div class="case-block__access">
          <span>Доступ</span>
          <AddresseeField
            class="case-block__access-field"
            header="Доступ к делу"
            :value="caseAccess"
            :disabled="!canEditCaseAccess"
            @input="onCaseAccess"
          />
        </div>
        <div
          v-if="caseListMode && (caseDocuments.length || caseId)"
          class="case-docs"
        >
          <div class="case-docs__head">
            <button
              class="case-docs__toggle"
              type="button"
              title="Развернуть все"
              @click="expandAllDocuments"
            >
              +
            </button>
            <button
              class="case-docs__toggle"
              type="button"
              title="Свернуть все"
              @click="collapseAllDocuments"
            >
              −
            </button>
            <span class="case-docs__title">Документы</span>
          </div>
          <div
            v-for="row in caseDocuments"
            :key="row.id"
            class="case-docs__item"
            :class="{ 'case-docs__item--open': row.expanded }"
          >
            <div class="case-docs__row">
              <button
                class="case-docs__toggle"
                type="button"
                :title="row.expanded ? 'Свернуть' : 'Развернуть'"
                @click="toggleDocumentBody(row.id)"
              >
                {{ row.expanded ? '−' : '+' }}
              </button>
              <span class="case-docs__line">{{ caseDocumentLine(row) }}</span>
              <a
                class="case-docs__link"
                :href="caseDocumentHref(row.id)"
                target="_blank"
                rel="noopener"
              >Перейти</a>
            </div>
            <div
              v-if="row.expanded"
              class="case-docs__body"
            >
              <div
                v-if="row.loading"
                class="empty"
              >
                Загрузка...
              </div>
              <template v-else-if="row.loaded">
                <DocumentTestPanel
                  v-if="row.testId"
                  :key="`${row.id}-${row.confirmed}`"
                  :test-id="row.testId"
                  :document-id="row.id"
                  :answerable="!(row.confirmed || row.approvalJournalCopy)"
                  :review="Boolean(row.confirmed || row.approvalJournalCopy)"
                  @saved="onTestSaved(row.id, $event)"
                />
                <div
                  v-else-if="!row.research"
                  class="empty"
                >
                  У вида не выбран шаблон
                </div>
                <template v-else>
                  <div
                    v-if="row.authorLine"
                    class="group"
                  >
                    <div class="group-title">
                      {{ row.authorLine }}
                    </div>
                  </div>
                  <DescriptiveForm
                    :key="`${row.id}-${row.issPk}-${row.confirmed}-${row.approvalJournalCopy}`"
                    :research="row.research"
                    :confirmed="row.confirmed || row.approvalJournalCopy"
                    :patient="patient"
                    :pk="row.issPk"
                    :document-id="row.id"
                  />
                </template>
              </template>
              <template v-if="row.loaded && (row.research || row.testId)">
                <div
                  v-if="row.whoConfirmed"
                  class="group"
                >
                  <div class="fields">
                    <div class="field">
                      <label class="field-title">Подтверждено</label>
                      <div class="field-value simple-value">
                        {{ row.whoConfirmed }}
                      </div>
                    </div>
                  </div>
                </div>
                <div class="control-row">
                  <div class="res-title">
                    {{ row.typeTitle }}:
                  </div>
                  <a
                    v-if="row.hasPrintTemplate"
                    class="print-link a-under"
                    :href="printHref(row.id, 'docx')"
                    download
                  >docx</a>
                  <a
                    class="print-link a-under"
                    :href="printHref(row.id, 'pdf')"
                    target="_blank"
                    rel="noopener"
                  >pdf</a>
                  <button
                    v-if="row.canCreatorSign"
                    class="btn btn-blue-nb sign-doc-btn"
                    type="button"
                    :disabled="signBusy"
                    @click="openCreatorSign(row.id)"
                  >
                    Подписать
                  </button>
                  <button
                    v-if="!row.confirmed && !row.approvalJournalCopy"
                    class="btn btn-blue-nb"
                    type="button"
                    @click="saveDocument(row.id)"
                  >
                    Сохранить
                  </button>
                  <button
                    v-if="!row.confirmed && !row.approvalJournalCopy"
                    class="btn btn-blue-nb"
                    type="button"
                    @click="confirmDocument(row.id)"
                  >
                    Сохранить и подтвердить
                  </button>
                  <button
                    v-if="row.confirmed && row.canReset"
                    class="btn btn-blue-nb"
                    type="button"
                    @click="resetDocument(row.id)"
                  >
                    Сброс подтверждения
                  </button>
                  <button
                    v-if="row.canHide && !row.isHidden"
                    class="btn btn-blue-nb"
                    type="button"
                    @click="setDocumentHidden(row.id, true)"
                  >
                    Скрыть
                  </button>
                  <button
                    v-if="row.canHide && row.isHidden"
                    class="btn btn-blue-nb"
                    type="button"
                    @click="setDocumentHidden(row.id, false)"
                  >
                    Показать
                  </button>
                </div>
                <div class="doc-case-select">
                  <span>Дело</span>
                  <Treeselect
                    :value="row.caseIds"
                    class="doc-case-select__field"
                    :multiple="true"
                    :options="row.availableCases"
                    placeholder="Выберите дело"
                    no-options-text="Нет доступных дел"
                    :append-to-body="true"
                    @input="onRowCases(row.id, $event)"
                  />
                </div>
              </template>
            </div>
          </div>
        </div>
      </div>
      <div
        v-if="!caseListMode && loaded && !isPlan && testId && confirmed && canReset"
        class="control-row"
      >
        <button
          class="btn btn-blue-nb"
          type="button"
          @click="resetConfirm"
        >
          Сброс подтверждения
        </button>
      </div>
      <DocumentTestPanel
        v-if="!caseListMode && loaded && !isPlan && testId"
        :key="`${documentId}-${confirmed}`"
        data-document-form
        :test-id="testId"
        :document-id="documentId"
        :answerable="!formLocked"
        :review="formLocked"
        @saved="onTestSaved(documentId, $event)"
      />
      <div
        v-else-if="!caseListMode && loaded && !research && !isPlan"
        class="empty"
        data-document-form
      >
        У вида не выбран шаблон
      </div>
      <div
        v-if="!caseListMode && isPlan && planPreset"
        data-document-form
      >
        <DouPlanEditor
          :plan-id="0"
          document-mode
          :document-id="documentId"
          :readonly="formLocked"
          :preset="planPreset"
          :curator-id="controlCuratorId"
          @saved="onPlanSaved"
        >
          <template #leading>
            <button
              v-if="hasDocumentLinks"
              v-tippy
              class="btn btn-blue-nb links-doc-btn links-doc-btn--edge"
              type="button"
              title="Связи"
              @click="openLinkMap"
            >
              <i class="fa-solid fa-diagram-project" />
            </button>
            <a
              v-if="hasPrintTemplate && documentId"
              class="print-link a-under"
              :href="printHref(documentId, 'docx')"
              download
            >docx</a>
            <a
              v-if="documentId"
              class="print-link a-under"
              :href="printHref(documentId, 'pdf')"
              target="_blank"
              rel="noopener"
            >pdf</a>
            <button
              v-if="canCreatorSign"
              class="btn btn-blue-nb sign-doc-btn"
              type="button"
              :disabled="signBusy"
              @click="openCreatorSign(documentId)"
            >
              Подписать
            </button>
          </template>
          <template #trailing>
            <button
              v-if="confirmed && canReset"
              class="btn btn-blue-nb"
              type="button"
              @click="resetConfirm"
            >
              Сброс подтверждения
            </button>
            <button
              v-if="canHide && !isHidden"
              class="btn btn-blue-nb"
              type="button"
              @click="setHidden(true)"
            >
              Скрыть
            </button>
            <button
              v-if="canHide && isHidden"
              class="btn btn-blue-nb"
              type="button"
              @click="setHidden(false)"
            >
              Показать
            </button>
            <button
              v-if="documentId && confirmed"
              class="btn btn-blue-nb"
              type="button"
              @click="emit('link-document')"
            >
              Связать документ
            </button>
          </template>
        </DouPlanEditor>
      </div>
      <div
        v-if="!caseListMode && loaded && isPlan && !planPreset"
        class="empty"
        data-document-form
      >
        План не найден
      </div>
      <div
        v-if="!caseListMode && research && !isPlan && !testId"
        data-document-form
      >
        <div
          v-if="authorLine"
          class="group"
        >
          <div class="group-title">
            {{ authorLine }}
          </div>
        </div>
        <DescriptiveForm
          :key="`${documentId}-${issPk}-${formLocked}`"
          :research="research"
          :confirmed="formLocked"
          :patient="patient"
          :pk="issPk"
          :document-id="documentId"
          :control-plan-id="controlPlanId"
          :curator-id="controlCuratorId"
        />
      </div>
      <div
        v-if="!caseListMode && whoConfirmed"
        class="group"
      >
        <div class="fields">
          <div class="field">
            <label class="field-title">Подтверждено</label>
            <div class="field-value simple-value">
              {{ whoConfirmed }}
            </div>
          </div>
        </div>
      </div>
      <div
        v-if="!caseListMode && research && !isPlan"
        class="control-row"
      >
        <button
          v-if="hasDocumentLinks"
          v-tippy
          class="btn btn-blue-nb links-doc-btn"
          type="button"
          title="Связи"
          @click="openLinkMap"
        >
          <i class="fa-solid fa-diagram-project" />
        </button>
        <div class="res-title">
          <a
            v-if="documentId"
            class="a-under doc-number"
            :href="caseDocumentHref(documentId)"
            target="_blank"
            rel="noopener"
          >{{ documentId }}</a>
          {{ displayTitle }}:
        </div>
        <a
          v-if="hasPrintTemplate && documentId"
          class="print-link a-under"
          :href="printHref(documentId, 'docx')"
          download
        >docx</a>
        <a
          v-if="documentId"
          class="print-link a-under"
          :href="printHref(documentId, 'pdf')"
          target="_blank"
          rel="noopener"
        >pdf</a>
        <button
          v-if="canCreatorSign"
          class="btn btn-blue-nb sign-doc-btn"
          type="button"
          :disabled="signBusy"
          @click="openCreatorSign(documentId)"
        >
          Подписать
        </button>
        <button
          v-if="!formLocked"
          class="btn btn-blue-nb"
          type="button"
          @click="save"
        >
          Сохранить
        </button>
        <button
          v-if="!formLocked"
          class="btn btn-blue-nb"
          type="button"
          @click="confirm"
        >
          Сохранить и подтвердить
        </button>
        <button
          v-if="confirmed && canReset"
          class="btn btn-blue-nb"
          type="button"
          @click="resetConfirm"
        >
          Сброс подтверждения
        </button>
        <button
          v-if="canHide && !isHidden"
          class="btn btn-blue-nb"
          type="button"
          @click="setHidden(true)"
        >
          Скрыть
        </button>
        <button
          v-if="canHide && isHidden"
          class="btn btn-blue-nb"
          type="button"
          @click="setHidden(false)"
        >
          Показать
        </button>
        <button
          v-if="documentId && confirmed"
          class="btn btn-blue-nb"
          type="button"
          @click="emit('link-document')"
        >
          Связать документ
        </button>
      </div>
      <div
        v-else-if="!caseListMode && documentId && confirmed && !(isPlan && planPreset)"
        class="control-row"
      >
        <button
          v-if="hasDocumentLinks"
          v-tippy
          class="btn btn-blue-nb links-doc-btn"
          type="button"
          title="Связи"
          @click="openLinkMap"
        >
          <i class="fa-solid fa-diagram-project" />
        </button>
        <div class="res-title" />
        <a
          v-if="documentId"
          class="print-link a-under"
          :href="printHref(documentId, 'pdf')"
          target="_blank"
          rel="noopener"
        >pdf</a>
        <button
          v-if="canCreatorSign"
          class="btn btn-blue-nb sign-doc-btn"
          type="button"
          :disabled="signBusy"
          @click="openCreatorSign(documentId)"
        >
          Подписать
        </button>
        <button
          class="btn btn-blue-nb"
          type="button"
          @click="emit('link-document')"
        >
          Связать документ
        </button>
      </div>
      <div
        v-if="!caseListMode && approvalMode && (research || loaded)"
        class="group"
      >
        <div class="group-title">
          Согласование
          <span class="approval-order-label">{{ approvalOrderLabel }}</span>
        </div>
        <div class="fields">
          <div class="approval-status">
            <div
              v-for="row in approvalStatuses"
              :key="row.id"
              class="approval-status__row"
            >
              <span class="approval-status__fio">{{ approvalPerson(row) }}</span>
              <span
                class="approval-status__state"
                :class="`approval-status__state--${row.status}`"
              >{{ approvalStatusText(row.status) }}</span>
              <span class="approval-status__date">{{ row.decidedAt }}</span>
              <span class="approval-status__comment">
                <textarea
                  v-if="canDecideRow(row)"
                  :ref="bindApprovalComment"
                  v-model="approvalComment"
                  class="approval-status__comment-input"
                  maxlength="130"
                  rows="1"
                  @input="fitApprovalComment"
                />
                <template v-else>{{ row.comment }}</template>
              </span>
              <span class="approval-status__action">
                <button
                  v-if="canDecideRow(row)"
                  class="btn approval-status__btn"
                  :class="approvalComment.trim() ? 'btn-danger' : 'approval-status__btn--agree'"
                  type="button"
                  @click="approveMine"
                >
                  {{ approvalButtonLabel }}
                </button>
                <button
                  v-else-if="canCancelRow(row)"
                  class="btn btn-blue-nb approval-status__btn"
                  type="button"
                  @click="cancelApproval(row)"
                >
                  Отменить
                </button>
              </span>
            </div>
          </div>
        </div>
      </div>
      <div
        v-if="showApprove && !caseListMode && !approvalMode && (research || loaded)"
        class="doc-approvals"
      >
        <div class="doc-approvals__title">
          Согласования
          <button
            v-if="approversEditable && approvalOrder === 'sequential' && !showParallelStage"
            class="doc-approvals__add"
            type="button"
            title="Добавить параллельное согласование"
            @click="addParallelStage"
          >
            +
          </button>
        </div>
        <div class="doc-approvals__stage">
          <div class="doc-approvers__line">
            <div
              v-if="approversEditable"
              class="doc-approvers__order"
              @click.stop
            >
              <button
                class="doc-approvers__order-select"
                type="button"
                @click="approvalOrderOpen = !approvalOrderOpen"
              >
                {{ approvalOrderTitle }}
              </button>
              <div
                v-if="approvalOrderOpen"
                class="doc-approvers__order-menu"
              >
                <button
                  class="doc-approvers__order-item"
                  :class="{ 'doc-approvers__order-item--current': approvalOrder === 'parallel' }"
                  type="button"
                  @click="pickApprovalOrder('parallel')"
                >
                  Параллельно
                </button>
                <button
                  class="doc-approvers__order-item"
                  :class="{ 'doc-approvers__order-item--current': approvalOrder === 'sequential' }"
                  type="button"
                  @click="pickApprovalOrder('sequential')"
                >
                  Последовательно
                </button>
              </div>
            </div>
            <span
              v-else
              class="doc-approvers__order-label"
            >{{ approvalOrderTitle }}</span>
            <AddresseeField
              header="Согласовать"
              :value="approvers"
              :disabled="!approversEditable"
              @input="onApprovers"
            />
          </div>
          <div
            v-if="approvalOrder === 'sequential'"
            class="doc-approvers__hint"
          >
            Сначала по порядку. После этого параллельный список согласует одновременно
          </div>
          <div
            v-for="(line, index) in approvalSentLines"
            :key="`sent-${line}-${index}`"
            class="doc-approvers__sent"
          >
            Отправил: {{ line }}
          </div>
        </div>
        <div
          v-if="showParallelStage"
          class="doc-approvals__stage"
        >
          <div class="doc-approvers__line">
            <span class="doc-approvers__order-label">Параллельно</span>
            <AddresseeField
              header="Параллельно"
              :value="parallelApprovers"
              :disabled="!approversEditable"
              @input="onParallelApprovers"
            />
            <button
              v-if="approversEditable"
              class="doc-approvals__remove"
              type="button"
              title="Убрать параллельное согласование"
              @click="removeParallelStage"
            >
              ×
            </button>
          </div>
          <div
            v-for="(line, index) in parallelSentLines"
            :key="`parallel-sent-${line}-${index}`"
            class="doc-approvers__sent"
          >
            Отправил: {{ line }}
          </div>
        </div>
      </div>
      <div
        v-if="showSign && !caseListMode && !approvalMode && (research || loaded)"
        class="doc-case-select doc-approvers"
      >
        <span>На подпись</span>
        <div class="doc-case-select__field doc-approvers__body">
          <AddresseeField
            header="На подпись"
            :value="signers"
            :disabled="!canEditSigners"
            @input="onSigners"
          />
          <button
            v-if="signatureMode && canSign"
            class="btn btn-blue-nb sign-doc-btn"
            type="button"
            :disabled="signBusy"
            @click="openSign"
          >
            Подписать
          </button>
          <div
            v-if="signStatuses.length"
            class="approval-status approval-status--view sign-status"
          >
            <div
              v-for="row in signStatuses"
              :key="row.id"
              class="approval-status__row"
            >
              <span class="approval-status__fio">{{ row.fio }}</span>
              <span
                class="approval-status__state"
                :class="`approval-status__state--${row.status}`"
              >{{ signStatusText(row.status) }}</span>
              <span class="approval-status__date">{{ row.signedAt }}</span>
            </div>
          </div>
        </div>
      </div>
      <div
        v-if="!caseListMode && !approvalMode && (research || loaded)"
        class="doc-case-select"
      >
        <span>Дело</span>
        <Treeselect
          :value="selectedCaseIds"
          class="doc-case-select__field"
          :multiple="true"
          :options="availableCases"
          placeholder="Выберите дело"
          no-options-text="Нет доступных дел"
          :append-to-body="true"
          @input="onMainCases"
        />
      </div>
      <div
        v-if="!caseListMode && !approvalMode && (research || loaded)"
        class="doc-case-select"
      >
        <span>Блок</span>
        <Treeselect
          :value="selectedBlockIds"
          class="doc-case-select__field"
          :multiple="true"
          :options="availableBlocks"
          :disabled="!canChangeBlock"
          placeholder="Выберите блок"
          no-options-text="Нет доступных блоков"
          :append-to-body="true"
          @input="onMainBlocks"
        />
      </div>
      <div
        v-if="!caseListMode && !approvalMode && approvalStatuses.length"
        class="group"
      >
        <div class="group-title">
          Согласование
          <span class="approval-order-label">{{ approvalOrderLabel }}</span>
        </div>
        <div class="fields">
          <div
            class="approval-status"
            :class="{ 'approval-status--view': !hasOwnApprovalCancel }"
          >
            <div
              v-for="row in approvalStatuses"
              :key="row.id"
              class="approval-status__row"
            >
              <span class="approval-status__fio">{{ approvalPerson(row) }}</span>
              <span
                class="approval-status__state"
                :class="`approval-status__state--${row.status}`"
              >{{ approvalStatusText(row.status) }}</span>
              <span class="approval-status__date">{{ row.decidedAt }}</span>
              <span class="approval-status__comment">{{ row.comment }}</span>
              <span
                v-if="hasOwnApprovalCancel"
                class="approval-status__action"
              >
                <button
                  v-if="canCancelRow(row)"
                  class="btn btn-blue-nb approval-status__btn"
                  type="button"
                  @click="cancelApproval(row)"
                >
                  Отменить
                </button>
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
    <Modal
      v-if="linkMapOpen"
      white-bg="true"
      max-width="720px"
      width="100%"
      margin-left-right="auto"
      @close="closeLinkMap"
    >
      <span slot="header">Связи документа</span>
      <div slot="body">
        <div
          v-for="row in linkMapRows"
          :key="`${row.depth}-${row.id}`"
          class="link-map-row"
          :style="{ paddingLeft: `${12 + row.depth * 18}px` }"
        >
          <span
            v-if="row.current"
            class="link-map-row__current"
          >{{ row.title }}</span>
          <a
            v-else
            class="a-under"
            :href="caseDocumentHref(row.id)"
            target="_blank"
            rel="noopener"
          >{{ row.title }}</a>
        </div>
      </div>
    </Modal>
    <Modal
      v-if="signOpen"
      show-footer="true"
      white-bg="true"
      min-width="640px"
      @close="closeSign"
    >
      <span slot="header">{{ signModalTitle }}</span>
      <div
        slot="body"
        class="sign-body"
      >
        <div v-if="!signChecked">
          загрузка
        </div>
        <div
          v-else-if="!signHasPlugin"
          class="status-error"
        >
          Плагин CSP не настроен
        </div>
        <template v-else>
          <select
            v-if="signCertificates.length"
            v-model="selectedThumbprint"
            class="form-control"
          >
            <option
              v-for="certificate in signCertificates"
              :key="certificate.thumbprint"
              :value="certificate.thumbprint"
            >
              {{ certificate.name }}
            </option>
          </select>
          <div
            v-else
            class="status-error"
          >
            Нет сертификатов
          </div>
          <div
            v-if="selectedCertificate"
            class="sign-body__cert"
          >
            <div>{{ selectedCertificate.thumbprint }}</div>
            <div>{{ selectedCertificate.validFrom }} — {{ selectedCertificate.validTo }}</div>
          </div>
        </template>
      </div>
      <div
        slot="footer"
        class="sign-footer"
      >
        <button
          type="button"
          class="btn btn-blue-nb"
          @click="closeSign"
        >
          Закрыть
        </button>
        <button
          type="button"
          class="btn btn-blue-nb"
          :disabled="signBusy || !selectedThumbprint"
          @click="confirmSign"
        >
          {{ signModalTitle }}
        </button>
      </div>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import {
  computed, getCurrentInstance, nextTick, onMounted, onUnmounted, ref, watch,
} from 'vue';
import moment from 'moment';
import {
  createDetachedSignature,
  createHash,
  getCertificate,
  getSystemInfo,
  getUserCertificates,
} from 'crypto-pro';
import Treeselect from '@riophae/vue-treeselect';

import { useStore } from '@/store';
import * as actions from '@/store/action-types';
import api from '@/api';
import { buildParaclinicResultFormData } from '@/api/buildParaclinicResultFormData';
import { vField, vGroup } from '@/components/visibility-triggers';
import DescriptiveForm from '@/forms/DescriptiveForm.vue';
import DouPlanEditor from '@/construct/DouPlanEditor.vue';
import DocumentTestPanel from '@/pages/DocumentManagement/DocumentTestPanel.vue';
import AddresseeField from '@/forms/Fields/AddresseeField.vue';
import Modal from '@/ui-cards/Modal.vue';
import { convertSubjectNameToTitle } from '@/utils';

import '@riophae/vue-treeselect/dist/vue-treeselect.css';

const props = defineProps<{
  documentId?: number | null;
  caseId?: number | null;
  showCaseDocuments?: boolean;
  focusForm?: boolean;
  approvalMode?: boolean;
  signatureMode?: boolean;
  controlPlanId?: number | null;
  registeredNumber?: string;
}>();

// eslint-disable-next-line no-spaced-func,func-call-spacing
const emit = defineEmits<{
  (e: 'visibility-change'): void;
  (e: 'reviewed'): void;
  (e: 'opened'): void;
  (e: 'approved'): void;
  (e: 'signed'): void;
  (e: 'link-document'): void;
}>();

const store = useStore();
const root = getCurrentInstance().proxy.$root;

const contentEl = ref<HTMLElement | null>(null);
const title = ref('');
const authorLine = ref('');
const registrationNumber = ref('');

watch(() => props.registeredNumber, (value) => {
  if (value) {
    registrationNumber.value = value;
  }
});

const displayTitle = computed(() => {
  const text = (title.value || '').trim();
  const id = Number(props.documentId);
  if (!Number.isFinite(id) || id < 1) {
    return text;
  }
  const suffix = `№${id}`;
  if (text.endsWith(suffix)) {
    return text.slice(0, -suffix.length).trim();
  }
  return text;
});
const research = ref(null);
const isPlan = ref(false);
const testId = ref<number | null>(null);
const planPreset = ref<{ id?: number } | null>(null);
const controlCuratorId = computed(() => {
  const planId = Number(props.controlPlanId);
  if (!Number.isFinite(planId) || planId < 1) {
    return null;
  }
  if (isPlan.value && Number(planPreset.value?.id) !== planId) {
    return null;
  }
  const doctorId = Number(store.getters.currentDocPk);
  return Number.isFinite(doctorId) && doctorId > 0 ? doctorId : null;
});
const issPk = ref<number | null>(null);
const loaded = ref(false);
const confirmed = ref(false);
const approvalJournalCopy = ref(false);
const formLocked = computed(() => confirmed.value || approvalJournalCopy.value);
const isHidden = ref(false);
const canHide = ref(false);
const canReset = ref(false);
const hasPrintTemplate = ref(false);
const inFavorite = ref(false);
const caseBlock = ref<{ id: number; createdAt: string; creator: string } | null>(null);
const caseTopic = ref('');
const savedCaseTopic = ref('');
const caseAccess = ref('[]');
const canEditCaseAccess = ref(false);
const caseComment = ref('');
const savedCaseComment = ref('');
const caseClosedAt = ref('');
const caseClosedBy = ref('');
const canEditCase = ref(false);
const canEditCaseTopic = ref(false);
const canCloseCase = ref(false);
const caseInFavorite = ref(false);
const selectedCaseIds = ref<number[]>([]);
const availableCases = ref<{ id: number; label: string }[]>([]);
const selectedBlockIds = ref<number[]>([]);
const availableBlocks = ref<{ id: number; label: string }[]>([]);
const canChangeBlock = ref(true);
const approvers = ref('[]');
const parallelApprovers = ref('[]');
const parallelStageOpen = ref(false);
const approvalOrder = ref<'parallel' | 'sequential'>('parallel');
const approvalOrderOpen = ref(false);
const memberCount = (value: string) => {
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed.length : 0;
  } catch {
    return 0;
  }
};
const showParallelStage = computed(() => (
  approvalOrder.value === 'sequential'
  && (parallelStageOpen.value || memberCount(parallelApprovers.value) > 0)
));
const approvalOrderLabel = computed(() => {
  if (approvalOrder.value === 'sequential' && showParallelStage.value) {
    return 'последовательно, затем параллельно';
  }
  return approvalOrder.value === 'sequential' ? 'последовательно' : 'параллельно';
});
const approvalOrderTitle = computed(() => (
  approvalOrder.value === 'sequential' ? 'Последовательно' : 'Параллельно'
));
const canEditApprovers = ref(false);
const approversEditable = computed(() => (
  canEditApprovers.value && !confirmed.value && !approvalJournalCopy.value
));
const showApprove = ref(true);
const approveEcp = ref(false);
const showSign = ref(true);
const signers = ref('[]');
const canEditSigners = ref(false);
const canSign = ref(false);
type SignCertificateRow = {
  thumbprint: string;
  name: string;
  validFrom: string;
  validTo: string;
};
const signPurpose = ref<'sign' | 'approve' | 'creator'>('sign');
const signDocumentId = ref<number | null>(null);
const creatorSigned = ref(false);
const canCreatorSign = ref(false);
const signModalTitle = computed(() => (signPurpose.value === 'approve' ? 'Согласовать ЭЦП' : 'Подписать'));
const signOpen = ref(false);
const signChecked = ref(false);
const signHasPlugin = ref(false);
const signBusy = ref(false);
const signPdf = ref('');
const signCertificates = ref<SignCertificateRow[]>([]);
const selectedThumbprint = ref('');
const selectedCertificate = computed(() => (
  signCertificates.value.find(row => row.thumbprint === selectedThumbprint.value) || null
));
type ApprovalStatusRow = {
  id: number;
  fio: string;
  lane?: string;
  status: string;
  decidedAt?: string;
  comment?: string;
};
const approvalStatuses = ref<ApprovalStatusRow[]>([]);
const anyApproverRejected = computed(() => (
  approvalStatuses.value.some(row => row.status === 'rejected')
));
const allApproversAgreed = computed(() => (
  approvalStatuses.value.length > 0
  && approvalStatuses.value.every(row => row.status === 'approved')
));
const approvalComment = ref('');
let approvalCommentField: HTMLTextAreaElement | null = null;

const bindApprovalComment = (el: unknown) => {
  approvalCommentField = el instanceof HTMLTextAreaElement ? el : null;
};

const fitApprovalComment = (event?: Event) => {
  const target = event?.target;
  const field = target instanceof HTMLTextAreaElement ? target : approvalCommentField;
  if (!field) {
    return;
  }
  approvalCommentField = field;
  field.style.height = 'auto';
  field.style.height = `${field.scrollHeight}px`;
};

watch(approvalComment, () => {
  nextTick(fitApprovalComment);
});
const currentDocPk = computed(() => Number(store.getters.currentDocPk) || 0);
const approvalButtonLabel = computed(() => {
  if (approvalComment.value.trim()) {
    return 'Не согласен';
  }
  return approveEcp.value ? 'Согласовать ЭЦП' : 'Согласен';
});
const canDecideRow = (row: ApprovalStatusRow) => (
  row.id === currentDocPk.value && row.status === 'waiting'
);
const canCancelRow = (row: ApprovalStatusRow) => (
  row.id === currentDocPk.value && (row.status === 'approved' || row.status === 'rejected')
);
const hasOwnApprovalCancel = computed(() => approvalStatuses.value.some(row => canCancelRow(row)));
type SignStatusRow = {
  id: number;
  fio: string;
  status: string;
  signedAt: string;
};
const signStatuses = computed<SignStatusRow[]>(() => {
  let rows: { id?: number; fio?: string; signedAt?: string }[] = [];
  try {
    const parsed = JSON.parse(signers.value);
    if (Array.isArray(parsed)) {
      rows = parsed;
    }
  } catch {
    rows = [];
  }
  return rows.map(row => ({
    id: Number(row?.id) || 0,
    fio: row?.fio || '',
    status: (row?.signedAt || '').trim() ? 'approved' : 'waiting',
    signedAt: (row?.signedAt || '').trim(),
  }));
});
const allSignersSigned = computed(() => (
  signStatuses.value.length > 0 && signStatuses.value.every(row => row.status === 'approved')
));
const signStatusText = (status: string) => (
  status === 'approved' ? 'Подписано' : 'Ожидает'
);
const approvalStatusText = (status: string) => {
  if (status === 'approved') {
    return 'Согласовано';
  }
  if (status === 'rejected') {
    return 'Не согласовано';
  }
  if (status === 'queued') {
    return 'В очереди';
  }
  return 'Ожидает';
};
const sentLines = (source: string) => {
  let rows: { whoCreate?: string; createAtApprove?: string }[] = [];
  try {
    const parsed = JSON.parse(source);
    if (Array.isArray(parsed)) {
      rows = parsed;
    }
  } catch {
    rows = [];
  }
  const seen = new Set<string>();
  const lines: string[] = [];
  rows.forEach((row) => {
    const who = (row?.whoCreate || '').trim();
    const at = (row?.createAtApprove || '').trim();
    if (!who && !at) {
      return;
    }
    const line = [who, at].filter(Boolean).join(', ');
    if (seen.has(line)) {
      return;
    }
    seen.add(line);
    lines.push(line);
  });
  return lines;
};
const approvalSentLines = computed(() => sentLines(approvers.value));
const parallelSentLines = computed(() => sentLines(parallelApprovers.value));
const approvalMixed = computed(() => (
  approvalStatuses.value.some(row => row.lane === 'sequential')
  && approvalStatuses.value.some(row => row.lane === 'parallel')
));
const approvalLaneText = (lane?: string) => (
  lane === 'sequential' ? 'очередь' : 'параллельно'
);
const approvalPerson = (row: ApprovalStatusRow) => (
  approvalMixed.value && row.lane ? `${row.fio}, ${approvalLaneText(row.lane)}` : row.fio
);
const whoConfirmed = ref('');
type DocumentLinkRow = { id: number; title: string };
const parentDocument = ref<DocumentLinkRow | null>(null);
const linkedDocuments = ref<DocumentLinkRow[]>([]);
type DocumentLinkNode = {
  id: number;
  title: string;
  current?: boolean;
  children?: DocumentLinkNode[];
};
type DocumentLinkMapRow = {
  id: number;
  title: string;
  current: boolean;
  depth: number;
};
const linkMapOpen = ref(false);
const linkMapRows = ref<DocumentLinkMapRow[]>([]);
let linkMapToken = 0;
const hasDocumentLinks = computed(() => Boolean(parentDocument.value) || linkedDocuments.value.length > 0);
const patient = {};

type CaseDocumentRow = {
  id: number;
  topic: string;
  typeTitle: string;
  createdAt: string;
  creator: string;
  expanded: boolean;
  loading: boolean;
  loaded: boolean;
  research: any;
  testId: number | null;
  issPk: number | null;
  confirmed: boolean;
  approvalJournalCopy: boolean;
  isHidden: boolean;
  canHide: boolean;
  canReset: boolean;
  hasPrintTemplate: boolean;
  canCreatorSign: boolean;
  creatorSigned: boolean;
  whoConfirmed: string;
  authorLine: string;
  caseIds: number[];
  availableCases: { id: number; label: string }[];
};

const caseDocuments = ref<CaseDocumentRow[]>([]);

const caseListMode = computed(() => Boolean((props.showCaseDocuments || props.caseId) && caseBlock.value));

const printHref = (id: number, format: 'docx' | 'pdf') => (
  `${window.location.origin}/api/document-manager/documents/print?id=${id}&format=${format}`
);

const caseDocumentHref = (id: number) => {
  const url = new URL(window.location.href);
  url.searchParams.set('document', String(id));
  url.searchParams.set('resetFilters', '1');
  return url.toString();
};

const caseDocumentLine = (row: { id: number; topic: string; typeTitle: string; createdAt: string; creator: string }) => (
  [String(row.id), row.topic, row.typeTitle, row.createdAt, row.creator].map(part => (part || '').trim() || '—').join(', ')
);

const blankDocumentBody = () => ({
  expanded: false,
  loading: false,
  loaded: false,
  research: null,
  testId: null as number | null,
  issPk: null as number | null,
  confirmed: false,
  approvalJournalCopy: false,
  isHidden: false,
  canHide: false,
  canReset: false,
  hasPrintTemplate: false,
  canCreatorSign: false,
  creatorSigned: false,
  whoConfirmed: '',
  authorLine: '',
  caseIds: [],
  availableCases: [],
});

const idList = (value: unknown): number[] => {
  let raw: unknown[] = [];
  if (Array.isArray(value)) {
    raw = value;
  } else if (value) {
    raw = [value];
  }
  const ids: number[] = [];
  const seen = new Set<number>();
  raw.forEach(item => {
    const id = Number(item);
    if (Number.isFinite(id) && id > 0 && !seen.has(id)) {
      seen.add(id);
      ids.push(id);
    }
  });
  return ids;
};

const sameIds = (left: number[], right: number[]) => {
  if (left.length !== right.length) {
    return false;
  }
  const have = new Set(right);
  return left.every(id => have.has(id));
};

const documentById = (id: number) => caseDocuments.value.find(item => item.id === id);

const patchDocument = (id: number, patch: Partial<CaseDocumentRow>) => {
  caseDocuments.value = caseDocuments.value.map(item => (
    item.id === id ? { ...item, ...patch } : item
  ));
};

const loadDocumentBody = async (id: number) => {
  const current = documentById(id);
  if (!current || current.loaded || current.loading) {
    return;
  }
  patchDocument(id, { loading: true });
  try {
    const result = await api('document-manager/documents/details', { id });
    if (!result?.ok) {
      patchDocument(id, { expanded: false, loading: false });
      root.$emit('msg', 'error', result?.message || 'Ошибка загрузки');
      return;
    }
    patchDocument(id, {
      research: result.research || null,
      testId: result.testId || null,
      issPk: result.issPk || null,
      confirmed: Boolean(result.confirmed),
      approvalJournalCopy: Boolean(result.approvalJournalCopy),
      isHidden: Boolean(result.isHidden),
      canHide: Boolean(result.canHide),
      canReset: Boolean(result.canReset),
      hasPrintTemplate: Boolean(result.hasPrintTemplate),
      canCreatorSign: Boolean(result.canCreatorSign),
      creatorSigned: Boolean(result.creatorSigned),
      whoConfirmed: result.whoConfirmed || '',
      authorLine: result.authorLine || '',
      caseIds: idList(result.caseIds),
      availableCases: result.availableCases || [],
      loaded: true,
      loading: false,
    });
    if (result.reviewedNow) {
      emit('reviewed');
    }
  } catch (error) {
    patchDocument(id, { expanded: false, loading: false });
    throw error;
  }
};

const toggleDocumentBody = (id: number) => {
  const current = documentById(id);
  if (!current) {
    return;
  }
  const expanded = !current.expanded;
  patchDocument(id, { expanded });
  if (expanded) {
    loadDocumentBody(id);
  }
};

const expandAllDocuments = () => {
  const ids = caseDocuments.value.map(item => item.id);
  caseDocuments.value = caseDocuments.value.map(item => ({ ...item, expanded: true }));
  ids.forEach(id => {
    loadDocumentBody(id);
  });
};

const collapseAllDocuments = () => {
  caseDocuments.value = caseDocuments.value.map(item => ({ ...item, expanded: false }));
};

const visibilityStateFor = (formResearch) => {
  const groups = {};
  const fields = {};
  const igroups = formResearch?.groups || [];
  for (const group of igroups) {
    if (!vGroup(group, igroups, patient)) {
      groups[group.pk] = false;
    } else {
      groups[group.pk] = true;
      for (const field of group.fields || []) {
        fields[field.pk] = vField(group, igroups, field.visibility, patient);
      }
    }
  }
  return { groups, fields };
};

const visibilityState = () => visibilityStateFor(research.value);

const applyFilesByField = (filesByField, formResearch = research.value) => {
  if (!filesByField || !formResearch?.groups) {
    return;
  }
  for (const group of formResearch.groups) {
    for (const field of group.fields || []) {
      if (field.field_type === 42 && filesByField[field.pk]) {
        field.files = filesByField[field.pk];
      }
    }
  }
};

const savePayload = (withConfirm: boolean) => ({
  data: {
    pk: issPk.value,
    research: research.value,
  },
  with_confirm: withConfirm,
  visibility_state: visibilityState(),
  ...(caseBlock.value ? { caseTopic: caseTopic.value } : {}),
});

const saveRequest = async (payload) => {
  const { jsonPayload, formData } = buildParaclinicResultFormData(payload);
  if (formData) {
    return api('document-manager/documents/save', null, null, jsonPayload, formData);
  }
  return api('document-manager/documents/save', payload);
};

const saveWithDuplicateCheck = async (payload) => {
  await store.dispatch(actions.INC_LOADING);
  let result;
  try {
    result = await saveRequest(payload);
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
  if (!result?.duplicatePlan) {
    return result;
  }
  try {
    await root.$dialog.confirm(result.message || 'Уверены, что хотите повторно сохранить?');
  } catch (e) {
    return null;
  }
  await store.dispatch(actions.INC_LOADING);
  try {
    return await saveRequest({ ...payload, confirmDuplicate: true });
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};

const fillCase = (caseData) => {
  if (!caseData) {
    return;
  }
  caseBlock.value = {
    id: caseData.id,
    createdAt: caseData.createdAt || '',
    creator: caseData.creator || '',
  };
  caseTopic.value = caseData.topic || '';
  savedCaseTopic.value = caseTopic.value;
  caseAccess.value = JSON.stringify(caseData.access || []);
  canEditCaseAccess.value = Boolean(caseData.canEditAccess);
  caseComment.value = caseData.comment || '';
  savedCaseComment.value = caseComment.value;
  caseClosedAt.value = caseData.closedAt || '';
  caseClosedBy.value = caseData.closedBy || '';
  canEditCase.value = Boolean(caseData.canEdit);
  canEditCaseTopic.value = Boolean(caseData.canEditTopic);
  canCloseCase.value = Boolean(caseData.canClose);
  caseInFavorite.value = Boolean(caseData.isFavorite);
  caseDocuments.value = (caseData.documents || []).map(row => ({
    id: row.id,
    topic: row.topic || '',
    typeTitle: row.typeTitle || '',
    createdAt: row.createdAt || '',
    creator: row.creator || '',
    ...blankDocumentBody(),
  }));
};

const casePayload = (extra: Record<string, unknown> = {}) => (
  props.caseId && !props.documentId
    ? { caseId: props.caseId, ...extra }
    : { id: props.documentId, ...extra }
);

const onTestSaved = (id: number | null, payload?: { confirmed?: boolean; whoConfirmed?: string }) => {
  if (!id || !payload) {
    return;
  }
  if (id === props.documentId) {
    confirmed.value = Boolean(payload.confirmed);
    whoConfirmed.value = payload.whoConfirmed || '';
  }
  patchDocument(id, {
    confirmed: Boolean(payload.confirmed),
    whoConfirmed: payload.whoConfirmed || '',
  });
};

const onPlanSaved = async () => {
  if (!props.documentId) {
    return;
  }
  const result = await api('document-manager/documents/details', { id: props.documentId });
  if (!result?.ok) {
    return;
  }
  confirmed.value = Boolean(result.confirmed);
  whoConfirmed.value = result.whoConfirmed || '';
  canReset.value = Boolean(result.canReset);
  isPlan.value = Boolean(result.isPlan);
  planPreset.value = result.plan || null;
};

const scrollToForm = async () => {
  if (!props.focusForm) {
    return;
  }
  await nextTick();
  const rootEl = contentEl.value;
  if (!rootEl) {
    return;
  }
  const target = rootEl.querySelector('[data-document-form]');
  if (!(target instanceof HTMLElement)) {
    rootEl.scrollTop = 0;
    return;
  }
  const delta = target.getBoundingClientRect().top - rootEl.getBoundingClientRect().top;
  rootEl.scrollTop += delta;
};

const linkRow = (value: unknown): DocumentLinkRow | null => {
  if (!value || typeof value !== 'object') {
    return null;
  }
  const row = value as { id?: unknown; title?: unknown };
  const id = Number(row.id);
  if (!Number.isFinite(id) || id <= 0) {
    return null;
  }
  return { id, title: String(row.title || id) };
};

const linkRows = (value: unknown): DocumentLinkRow[] => {
  if (!Array.isArray(value)) {
    return [];
  }
  return value.map(item => linkRow(item)).filter((item): item is DocumentLinkRow => Boolean(item));
};

const flattenLinkNode = (node: DocumentLinkNode, depth: number, out: DocumentLinkMapRow[]) => {
  const id = Number(node.id);
  if (!Number.isFinite(id) || id <= 0) {
    return;
  }
  out.push({
    id,
    title: String(node.title || id),
    current: Boolean(node.current),
    depth,
  });
  (node.children || []).forEach(child => flattenLinkNode(child, depth + 1, out));
};

const closeLinkMap = () => {
  linkMapToken += 1;
  linkMapOpen.value = false;
  linkMapRows.value = [];
};

const openLinkMap = async () => {
  const id = props.documentId;
  if (!id) {
    return;
  }
  const token = linkMapToken + 1;
  linkMapToken = token;
  linkMapOpen.value = true;
  linkMapRows.value = [];
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/documents/links', { id });
    if (token !== linkMapToken) {
      return;
    }
    if (result?.ok && result.root) {
      const rows: DocumentLinkMapRow[] = [];
      flattenLinkNode(result.root, 0, rows);
      linkMapRows.value = rows;
      return;
    }
    closeLinkMap();
    root.$emit('msg', 'error', result?.message || 'Связи не найдены');
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};

const closeSign = () => {
  signOpen.value = false;
  signPurpose.value = 'sign';
  signDocumentId.value = null;
  signChecked.value = false;
  signHasPlugin.value = false;
  signPdf.value = '';
  signCertificates.value = [];
  selectedThumbprint.value = '';
};

const load = async () => {
  closeSign();
  title.value = '';
  research.value = null;
  isPlan.value = false;
  testId.value = null;
  planPreset.value = null;
  issPk.value = null;
  loaded.value = false;
  confirmed.value = false;
  approvalJournalCopy.value = false;
  isHidden.value = false;
  canHide.value = false;
  canReset.value = false;
  hasPrintTemplate.value = false;
  inFavorite.value = false;
  caseBlock.value = null;
  caseTopic.value = '';
  savedCaseTopic.value = '';
  caseAccess.value = '[]';
  canEditCaseAccess.value = false;
  caseComment.value = '';
  savedCaseComment.value = '';
  caseClosedAt.value = '';
  caseClosedBy.value = '';
  canEditCase.value = false;
  canEditCaseTopic.value = false;
  canCloseCase.value = false;
  caseInFavorite.value = false;
  selectedCaseIds.value = [];
  availableCases.value = [];
  selectedBlockIds.value = [];
  availableBlocks.value = [];
  canChangeBlock.value = true;
  approvers.value = '[]';
  parallelApprovers.value = '[]';
  parallelStageOpen.value = false;
  approvalOrder.value = 'parallel';
  canEditApprovers.value = false;
  showApprove.value = true;
  approveEcp.value = false;
  showSign.value = true;
  creatorSigned.value = false;
  canCreatorSign.value = false;
  signers.value = '[]';
  canEditSigners.value = false;
  canSign.value = false;
  approvalStatuses.value = [];
  approvalComment.value = '';
  caseDocuments.value = [];
  whoConfirmed.value = '';
  authorLine.value = '';
  registrationNumber.value = '';
  parentDocument.value = null;
  linkedDocuments.value = [];
  closeLinkMap();
  if (props.caseId && !props.documentId) {
    await store.dispatch(actions.INC_LOADING);
    try {
      const result = await api('document-manager/cases/details', { id: props.caseId });
      if (result?.ok) {
        fillCase(result);
      } else {
        root.$emit('msg', 'error', result?.message || 'Дело не найдено');
      }
    } finally {
      loaded.value = true;
      await store.dispatch(actions.DEC_LOADING);
    }
    await scrollToForm();
    return;
  }
  if (!props.documentId) {
    return;
  }
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/documents/details', { id: props.documentId });
    if (result?.ok) {
      title.value = result.title || '';
      research.value = result.research || null;
      isPlan.value = Boolean(result.isPlan);
      testId.value = result.testId || null;
      planPreset.value = result.plan || null;
      issPk.value = result.issPk || null;
      confirmed.value = Boolean(result.confirmed);
      approvalJournalCopy.value = Boolean(result.approvalJournalCopy);
      isHidden.value = Boolean(result.isHidden);
      canHide.value = Boolean(result.canHide);
      canReset.value = Boolean(result.canReset);
      hasPrintTemplate.value = Boolean(result.hasPrintTemplate);
      inFavorite.value = Boolean(result.isFavorite);
      selectedCaseIds.value = idList(result.caseIds);
      if (selectedCaseIds.value.length === 1) {
        fillCase(result.case);
      }
      availableCases.value = result.availableCases || [];
      selectedBlockIds.value = idList(result.blockIds);
      availableBlocks.value = result.availableBlocks || [];
      canChangeBlock.value = result.canChangeBlock !== false;
      approvers.value = JSON.stringify(result.approvers || []);
      parallelApprovers.value = JSON.stringify(result.parallelApprovers || []);
      parallelStageOpen.value = memberCount(parallelApprovers.value) > 0;
      approvalOrder.value = result.approvalOrder === 'sequential' ? 'sequential' : 'parallel';
      canEditApprovers.value = Boolean(result.canEditApprovers);
      showApprove.value = result.showApprove !== false;
      approveEcp.value = Boolean(result.approveEcp);
      showSign.value = result.showSign !== false;
      creatorSigned.value = Boolean(result.creatorSigned);
      canCreatorSign.value = Boolean(result.canCreatorSign);
      signers.value = JSON.stringify(result.signers || []);
      canEditSigners.value = Boolean(result.canEditSigners);
      canSign.value = Boolean(result.canSign);
      approvalStatuses.value = result.approvalStatuses || [];
      whoConfirmed.value = result.whoConfirmed || '';
      authorLine.value = result.authorLine || '';
      registrationNumber.value = result.registrationNumber || '';
      parentDocument.value = linkRow(result.parentDocument);
      linkedDocuments.value = linkRows(result.linkedDocuments);
      if (result.reviewedNow) {
        emit('reviewed');
      }
      emit('opened');
    } else {
      root.$emit('msg', 'error', result?.message || 'Ошибка загрузки');
    }
  } finally {
    loaded.value = true;
    await store.dispatch(actions.DEC_LOADING);
  }
  await scrollToForm();
};

const saveCaseTopic = async () => {
  const anchored = Boolean(props.documentId || props.caseId);
  if (!canEditCaseTopic.value || !anchored || !caseBlock.value || caseTopic.value === savedCaseTopic.value) {
    return;
  }
  const topic = caseTopic.value.trim();
  if (!topic) {
    caseTopic.value = savedCaseTopic.value;
    root.$emit('msg', 'error', 'Укажите тему дела');
    return;
  }
  const result = await api('document-manager/cases/topic', casePayload({ topic }));
  if (result?.ok) {
    caseTopic.value = result.topic ?? topic;
    savedCaseTopic.value = caseTopic.value;
    root.$emit('msg', 'ok', 'Тема сохранена');
    emit('visibility-change');
  } else {
    caseTopic.value = savedCaseTopic.value;
    root.$emit('msg', 'error', result?.message || 'Не удалось сохранить тему');
  }
};

const saveCaseComment = async () => {
  const anchored = Boolean(props.documentId || props.caseId);
  if (!canEditCase.value || !anchored || !caseBlock.value || caseComment.value === savedCaseComment.value) {
    return;
  }
  const result = await api('document-manager/cases/comment', casePayload({ comment: caseComment.value }));
  if (result?.ok) {
    savedCaseComment.value = result.comment ?? caseComment.value;
    root.$emit('msg', 'ok', 'Комментарий сохранён');
  } else {
    root.$emit('msg', 'error', result?.message || 'Не удалось сохранить комментарий');
  }
};

const closeCase = async () => {
  const anchored = Boolean(props.documentId || props.caseId);
  if (!canCloseCase.value || !anchored || !caseBlock.value) {
    return;
  }
  const result = await api('document-manager/cases/close', casePayload());
  if (result?.ok) {
    caseClosedAt.value = result.closedAt || '';
    caseClosedBy.value = result.closedBy || '';
    canCloseCase.value = false;
    canEditCaseTopic.value = false;
    caseInFavorite.value = false;
    root.$emit('msg', 'ok', 'Дело закрыто');
  } else {
    root.$emit('msg', 'error', result?.message || 'Не удалось закрыть дело');
  }
};

const clearCaseCard = () => {
  caseBlock.value = null;
  caseTopic.value = '';
  savedCaseTopic.value = '';
  caseComment.value = '';
  savedCaseComment.value = '';
  caseClosedAt.value = '';
  caseClosedBy.value = '';
  canEditCase.value = false;
  canEditCaseTopic.value = false;
  canCloseCase.value = false;
  caseInFavorite.value = false;
  canEditCaseAccess.value = false;
  caseAccess.value = '[]';
};

const applyCaseCard = (caseData) => {
  if (!caseData) {
    clearCaseCard();
    return;
  }
  caseBlock.value = {
    id: caseData.id,
    createdAt: caseData.createdAt || '',
    creator: caseData.creator || '',
  };
  caseTopic.value = caseData.topic || '';
  savedCaseTopic.value = caseTopic.value;
  caseAccess.value = JSON.stringify(caseData.access || []);
  canEditCaseAccess.value = Boolean(caseData.canEditAccess);
  caseComment.value = caseData.comment || '';
  savedCaseComment.value = caseComment.value;
  caseClosedAt.value = caseData.closedAt || '';
  caseClosedBy.value = caseData.closedBy || '';
  canEditCase.value = Boolean(caseData.canEdit);
  canEditCaseTopic.value = Boolean(caseData.canEditTopic);
  canCloseCase.value = Boolean(caseData.canClose);
  caseInFavorite.value = Boolean(caseData.isFavorite);
};

const assignDocumentCases = async (documentId: number, caseIds: number[]) => {
  const result = await api('document-manager/documents/case', { id: documentId, caseIds });
  if (!result?.ok) {
    root.$emit('msg', 'error', result?.message || 'Не удалось изменить дело');
    return null;
  }
  root.$emit('msg', 'ok', caseIds.length ? 'Документ добавлен в дело' : 'Документ убран из дела');
  return result;
};

const assignDocumentBlocks = async (documentId: number, blockIds: number[]) => {
  const result = await api('document-manager/documents/block', { id: documentId, blockIds });
  if (!result?.ok) {
    root.$emit('msg', 'error', result?.message || 'Не удалось изменить блок');
    return null;
  }
  root.$emit('msg', 'ok', blockIds.length ? 'Документ добавлен в блок' : 'Документ убран из блока');
  return result;
};

const onMainBlocks = async (value: unknown) => {
  const next = idList(value);
  if (!props.documentId || !canChangeBlock.value || sameIds(next, selectedBlockIds.value)) {
    return;
  }
  const previous = selectedBlockIds.value;
  selectedBlockIds.value = next;
  const result = await assignDocumentBlocks(props.documentId, next);
  if (!result) {
    selectedBlockIds.value = previous;
    return;
  }
  selectedBlockIds.value = idList(result.blockIds);
};

const keepSelectedCases = (previous: number[], next: number[]) => {
  const removed = previous.some(id => !next.includes(id));
  const added = next.filter(id => !previous.includes(id));
  if (removed && !added.length) {
    root.$emit('msg', 'error', 'Нельзя убрать документ из дела');
    return null;
  }
  if (!removed) {
    return next;
  }
  return [...previous, ...added];
};

const onMainCases = async (value: unknown) => {
  const next = idList(value);
  if (!props.documentId || sameIds(next, selectedCaseIds.value)) {
    return;
  }
  const previous = selectedCaseIds.value;
  const kept = keepSelectedCases(previous, next);
  if (!kept) {
    selectedCaseIds.value = [...previous];
    return;
  }
  selectedCaseIds.value = kept;
  const result = await assignDocumentCases(props.documentId, kept);
  if (!result) {
    selectedCaseIds.value = [...previous];
    return;
  }
  selectedCaseIds.value = idList(result.caseIds);
  if (selectedCaseIds.value.length === 1 && result.case) {
    applyCaseCard(result.case);
    return;
  }
  clearCaseCard();
};

const onRowCases = async (id: number, value: unknown) => {
  const current = documentById(id);
  if (!current) {
    return;
  }
  const next = idList(value);
  if (sameIds(next, current.caseIds)) {
    return;
  }
  const previous = current.caseIds;
  const kept = keepSelectedCases(previous, next);
  if (!kept) {
    patchDocument(id, { caseIds: [...previous] });
    return;
  }
  patchDocument(id, { caseIds: kept });
  const result = await assignDocumentCases(id, kept);
  if (!result) {
    patchDocument(id, { caseIds: [...previous] });
    return;
  }
  patchDocument(id, { caseIds: idList(result.caseIds) });
};

const onFavoritesChanged = (payload?: { id?: number; caseId?: number; favorite?: boolean; case?: boolean }) => {
  if (!payload) {
    return;
  }
  if (payload.case && Number(payload.caseId) === Number(caseBlock.value?.id)) {
    caseInFavorite.value = Boolean(payload.favorite);
    return;
  }
  if (Number(payload.id) !== Number(props.documentId)) {
    return;
  }
  if (payload.case) {
    caseInFavorite.value = Boolean(payload.favorite);
    return;
  }
  inFavorite.value = Boolean(payload.favorite);
};

const toggleCaseFavorite = async () => {
  if (!caseBlock.value) {
    return;
  }
  const payload = props.documentId
    ? { id: props.documentId, case: true }
    : { caseId: caseBlock.value.id };
  const result = await api('document-manager/record-favorites/toggle', payload);
  if (result?.ok) {
    caseInFavorite.value = Boolean(result.favorite);
    root.$emit('dou-favorites-changed', {
      id: props.documentId,
      caseId: caseBlock.value.id,
      favorite: result.favorite,
      case: true,
    });
  } else {
    root.$emit('msg', 'error', result?.message || 'Не удалось изменить избранное');
  }
};

const toggleRecordFavorite = async () => {
  if (!props.documentId) {
    return;
  }
  const result = await api('document-manager/record-favorites/toggle', { id: props.documentId });
  if (result?.ok) {
    inFavorite.value = Boolean(result.favorite);
    root.$emit('dou-favorites-changed', { id: props.documentId, favorite: result.favorite });
  } else {
    root.$emit('msg', 'error', result?.message || 'Не удалось изменить избранное');
  }
};

const closeApprovalOrder = () => {
  approvalOrderOpen.value = false;
};

onMounted(() => {
  root.$on('dou-favorites-changed', onFavoritesChanged);
  document.addEventListener('click', closeApprovalOrder);
});

onUnmounted(() => {
  root.$off('dou-favorites-changed', onFavoritesChanged);
  document.removeEventListener('click', closeApprovalOrder);
});

type ApproveCertificate = {
  subjectName?: string;
  validFrom?: string;
  validTo?: string;
} | null;

const submitApprove = async (
  comment: string,
  signature?: string,
  thumbprint?: string,
  certificate?: ApproveCertificate,
) => {
  if (!props.documentId) {
    return false;
  }
  const result = await api('document-manager/documents/approve', {
    id: props.documentId,
    comment,
    sign: signature || '',
    certThumbprint: thumbprint || '',
    certDetails: certificate ? {
      subjectName: certificate.subjectName,
      validFrom: certificate.validFrom,
      validTo: certificate.validTo,
    } : null,
  });
  if (result?.ok) {
    approvalStatuses.value = result.approvalStatuses || [];
    approvalComment.value = '';
    root.$emit('msg', 'ok', comment ? 'Не согласовано' : 'Согласовано');
    emit('approved');
    return true;
  }
  root.$emit('msg', 'error', result?.message || 'Не удалось согласовать');
  return false;
};

const cancelApproval = async (row: ApprovalStatusRow) => {
  if (!props.documentId || !canCancelRow(row)) {
    return;
  }
  const result = await api('document-manager/documents/approve-cancel', {
    id: props.documentId,
    employeeId: row.id,
  });
  if (result?.ok) {
    approvalStatuses.value = result.approvalStatuses || [];
    root.$emit('msg', 'ok', 'Согласование отменено');
    emit('approved');
  } else {
    root.$emit('msg', 'error', result?.message || 'Не удалось отменить согласование');
  }
};

const onSigners = async (value: string) => {
  if (!props.documentId || !canEditSigners.value || value === signers.value) {
    return;
  }
  const previous = signers.value;
  signers.value = value;
  let members = [];
  try {
    members = JSON.parse(value);
  } catch {
    members = [];
  }
  const result = await api('document-manager/documents/signers', { id: props.documentId, members });
  if (result?.ok) {
    signers.value = JSON.stringify(result.signers || members);
    canSign.value = Boolean(result.canSign);
    root.$emit('msg', 'ok', 'Список на подпись сохранён');
  } else {
    signers.value = previous;
    root.$emit('msg', 'error', result?.message || 'Не удалось сохранить список на подпись');
  }
};

const loadSignCertificates = async () => {
  signChecked.value = false;
  signHasPlugin.value = false;
  signCertificates.value = [];
  selectedThumbprint.value = '';
  try {
    await getSystemInfo();
    signHasPlugin.value = true;
    const certificates = await getUserCertificates();
    signCertificates.value = certificates.map(certificate => ({
      thumbprint: certificate.thumbprint,
      name: convertSubjectNameToTitle(null, certificate.subjectName) || certificate.thumbprint,
      validFrom: moment(certificate.validFrom).format('DD.MM.YYYY HH:mm'),
      validTo: moment(certificate.validTo).format('DD.MM.YYYY HH:mm'),
    }));
    if (signCertificates.value.length) {
      selectedThumbprint.value = signCertificates.value[0].thumbprint;
    }
  } catch (error) {
    if (error) {
      signHasPlugin.value = false;
    }
  } finally {
    signChecked.value = true;
  }
};

const openSignDialog = async (endpoint: string, documentId?: number | null) => {
  const id = documentId || signDocumentId.value || props.documentId;
  if (!id || signBusy.value) {
    return;
  }
  signDocumentId.value = id;
  signBusy.value = true;
  try {
    const result = await api(endpoint, { id });
    if (!result?.ok || !result.pdf) {
      root.$emit('msg', 'error', result?.message || 'Не удалось подготовить документ');
      return;
    }
    signPdf.value = result.pdf;
    signOpen.value = true;
    await loadSignCertificates();
  } finally {
    signBusy.value = false;
  }
};

const openSign = async () => {
  if (!canSign.value) {
    return;
  }
  signPurpose.value = 'sign';
  await openSignDialog('document-manager/documents/sign-file');
};

const openApproveSign = async () => {
  signPurpose.value = 'approve';
  await openSignDialog('document-manager/documents/approve-file');
};

const openCreatorSign = async (documentId?: number | null) => {
  const id = documentId || props.documentId;
  if (!id) {
    return;
  }
  signPurpose.value = 'creator';
  await openSignDialog('document-manager/documents/creator-sign-file', id);
};

const approveMine = async () => {
  if (!props.documentId) {
    return;
  }
  const comment = approvalComment.value.trim();
  if (approveEcp.value && !comment) {
    await openApproveSign();
    return;
  }
  await submitApprove(comment);
};

const confirmSign = async () => {
  const documentId = signDocumentId.value || props.documentId;
  if (!documentId || !signPdf.value || !selectedThumbprint.value || signBusy.value) {
    return;
  }
  signBusy.value = true;
  try {
    const binary = Uint8Array.from(atob(signPdf.value), char => char.charCodeAt(0));
    const hashed = await createHash(binary);
    const signature = await createDetachedSignature(selectedThumbprint.value, hashed);
    let certificate = null;
    try {
      certificate = await getCertificate(selectedThumbprint.value);
    } catch (error) {
      if (error) {
        certificate = null;
      }
    }
    const certDetails = certificate ? {
      subjectName: certificate.subjectName,
      validFrom: certificate.validFrom,
      validTo: certificate.validTo,
    } : null;
    if (signPurpose.value === 'approve') {
      const approved = await submitApprove('', signature, selectedThumbprint.value, certDetails);
      if (approved) {
        closeSign();
      }
      return;
    }
    if (signPurpose.value === 'creator') {
      const creatorResult = await api('document-manager/documents/creator-sign', {
        id: documentId,
        sign: signature,
        certThumbprint: selectedThumbprint.value,
        certDetails,
      });
      if (!creatorResult?.ok) {
        root.$emit('msg', 'error', creatorResult?.message || 'Не удалось подписать');
        return;
      }
      if (documentId === props.documentId) {
        creatorSigned.value = true;
        canCreatorSign.value = false;
      }
      if (caseListMode.value) {
        patchDocument(documentId, { creatorSigned: true, canCreatorSign: false });
      }
      closeSign();
      root.$emit('msg', 'ok', 'Подписано');
      emit('signed');
      return;
    }
    const result = await api('document-manager/documents/sign', {
      id: documentId,
      sign: signature,
      certThumbprint: selectedThumbprint.value,
      certDetails,
    });
    if (!result?.ok) {
      root.$emit('msg', 'error', result?.message || 'Не удалось подписать');
      return;
    }
    signers.value = JSON.stringify(result.signers || []);
    canSign.value = false;
    closeSign();
    root.$emit('msg', 'ok', 'Подписано');
    emit('signed');
  } catch (error) {
    if (error) {
      root.$emit('msg', 'error', 'Не удалось подписать');
    }
  } finally {
    signBusy.value = false;
  }
};

const parseApproverMembers = (value: string) => {
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
};

const memberIds = (rows: { id?: number }[]) => (
  rows.map(row => Number(row?.id)).filter(id => id > 0)
);

const saveApprovers = async (
  members: { id?: number }[],
  order: 'parallel' | 'sequential',
  parallelMembers: { id?: number }[],
  savedMessage: string,
) => {
  const parallel = order === 'sequential' ? parallelMembers : [];
  const primaryIds = new Set(memberIds(members));
  if (parallel.some(row => primaryIds.has(Number(row?.id)))) {
    root.$emit('msg', 'error', 'Сотрудник уже есть в другом списке');
    return false;
  }
  const result = await api('document-manager/documents/approvers', {
    id: props.documentId,
    members,
    approvalOrder: order,
    parallelMembers: parallel,
  });
  if (result?.ok) {
    approvers.value = JSON.stringify(result.approvers || members);
    parallelApprovers.value = JSON.stringify(result.parallelApprovers || parallel);
    approvalOrder.value = result.approvalOrder === 'sequential' ? 'sequential' : 'parallel';
    if (approvalOrder.value !== 'sequential') {
      parallelStageOpen.value = false;
    }
    if (result.approvalStatuses) {
      approvalStatuses.value = result.approvalStatuses;
    }
    root.$emit('msg', 'ok', savedMessage);
    return true;
  }
  root.$emit('msg', 'error', result?.message || 'Не удалось сохранить согласующих');
  return false;
};

const onApprovers = async (value: string) => {
  if (!props.documentId || !approversEditable.value || value === approvers.value) {
    return;
  }
  const previous = approvers.value;
  approvers.value = value;
  const saved = await saveApprovers(
    parseApproverMembers(value),
    approvalOrder.value,
    parseApproverMembers(parallelApprovers.value),
    'Согласующие сохранены',
  );
  if (!saved) {
    approvers.value = previous;
  }
};

const onParallelApprovers = async (value: string) => {
  if (!props.documentId || !approversEditable.value || value === parallelApprovers.value) {
    return;
  }
  const previous = parallelApprovers.value;
  parallelApprovers.value = value;
  const saved = await saveApprovers(
    parseApproverMembers(approvers.value),
    'sequential',
    parseApproverMembers(value),
    'Согласующие сохранены',
  );
  if (!saved) {
    parallelApprovers.value = previous;
  }
};

const addParallelStage = () => {
  parallelStageOpen.value = true;
};

const removeParallelStage = async () => {
  const previous = parallelApprovers.value;
  const wasOpen = parallelStageOpen.value;
  parallelStageOpen.value = false;
  parallelApprovers.value = '[]';
  const saved = await saveApprovers(
    parseApproverMembers(approvers.value),
    'sequential',
    [],
    'Параллельное согласование убрано',
  );
  if (!saved) {
    parallelStageOpen.value = wasOpen;
    parallelApprovers.value = previous;
  }
};

const pickApprovalOrder = async (value: 'parallel' | 'sequential') => {
  approvalOrderOpen.value = false;
  if (!props.documentId || !approversEditable.value || value === approvalOrder.value) {
    return;
  }
  const previous = approvalOrder.value;
  const previousParallel = parallelApprovers.value;
  const wasOpen = parallelStageOpen.value;
  approvalOrder.value = value;
  if (value === 'parallel') {
    parallelStageOpen.value = false;
  }
  const saved = await saveApprovers(
    parseApproverMembers(approvers.value),
    value,
    value === 'sequential' ? parseApproverMembers(previousParallel) : [],
    'Порядок согласования сохранён',
  );
  if (!saved) {
    approvalOrder.value = previous;
    parallelApprovers.value = previousParallel;
    parallelStageOpen.value = wasOpen;
  }
};

const onCaseAccess = async (value: string) => {
  const anchored = Boolean(props.documentId || props.caseId);
  if (!canEditCaseAccess.value || !anchored || value === caseAccess.value) {
    return;
  }
  const previous = caseAccess.value;
  caseAccess.value = value;
  let members = [];
  try {
    members = JSON.parse(value);
  } catch {
    members = [];
  }
  const result = await api('document-manager/cases/access', casePayload({ members }));
  if (result?.ok) {
    caseAccess.value = JSON.stringify(result.access || members);
    root.$emit('msg', 'ok', 'Доступ сохранён');
  } else {
    caseAccess.value = previous;
    root.$emit('msg', 'error', result?.message || 'Не удалось сохранить доступ');
  }
};

const save = async () => {
  if (!props.documentId || !research.value || !issPk.value) {
    return false;
  }
  if (caseBlock.value && !caseTopic.value.trim()) {
    root.$emit('msg', 'error', 'Укажите тему дела');
    return false;
  }
  const result = await saveWithDuplicateCheck(savePayload(false));
  if (!result) {
    return false;
  }
  if (result?.ok) {
    applyFilesByField(result.files_by_field);
    root.$emit('msg', 'ok', 'Сохранено');
    emit('visibility-change');
    return true;
  }
  root.$emit('msg', 'error', result?.message || 'Ошибка сохранения');
  return false;
};

const confirm = async () => {
  if (!props.documentId || !research.value || !issPk.value) {
    return;
  }
  if (caseBlock.value && !caseTopic.value.trim()) {
    root.$emit('msg', 'error', 'Укажите тему дела');
    return;
  }
  const result = await saveWithDuplicateCheck(savePayload(true));
  if (!result) {
    return;
  }
  if (result?.ok) {
    applyFilesByField(result.files_by_field);
    confirmed.value = true;
    whoConfirmed.value = result.whoConfirmed || '';
    root.$emit('msg', 'ok', 'Подтверждено');
    emit('visibility-change');
  } else {
    root.$emit('msg', 'error', result?.message || 'Ошибка подтверждения');
  }
};

const resetConfirm = async () => {
  if (!props.documentId) {
    return;
  }
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/documents/confirm-reset', { id: props.documentId });
    if (result?.ok) {
      root.$emit('msg', 'ok', 'Подтверждение сброшено');
      await load();
    } else {
      root.$emit('msg', 'error', result?.message || 'Ошибка сброса');
    }
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};

const setHidden = async (hidden: boolean) => {
  if (!props.documentId) {
    return;
  }
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/documents/hide', { id: props.documentId, hidden });
    if (result?.ok) {
      isHidden.value = Boolean(result.isHidden);
      root.$emit('msg', 'ok', hidden ? 'Документ скрыт' : 'Документ показан');
      emit('visibility-change');
    } else {
      root.$emit('msg', 'error', result?.message || 'Ошибка');
    }
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};

const saveDocument = async (id: number) => {
  const current = documentById(id);
  if (!current?.research || !current.issPk) {
    return;
  }
  if (caseBlock.value && !caseTopic.value.trim()) {
    root.$emit('msg', 'error', 'Укажите тему дела');
    return;
  }
  const result = await saveWithDuplicateCheck({
    data: { pk: current.issPk, research: current.research },
    with_confirm: false,
    visibility_state: visibilityStateFor(current.research),
    ...(caseBlock.value ? { caseTopic: caseTopic.value } : {}),
  });
  if (!result) {
    return;
  }
  if (result?.ok) {
    applyFilesByField(result.files_by_field, current.research);
    root.$emit('msg', 'ok', 'Сохранено');
    emit('visibility-change');
  } else {
    root.$emit('msg', 'error', result?.message || 'Ошибка сохранения');
  }
};

const confirmDocument = async (id: number) => {
  const current = documentById(id);
  if (!current?.research || !current.issPk) {
    return;
  }
  if (caseBlock.value && !caseTopic.value.trim()) {
    root.$emit('msg', 'error', 'Укажите тему дела');
    return;
  }
  const result = await saveWithDuplicateCheck({
    data: { pk: current.issPk, research: current.research },
    with_confirm: true,
    visibility_state: visibilityStateFor(current.research),
    ...(caseBlock.value ? { caseTopic: caseTopic.value } : {}),
  });
  if (!result) {
    return;
  }
  if (result?.ok) {
    applyFilesByField(result.files_by_field, current.research);
    patchDocument(id, { confirmed: true, whoConfirmed: result.whoConfirmed || '' });
    root.$emit('msg', 'ok', 'Подтверждено');
    emit('visibility-change');
  } else {
    root.$emit('msg', 'error', result?.message || 'Ошибка подтверждения');
  }
};

const resetDocument = async (id: number) => {
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/documents/confirm-reset', { id });
    if (result?.ok) {
      patchDocument(id, { confirmed: false, whoConfirmed: '' });
      root.$emit('msg', 'ok', 'Подтверждение сброшено');
      if (id === props.documentId) {
        await load();
      }
    } else {
      root.$emit('msg', 'error', result?.message || 'Ошибка сброса');
    }
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};

const setDocumentHidden = async (id: number, hidden: boolean) => {
  await store.dispatch(actions.INC_LOADING);
  try {
    const result = await api('document-manager/documents/hide', { id, hidden });
    if (result?.ok) {
      patchDocument(id, { isHidden: Boolean(result.isHidden) });
      root.$emit('msg', 'ok', hidden ? 'Документ скрыт' : 'Документ показан');
      emit('visibility-change');
    } else {
      root.$emit('msg', 'error', result?.message || 'Ошибка');
    }
  } finally {
    await store.dispatch(actions.DEC_LOADING);
  }
};

watch(() => [props.documentId, props.caseId], load, { immediate: true });
</script>

<style scoped lang="scss">
.viewer-root {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  background: #fff;
}

.results-content {
  flex: 1 1 0;
  min-height: 0;
  overflow-y: auto;
}

.research-title {
  position: sticky;
  top: 0;
  display: flex;
  align-items: stretch;
  height: 34px;
  background-color: #ddd;
  text-align: center;
  padding: 0;
  font-weight: bold;
  z-index: 4;
}

.research-left {
  position: relative;
  display: flex;
  align-items: center;
  text-align: left;
  flex: 1;
  min-width: 0;
  overflow: hidden;
  padding-left: 5px;
}

.research-title-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-reg-number {
  flex: 0 0 auto;
  margin-left: 8px;
  white-space: nowrap;
}

.doc-number {
  flex: 0 0 auto;
  margin-right: 6px;
}

.doc-agreed {
  flex: 0 0 auto;
  margin-left: 10px;
  padding: 0 8px;
  height: 23px;
  line-height: 23px;
  background-color: #049372;
  color: #fff;
  font-size: 12px;
  font-weight: bold;
}

.doc-agreed--no {
  background-color: #da4453;
}

.favorite-star {
  flex: 0 0 auto;
  margin-right: 6px;
  padding: 0;
  border: none;
  background: transparent;
  color: #aab2bd;
  cursor: pointer;
  line-height: 1;
}

.favorite-star--on {
  color: #93046d;
}

.research-right {
  display: flex;
  align-items: stretch;
  text-align: right;
  flex: 0 0 auto;
  margin: 0;
  white-space: nowrap;

  .btn {
    height: 34px;
    border-radius: 0;
    padding: 0 10px;
    line-height: 32px;
  }

  .save-doc-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex: 0 0 34px;
    width: 34px;
    padding: 0;
    line-height: 1;
  }
}

.doc-links {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 8px 10px;
}

.link-map-row {
  min-height: 28px;
  padding-top: 4px;
  padding-bottom: 4px;
  line-height: 20px;
}

.link-map-row__current {
  font-weight: 700;
}

.doc-links__row {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px;

  > span:first-child {
    flex: 0 0 auto;
    font-weight: bold;
  }
}

.doc-links__list {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
}

.empty {
  padding: 16px 10px;
  color: #656d78;
}

.case-block {
  margin: 8px 10px;
  padding: 8px 10px;
  border: 1px solid #ccd1d9;
  background: #f5f7fa;
}

.case-block__label {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
  font-weight: bold;
}

.case-block__topic {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 6px;

  span {
    flex: 0 0 auto;
    padding-top: 4px;
  }

  input,
  textarea {
    flex: 1;
    min-width: 0;
    padding: 2px 6px;
    border: 1px solid #ccd1d9;
    background: #fff;
  }

  input {
    height: 28px;
  }
}

.case-block__close-row {
  display: flex;
  justify-content: flex-end;
  margin: 6px 0;

  button {
    height: 34px;
    border-radius: 0;
  }
}

.case-block__meta {
  font-size: 13px;
  line-height: 1.4;
  color: #4a4a4a;
}

.case-block__gap {
  display: inline-block;
  width: 24px;
}

.case-block__access {
  display: flex;
  align-items: stretch;
  gap: 8px;
  margin-top: 6px;

  > span {
    flex: 0 0 auto;
    padding-top: 6px;
  }
}

.case-block__access-field {
  flex: 1;
  min-width: 0;
}

.case-docs {
  margin-top: 8px;
  border-top: 1px solid #ccd1d9;
}

.case-docs__head,
.case-docs__row {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  gap: 6px;
  padding: 4px 0;
  font-size: 13px;
}

.case-docs__item {
  border-bottom: 1px solid #e6e9ed;
}

.case-docs__title {
  font-weight: bold;
}

.case-docs__toggle {
  flex: 0 0 auto;
  width: 16px;
  padding: 0;
  border: 0;
  background: transparent;
  color: #434a54;
  font-size: 16px;
  font-weight: bold;
  line-height: 1;
  cursor: pointer;
}

.case-docs__line {
  min-width: 0;
}

.case-docs__item--open {
  margin: 4px 0;
  background: #fff;
  border: 1px solid #ccd1d9;
}

.case-docs__link {
  flex: 0 0 auto;
  white-space: nowrap;
}

.doc-case-select {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 8px 10px;

  > span {
    flex: 0 0 auto;
  }
}

.doc-case-select__field {
  flex: 1;
  min-width: 0;
}

.doc-approvals {
  margin: 8px 10px;
  padding: 8px 10px 10px;
  background: #fff;
  border: 1px solid #96a0ad;
}

.doc-approvals__title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  font-weight: bold;
}

.doc-approvals__add {
  flex: 0 0 auto;
  width: 28px;
  height: 28px;
  padding: 0;
  border: 1px solid #96a0ad;
  background: #fff;
  color: #434a54;
  font-size: 18px;
  line-height: 26px;
  cursor: pointer;
}

.doc-approvals__remove {
  box-sizing: border-box;
  align-self: center;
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
  cursor: pointer;

  &:hover {
    background: #434a54;
    border-color: #434a54;
    color: #fff;
  }
}

.doc-approvals__stage + .doc-approvals__stage {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid #e6e9ed;
}

.doc-approvers {
  align-items: stretch;

  > span {
    padding-top: 6px;
  }
}

.doc-approvers__body {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.doc-approvers__sent {
  line-height: 1.3;
}

.doc-approvers__line {
  display: flex;
  align-items: stretch;
  min-width: 0;

  :deep(.addressee-field) {
    flex: 1 1 auto;
    min-width: 0;
  }
}

.doc-approvers__order {
  position: relative;
  flex: 0 0 168px;
  width: 168px;
  margin-right: 8px;
}

.doc-approvers__order-select {
  position: relative;
  width: 100%;
  height: 34px;
  padding: 0 22px 0 8px;
  border: 1px solid #ccc;
  border-radius: 0;
  background: #fff;
  color: #000;
  font-size: 14px;
  line-height: 32px;
  text-align: left;
  opacity: 1;

  &::after {
    content: '';
    position: absolute;
    top: 14px;
    right: 8px;
    border-top: 5px solid #333;
    border-right: 4px solid transparent;
    border-left: 4px solid transparent;
  }
}

.doc-approvers__order-menu {
  position: absolute;
  z-index: 40;
  top: 33px;
  left: 0;
  width: 100%;
  border: 1px solid #b8b8b8;
  background: #fff;
  opacity: 1;
}

.doc-approvers__order-item {
  display: block;
  width: 100%;
  height: 32px;
  padding: 0 8px;
  border: 0;
  background: #fff;
  color: #000;
  font-size: 14px;
  line-height: 32px;
  text-align: left;
  opacity: 1;

  &:hover {
    background: #e4e4e4;
    color: #000;
  }
}

.doc-approvers__order-item--current {
  background: #2f6fdb;
  color: #fff;

  &:hover {
    background: #2f6fdb;
    color: #fff;
  }
}

.doc-approvers__order-label {
  flex: 0 0 168px;
  display: flex;
  align-items: center;
  width: 168px;
  margin-right: 8px;
  color: #666;
  font-weight: normal;
}

.approval-order-label {
  color: #666;
  font-weight: normal;
}

.approval-order-label {
  margin-left: 8px;
}

.doc-approvers__hint {
  color: #666;
  font-size: 12px;
  line-height: 1.3;
}

.sign-doc-btn {
  align-self: flex-start;
}

.sign-body {
  min-height: 120px;
  padding: 12px;

  &__cert {
    margin-top: 8px;
  }
}

.sign-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.status-error {
  color: #da4453;
}

.approval-status {
  display: grid;
  grid-template-columns: max-content max-content max-content 240px max-content;
  column-gap: 24px;
  row-gap: 6px;
  justify-content: start;
  align-items: center;
  margin: 4px 0;
  text-align: left;
}

.approval-status--view {
  grid-template-columns: max-content max-content max-content max-content;
}

.approval-status__row {
  display: contents;
}

.approval-status__fio,
.approval-status__state,
.approval-status__date,
.approval-status__comment,
.approval-status__action {
  justify-self: start;
  text-align: left;
}

.approval-status__comment {
  min-width: 0;
  max-width: 240px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.approval-status__comment-input {
  display: block;
  box-sizing: border-box;
  width: 240px;
  min-height: 23px;
  height: 23px;
  margin: 0;
  padding: 0 6px;
  font-size: 12px;
  line-height: 21px;
  resize: none;
  overflow: hidden;
}

.approval-status__btn {
  height: 23px;
  min-height: 23px;
  padding: 0 8px;
  line-height: 21px;
  font-size: 12px;
}

.approval-status__btn--agree,
.approval-status__btn--agree:focus,
.approval-status__btn--agree:active {
  background-color: #049372;
  border-color: #049372;
  color: #fff;
}

.approval-status__btn--agree:hover {
  background-color: #0c8b6e;
  border-color: #0c8b6e;
  color: #fff;
}

.approval-status__state--approved {
  color: #1b7f3a;
}

.approval-status__state--rejected {
  color: #c0392b;
}

.approval-status__state--waiting {
  color: #000;
}

.approval-status__state--queued {
  color: #7f8c8d;
}

.case-docs__body {
  padding: 0 8px 8px;

  .control-row {
    height: auto;
    min-height: 34px;
    flex-wrap: wrap;
    padding-right: 0;
  }
}

.simple-value {
  padding: 5px;
}

.control-row {
  height: 34px;
  background-color: #f3f3f3;
  display: flex;
  flex-direction: row;
  margin-bottom: 10px;
  padding-right: 11px;

  button {
    align-self: stretch;
    border-radius: 0;
  }

  .links-doc-btn {
    flex: 0 0 34px;
    width: 34px;
    padding: 0;
  }

  div {
    align-self: stretch;
  }
}

.links-doc-btn--edge {
  flex: 0 0 34px;
  width: 34px;
  margin-right: auto;
  padding: 0;
  border-radius: 0;
}

.res-title {
  flex: 1;
  padding: 5px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.print-link {
  align-self: center;
  margin-right: 12px;
  white-space: nowrap;
}
</style>
