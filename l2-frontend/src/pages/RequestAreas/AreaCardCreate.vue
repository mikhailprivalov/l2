<template>
  <Modal
    ref="modal"
    show-footer="true"
    white-bg="true"
    max-width="680px"
    width="100%"
    margin-left-right="auto"
    margin-top
    @close="hide_modal"
  >
    <span slot="header">Регистратура {{ system }}</span>
    <div
      slot="body"
      style="min-height: 200px"
      class="registry-body"
    >
      <form
        autocomplete="off"
        class="row"
        @submit.prevent
      >
        <input
          type="hidden"
          autocomplete="off"
        >
        <div class="col-xs-6 col-form left">
          <div class="form-row">
            <div class="row-t">
              Фамилия
            </div>
            <div
              class="input-group"
            >
              <input
                v-model="card.family"
                type="text"
                class="form-control type-ahead-select taller"
                aria-label="Фамилия"
                autocomplete="off"
                spellcheck="false"
                maxlength="36"
                @keydown.enter.prevent="focusNextCardField"
              >
            </div>
          </div>
          <div class="form-row">
            <div class="row-t">
              Имя
            </div>
            <div
              class="input-group"
            >
              <input
                v-model="card.name"
                type="text"
                class="form-control type-ahead-select taller"
                aria-label="Имя"
                autocomplete="off"
                spellcheck="false"
                maxlength="36"
                @keydown.enter.prevent="focusNextCardField"
              >
            </div>
          </div>
          <div class="form-row">
            <div class="row-t">
              Отчество
            </div>
            <div
              class="input-group"
            >
              <input
                v-model="card.patronymic"
                type="text"
                class="form-control type-ahead-select taller"
                aria-label="Отчество"
                autocomplete="off"
                spellcheck="false"
                maxlength="36"
                @keydown.enter.prevent="focusNextCardField"
              >
            </div>
          </div>
        </div>
        <div class="col-xs-6 col-form">
          <div class="form-row">
            <div class="row-t">
              Карта
            </div>
            <div
              class="row-v"
              style="font-weight: bold"
            >
              НОВАЯ
            </div>
          </div>
          <div class="form-row">
            <div class="row-t">
              Дата рождения
            </div>
            <input
              v-model="card.birthday"
              class="form-control"
              type="date"
              autocomplete="off"
            >
          </div>
          <div class="form-row">
            <div class="row-t">
              Пол
            </div>
            <RadioField
              v-model="card.sex"
              :variants="GENDERS"
              full-width
              uppercase
            />
          </div>
        </div>
      </form>
      <div
        class="row"
      >
        <div class="col-xs-6">
          <label
            class="info-row"
            style="cursor: pointer"
          >
            <input
              :disabled="(!matchChecked || !individuals.length)"
              :checked="matchChecked && card.new_individual"
              type="checkbox"
              @click="toggleNewIndividual"
            > –
            новое физлицо
          </label>
        </div>
        <div class="col-xs-6">
          <button
            v-if="matchFailed"
            type="button"
            class="btn btn-link"
            @click="individuals_search_main"
          >
            Поиск не удался. Повторить
          </button>
          <div
            v-else-if="loading || (valid && !matchChecked)"
            class="info-row"
          >
            Поиск пациентов в {{ system }}
            <template v-if="l2_tfoms">
              и в ТФОМС
            </template>
            ...
          </div>
          <div
            v-else-if="matchChecked"
            class="info-row"
          >
            Найдено физлиц в {{ system }}
            <template v-if="l2_tfoms">
              и ТФОМС
            </template>
            : {{ individuals?.length || 0 }}
          </div>
        </div>
        <div
          v-if="!card.new_individual && individuals.map((i) => i.l2_cards.length).reduce((a, b) => a + b, 0) > 0"
          class="col-xs-12"
        >
          <div
            class="alert-warning"
            style="padding: 10px"
          >
            <strong>Внимание:</strong> найдены существующие карты или созданы автоматически.<br>
            Выберите подходящую, нажав на номер карты или продолжайте создание новой при необходимости или не совпадении физ. лиц
          </div>
        </div>
        <div
          v-if="!card.new_individual && individuals?.length"
          class="col-xs-12"
        >
          <div
            v-for="i in individuals"
            :key="i.pk"
            class="info-row individual"
            @click="select_individual(i.pk)"
          >
            <input
              :checked="i.pk === card.individual"
              type="checkbox"
            > {{ i.fio }}<br>
            <table class="table table-bordered table-condensed">
              <thead>
                <tr>
                  <th>Тип</th>
                  <th>Серия</th>
                  <th>Номер</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="d in i.docs"
                  :key="`${d.type_title}_${d.serial}_${d.number}`"
                >
                  <td>{{ d.type_title }}</td>
                  <td>{{ d.serial }}</td>
                  <td>{{ d.number }}</td>
                </tr>
                <tr v-if="i.l2_cards.length > 0">
                  <th>Активные карты {{ system }}</th>
                  <td colspan="2">
                    <div
                      v-for="c in i.l2_cards"
                      :key="c.pk"
                    >
                      <a
                        v-tippy
                        :href="`/ui/directions?card_pk=${c.pk}&base_pk=${base_pk}&open_edit=true`"
                        class="a-under c-pointer"
                        title="Открыть существующую карту"
                      >
                        <strong>{{ c.number }}</strong>
                      </a>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <div
        class="row"
      >
        <div
          class="col-xs-6"
        >
          <div class="info-row">
            ЕЦП ИД {{ card.ecp_id }}
            <a
              href="#"
              class="a-under"
              tabindex="-1"
              @click.prevent="sync_ecp"
            >синхронизировать</a>
          </div>
        </div>
      </div>
      <div
        class="row"
      >
        <div class="col-xs-12 text-center">
          Для настройки документов и других параметров сохраните карту
        </div>
      </div>
    </div>
    <div slot="footer">
      <div class="row">
        <div class="col-xs-3" />
        <div class="col-xs-2">
          <button
            class="btn btn-primary-nb btn-blue-nb"
            type="button"
            @click="hide_modal"
          >
            Закрыть
          </button>
        </div>
        <div class="col-xs-3">
          <button
            :disabled="!canSaveCard"
            class="btn btn-primary-nb btn-blue-nb"
            type="button"
            @click="submitCard(false)"
          >
            Сохранить
          </button>
        </div>
        <div class="col-xs-4">
          <button
            :disabled="!canSaveCard"
            class="btn btn-primary-nb btn-blue-nb"
            type="button"
            @click="submitCard(true)"
          >
            Сохранить и закрыть
          </button>
        </div>
      </div>
    </div>
  </Modal>
</template>

<script lang="ts">
import L2CardCreate from '@/modals/L2CardCreate.vue';
import patientsPoint from '@/api/patients-point';

// A separate registration view. Reuse the stock validation, card defaults,
// save payload and selection events. Existing cards open in the stock editor.
export default {
  name: 'AreaCardCreate',
  extends: L2CardCreate,
  data() {
    return {
      checkedIdentity: '', matchFailed: false, matchRevision: 0, lookupTimer: 0, saving: false,
    };
  },
  computed: {
    lookupName() {
      return (this.card.name || '').trim() || (this.allowDigitsInFamily ? '-' : '');
    },
    registrationIdentity() {
      return JSON.stringify([this.card.family, this.lookupName, this.card.patronymic, this.card.birthday]);
    },
    matchChecked() {
      return this.checkedIdentity === this.registrationIdentity;
    },
    canSaveCard() {
      return this.valid && this.matchChecked && !this.saving;
    },
  },
  watch: {
    registrationIdentity() {
      this.matchRevision += 1;
      this.checkedIdentity = '';
      this.matchFailed = false;
      this.loading = false;
      this.individuals = [];
      this.card.individual = -1;
      this.card.new_individual = false;
      this.individuals_search();
    },
  },
  beforeDestroy() {
    window.clearTimeout(this.lookupTimer);
    this.matchRevision += 1;
  },
  methods: {
    focusNextCardField(event: KeyboardEvent) {
      const field = event.target;
      if (event.isComposing || !(field instanceof HTMLInputElement) || !field.form) return;
      const inputs = Array.from(field.form.querySelectorAll<HTMLInputElement>('input:not([type="hidden"])'));
      inputs[inputs.indexOf(field) + 1]?.focus();
    },
    individuals_search() {
      window.clearTimeout(this.lookupTimer);
      if (this.valid && !this.matchChecked && !this.matchFailed) {
        this.lookupTimer = window.setTimeout(this.individuals_search_main, 500);
      }
    },
    async individuals_search_main() {
      if (!this.valid || !this.lookupName || this.matchChecked || this.loading) return;
      const identity = this.registrationIdentity;
      const revision = this.matchRevision;
      this.matchFailed = false;
      this.loading = true;
      const response = await patientsPoint.individualsSearch({
        ...this.card,
        name: this.lookupName,
      }, ['family', 'name', 'patronymic', 'birthday']).catch(() => null);
      if (revision !== this.matchRevision || identity !== this.registrationIdentity) return;
      this.loading = false;
      if (!Array.isArray(response?.result)) {
        this.matchFailed = true;
        return;
      }
      this.individuals = response.result;
      this.card.individual = response.result[0]?.pk ?? -1;
      this.card.new_individual = response.result.length === 0;
      if (response.forced_gender) this.card.sex = response.forced_gender;
      this.checkedIdentity = identity;
    },
    async submitCard(close: boolean) {
      if (!this.canSaveCard) return;
      this.saving = true;
      try {
        await this.save(close);
      } finally {
        this.saving = false;
      }
    },
  },
};
</script>

<style scoped lang="scss">
.modal-mask {
  align-items: stretch !important;
  justify-content: stretch !important;
}

::v-deep .panel-flt {
  margin: 41px;
  align-self: stretch !important;
  width: 100%;
  display: flex;
  flex-direction: column;
}

::v-deep .panel-body {
  flex: 1;
  padding: 0;
  height: calc(100% - 91px);
  min-height: 200px;
}

.info-row {
  padding: 7px;
}

.individual {
  cursor: pointer;

  &:hover {
    background-color: rgba(0, 0, 0, 0.15);
  }
}

.input-group {
  width: 100%;
}
</style>
