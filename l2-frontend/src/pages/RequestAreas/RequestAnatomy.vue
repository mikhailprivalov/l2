<template>
  <div class="anatomy-panel">
    <div
      ref="zones"
      class="zones"
      aria-label="Область исследования"
    >
      <button
        v-for="item in zones"
        :key="item.name"
        type="button"
        :aria-pressed="activeZone === item.name"
        @click="chooseZone(item.name)"
      >
        <span>{{ item.name }}</span>
        <small>{{ item.count }}</small>
      </button>
    </div>
    <div class="choices">
      <div
        v-if="chosen && !editing"
        class="chosen"
        role="status"
        :title="chosen.title"
      >
        <span><strong>Выбрано</strong> · {{ chosen.title }} · {{ chosen.code }}</span>
        <button
          v-if="!readonly"
          type="button"
          class="remove"
          aria-label="Снять выбор услуги"
          title="Снять выбор услуги"
          @click="$emit('remove')"
        >
          ×
        </button>
      </div>
      <div
        ref="list"
        class="variants"
      >
        <div
          v-if="!visibleRows.length"
          class="empty"
        >
          {{ emptyText }}
        </div>
        <div
          v-if="term && visibleRows.length"
          class="hint"
        >
          Поиск по всем областям · найдено {{ visibleRows.length }}
          <span v-if="visibleRows.length === 1"> · Enter для выбора</span>
        </div>
        <section
          v-for="group in groups"
          :key="group.name"
        >
          <button
            v-if="!flat && group.items.length > 1"
            class="group"
            type="button"
            :aria-expanded="expanded === group.name"
            @click="toggleGroup(group.name, $event)"
          >
            <span><i aria-hidden="true">{{ expanded === group.name ? '▾' : '▸' }}</i> {{ group.name }}</span>
            <small>{{ group.items.length }}</small>
          </button>
          <template v-if="flat || group.items.length === 1 || expanded === group.name">
            <div
              v-for="item in group.items"
              :key="item.pk"
              class="variant"
            >
              <button
                type="button"
                class="service"
                :aria-pressed="selected.includes(item.pk)"
                :disabled="readonly"
                :title="item.title + ' · ' + item.code"
                @click="$emit('pick', item.pk)"
              >
                <span>{{ item.title }}</span>
                <small>{{ item.code }}</small>
              </button>
              <button
                type="button"
                class="star"
                :aria-pressed="isStarred(item.pk)"
                :aria-label="'Избранное · ' + item.title"
                :title="isStarred(item.pk) ? 'Убрать из избранного' : 'В избранное'"
                @click="toggleStar(item.pk)"
              >
                {{ isStarred(item.pk) ? '★' : '☆' }}
              </button>
            </div>
          </template>
        </section>
      </div>
    </div>
  </div>
</template>

<script lang="ts">
import {
  classify, normalize, ordered, OTHER,
} from './regions';

const ALL = 'Все области';
const FAV = '★ Избранное';

const aliases: [RegExp, string][] = [
  [/грудн\S* клетк|флюорогр/, 'огк легкие'],
  [/брюшн|живот/, 'обп живот'],
  [/малого таза|малый таз/, 'омт'],
  [/забрюш/, 'зп забрюшинка'],
  [/пазух/, 'ппн пнн синусы'],
  [/головн\S* мозг/, 'гм головной мозг'],
  [/контраст|болюс/, 'ку усиление болюс'],
  [/брюшн.*таз|таз.*брюшн/, 'обп омт'],
  [/височно нижнечелюст/, 'внчс'],
  [/шейно\S* отдел/, 'шоп'],
  [/грудно\S* отдел/, 'гоп'],
  [/пояснич/, 'поп пкоп поясница'],
  [/коленн/, 'колено'],
  [/плечев|плеча/, 'плечо'],
  [/локтев/, 'локоть'],
  [/тазобедрен/, 'тбс'],
  [/предстательн/, 'простата'],
  [/ангиограф|артери/, 'сосуды ангио'],
  [/брахиоцефал/, 'бца'],
  [/холангио/, 'мрхпг'],
  [/молочн/, 'маммография ммг'],
  [/глазниц|орбит/, 'орбиты глазница'],
];

function describe(row) {
  const names = [row.full_title, row.hospitalTitle, row.title, row.short_title].map(normalize);
  const match = names.map(classify).find(Boolean);
  const zone = match?.zone || OTHER;
  const group = match?.group || OTHER;
  const title = String(row.hospitalTitle || '').trim() || row.full_title || row.title || row.short_title || 'Без названия';
  const code = String(row.internal_code || '').trim() || (`ID ${row.pk}`);
  const terms = normalize([...names, code, row.code, group].join(' '));
  const hints = aliases.filter(([pattern]) => pattern.test(terms)).map(([, hint]) => hint);
  return {
    pk: row.pk, title, code, zone, group, terms: [terms, ...hints].join(' '),
  };
}

function loadStars(scope) {
  if (!scope) return [];
  try {
    const ids = JSON.parse(localStorage.getItem(`${scope}.stars`) || '[]');
    return Array.isArray(ids) ? ids.map(String) : [];
  } catch {
    return [];
  }
}

export default {
  name: 'RequestAnatomy',
  props: {
    editing: Boolean,
    rows: { type: Array, required: true },
    selected: { type: Array, required: true },
    current: { type: Object, default: null },
    query: { type: String, default: '' },
    scope: { type: String, default: '' },
    readonly: Boolean,
  },
  data() {
    return { zone: ALL, expanded: '', stars: loadStars(this.scope) };
  },
  computed: {
    catalog() {
      // Only the live, already filtered L2 rows can supply a selectable pk.
      return this.rows.map(describe);
    },
    assignedId() {
      if (!this.editing) return null;
      return this.catalog.find(item => this.selected.includes(item.pk))?.pk || null;
    },
    chosen() {
      return this.current ? describe(this.current) : this.catalog.find(item => this.selected.includes(item.pk));
    },
    term() {
      return normalize(this.query);
    },
    zones() {
      const counts = new Map();
      this.catalog.forEach(item => counts.set(item.zone, (counts.get(item.zone) || 0) + 1));
      const names = ordered.filter(name => counts.has(name));
      const fixed = [
        { name: FAV, count: this.catalog.filter(item => this.isStarred(item.pk)).length },
        { name: ALL, count: this.catalog.length },
      ];
      const regular = names.filter(name => name !== OTHER);
      if (counts.has(OTHER)) regular.push(OTHER);
      return fixed.concat(regular.map(name => ({ name, count: counts.get(name) })));
    },
    activeZone() {
      return !this.term && this.zones.some(item => item.name === this.zone) ? this.zone : ALL;
    },
    flat() {
      return Boolean(this.term) || [FAV, OTHER].includes(this.activeZone);
    },
    visibleRows() {
      if (this.term) {
        const words = this.term.split(' ');
        return this.catalog.filter(item => words.every(word => (
          /^\d+$/.test(word) ? item.terms.split(' ').includes(word) : item.terms.includes(word)
        )));
      }
      if (this.activeZone === FAV) return this.catalog.filter(item => this.isStarred(item.pk));
      if (this.activeZone === ALL) return this.catalog;
      return this.catalog.filter(item => item.zone === this.activeZone);
    },
    groups() {
      const grouped = new Map();
      this.visibleRows.forEach(item => {
        const name = this.flat ? ALL : item.group;
        if (!grouped.has(name)) grouped.set(name, { name, items: [] });
        grouped.get(name).items.push(item);
      });
      return Array.from(grouped.values());
    },
    emptyText() {
      if (this.term) return 'Нет совпадений в текущем разделе. Измените запрос или выберите другую вкладку.';
      if (this.activeZone === FAV) return 'Отметьте частые услуги звёздочкой.';
      return 'Нет доступных услуг';
    },
  },
  watch: {
    assignedId() {
      this.reveal();
    },
    term() {
      this.scrollTop();
    },
  },
  mounted() {
    this.$root.$on('request:stars', this.receiveStars);
    this.reveal();
  },
  beforeDestroy() {
    this.$root.$off('request:stars', this.receiveStars);
  },
  methods: {
    receiveStars(scope, stars) {
      if (scope && this.scope === scope) this.stars = [...stars];
    },
    reveal() {
      if (!this.assignedId) return;
      const item = this.catalog.find(row => row.pk === this.assignedId);
      this.zone = item.zone;
      this.expanded = item.group;
      // Keep patient details and clinical fields in place. Only scroll the two inner lists.
      this.$nextTick(() => {
        [this.$refs.zones, this.$refs.list].forEach((box) => {
          const active = box?.querySelector('button[aria-pressed="true"]:not(.star)');
          if (!active) return;
          const offset = active.getBoundingClientRect().top - box.getBoundingClientRect().top;
          if (offset < 0 || offset + active.offsetHeight > box.clientHeight) {
            box.scrollTo(0, box.scrollTop + offset - Math.max(0, (box.clientHeight - active.offsetHeight) / 2));
          }
        });
      });
    },
    scrollTop() {
      if (this.$refs.list) this.$refs.list.scrollTop = 0;
    },
    chooseZone(name) {
      this.zone = name;
      this.expanded = '';
      if (this.term) this.$emit('reset-query');
      this.scrollTop();
    },
    toggleGroup(name, event) {
      const button = event.currentTarget;
      this.expanded = this.expanded === name ? '' : name;
      this.$nextTick(() => {
        const { list } = this.$refs;
        if (list && this.expanded) {
          list.scrollTop += button.getBoundingClientRect().top - list.getBoundingClientRect().top;
        }
      });
    },
    isStarred(pk) {
      return this.stars.includes(String(pk));
    },
    toggleStar(pk) {
      const id = String(pk);
      this.stars = this.isStarred(pk) ? this.stars.filter(value => value !== id) : [...this.stars, id];
      if (!this.scope) return;
      this.$root.$emit('request:stars', this.scope, this.stars);
      try {
        localStorage.setItem(`${this.scope}.stars`, JSON.stringify(this.stars));
      } catch {
        // Keep the in-memory selection when storage is unavailable.
      }
    },
    pickOnlyMatch() {
      if (!this.readonly && this.term && this.visibleRows.length === 1) {
        this.$emit('pick', this.visibleRows[0].pk);
      }
    },
  },
};
</script>

<style scoped>
.anatomy-panel {
  position: absolute;
  inset: 82px 0 0;
  display: grid;
  grid-template-columns: minmax(140px, 25%) minmax(0, 1fr);
  color: #183246;
  background: white;
  font: 14px/1.35 Arial, sans-serif;
}
.zones, .variants { overflow: auto; min-height: 0; }
.zones { background: #f3f7fa; border-right: 1px solid #cad7df; }
.choices { display: flex; flex-direction: column; min-height: 0; }
.variants { flex: 1; }
button {
  background: white;
  border: 0;
  text-align: left;
  min-height: 32px;
  padding: 6px 9px;
  color: inherit;
  white-space: normal;
  overflow-wrap: anywhere;
}
button:hover { background: #e8f4f3; }
button:focus-visible { outline: 2px solid #2574ac; outline-offset: -2px; }
.zones button, .group, .service {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 7px;
  width: 100%;
  border-bottom: 1px solid #dde6eb;
}
.zones button { background: transparent; }
.zones button:hover { background: #dcece9; }
.zones button[aria-pressed=true], .service[aria-pressed=true] { background: #087762; color: white; }
.group { font-weight: bold; }
.group[aria-expanded=true] { background: #dff3ef; color: #075647; }
.variant { display: flex; }
.service { flex: 1; min-width: 0; padding-left: 16px; }
small { font-size: 12px; font-weight: normal; opacity: .85; flex: none; max-width: 30%; }
.star { font-size: 20px; line-height: 1; border-bottom: 1px solid #dde6eb; }
.star[aria-pressed=true] { color: #986100; }
.chosen, .hint, .empty { padding: 5px 10px; }
.chosen { background: #e7f5f2; color: #064c42; max-height: 31%; overflow: auto; overflow-wrap: anywhere; }
.hint, .empty { color: #4b6172; }

.zones { padding: 4px; background: #f2f6f9; }
.zones button {
  min-height: 36px;
  padding: 7px 9px;
  border: 0;
  border-radius: 5px;
  margin-bottom: 2px;
}
.zones small, .group small {
  min-width: 24px;
  text-align: center;
  font-variant-numeric: tabular-nums;
  background: #e0e9ef;
  color: #304558;
  padding: 2px 6px;
  opacity: 1;
  border-radius: 10px;
}
.zones button[aria-pressed=true] small { background: white; color: #086e63; }
.group { padding: 8px 12px; min-height: 38px; }
.group i { font-style: normal; color: #57778a; margin-right: 5px; }
.service { padding: 8px 10px 8px 16px; }
.service small { font-variant-numeric: tabular-nums; }
.star { min-width: 38px; text-align: center; color: #516d80; }
.chosen { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 4px 10px; }
.remove { padding: 0 8px; font-size: 21px; background: transparent; }
.choices { min-width: 0; }
.empty { padding: 18px; }
</style>
