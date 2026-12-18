<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { api, type DayInfo, type DiceRoll, type TarotState } from "../api";
import { fromIso } from "../dates";
import { intlLocale } from "../i18n";
import { useSession } from "../stores/session";
import { useUi } from "../stores/ui";

const ui = useUi();
const session = useSession();
const { t } = useI18n();

const info = ref<DayInfo | null>(null);
const infoFailed = ref(false);
const tarot = ref<TarotState | null>(null);
const tarotFailed = ref(false);
const drawing = ref<number | null>(null);
const tarotNote = ref("");

const SIDES = [4, 6, 8, 10, 12, 20];
const sides = ref(6);
const rolling = ref(false);
const roll = ref<DiceRoll | null>(null);
const history = ref<DiceRoll[]>([]);
const diceFailed = ref(false);

const dayLabel = computed(() =>
  new Intl.DateTimeFormat(intlLocale(), { dateStyle: "long" }).format(
    fromIso(ui.selectedDay),
  ),
);

async function loadDay() {
  info.value = null;
  infoFailed.value = false;
  try {
    info.value = await api.dayInfo(ui.selectedDay);
  } catch {
    infoFailed.value = true;
  }
}
async function loadTarot() {
  tarot.value = null;
  tarotFailed.value = false;
  tarotNote.value = "";
  try {
    tarot.value = await api.tarot(ui.selectedDay);
  } catch {
    tarotFailed.value = true;
  }
}
async function loadDice() {
  try {
    history.value = await api.diceHistory();
  } catch {
    diceFailed.value = true;
  }
}

watch(
  () => [ui.selectedDay, session.user?.language, session.user?.birth_date],
  () => {
    loadDay();
    loadTarot();
  },
);
onMounted(() => {
  loadDay();
  loadTarot();
  loadDice();
});

async function draw(slot: number) {
  if (!tarot.value || tarot.value.drawn) return;
  drawing.value = slot;
  try {
    const r = await api.drawTarot(ui.selectedDay, slot);
    tarot.value = { ...tarot.value, drawn: r.drawn };
    if (r.already_drawn) tarotNote.value = t("fun.tarotAlready");
  } catch {
    tarotNote.value = t("errors.generic");
  } finally {
    drawing.value = null;
  }
}

async function rollDice() {
  rolling.value = true;
  diceFailed.value = false;
  try {
    const [r] = await Promise.all([
      api.rollDice(sides.value),
      new Promise((res) => setTimeout(res, 650)),
    ]);
    roll.value = r;
    await loadDice();
  } catch {
    diceFailed.value = true;
  } finally {
    rolling.value = false;
  }
}
const earlier = computed(() => history.value.slice(roll.value ? 1 : 0, 9));
</script>

<template>
  <section class="tile fun" :aria-label="$t('fun.title')">
    <header>
      <h2>{{ $t("fun.title") }}</h2>
      <span class="badge fun">{{ $t("fun.badge") }}</span>
    </header>
    <div class="body stack">
      <p class="small muted">{{ info?.disclaimer ?? $t("fun.disclaimer") }}</p>
      <p class="small">
        <strong>{{ dayLabel }}</strong>
      </p>

      <!-- horoscope + daily mindset -->
      <div class="block">
        <h3>
          {{ $t("fun.horoscope")
          }}<template v-if="info">
            · {{ $t("zodiac." + info.horoscope.sign) }}</template
          >
        </h3>
        <div v-if="infoFailed" class="stack">
          <p>{{ $t("fun.loadError") }}</p>
          <button class="btn sm" @click="loadDay">
            {{ $t("common.retry") }}
          </button>
        </div>
        <div v-else-if="!info" class="stack">
          <div class="skeleton" />
          <div class="skeleton" style="width: 75%" />
          <div class="skeleton" style="width: 55%" />
        </div>
        <div v-else class="stack small">
          <p>{{ info.horoscope.summary }}</p>
          <p>
            <strong>{{ $t("fun.love") }}:</strong> {{ info.horoscope.love }}
          </p>
          <p>
            <strong>{{ $t("fun.work") }}:</strong> {{ info.horoscope.work }}
          </p>
          <p>
            <strong>{{ $t("fun.energy") }}:</strong> {{ info.horoscope.energy }}
          </p>
          <p class="muted">{{ info.horoscope.element_note }}</p>
          <p class="muted">
            {{
              $t("fun.lucky", {
                n: info.horoscope.lucky_number,
                color: info.horoscope.lucky_color,
              })
            }}
          </p>
        </div>
      </div>
      <div v-if="info" class="block mindset">
        <h3>{{ $t("fun.mindset") }}</h3>
        <p class="quote">“{{ info.affirmation }}”</p>
      </div>

      <!-- tarot -->
      <div class="block">
        <h3>{{ $t("fun.tarot") }}</h3>
        <div v-if="tarotFailed" class="stack">
          <p>{{ $t("fun.loadError") }}</p>
          <button class="btn sm" @click="loadTarot">
            {{ $t("common.retry") }}
          </button>
        </div>
        <div v-else-if="!tarot" class="skeleton" style="height: 72px" />
        <template v-else>
          <p class="small muted">
            {{ tarot.drawn ? $t("fun.tarotDone") : $t("fun.tarotPick") }}
          </p>
          <div class="cards">
            <button
              v-for="i in tarot.slots"
              :key="i"
              class="card"
              :class="{
                flipped: tarot.drawn?.slot === i - 1,
                faded: tarot.drawn && tarot.drawn.slot !== i - 1,
              }"
              :disabled="!!tarot.drawn || drawing !== null"
              :aria-label="$t('fun.cardN', { n: i })"
              @click="draw(i - 1)"
            >
              <span class="face back">✦</span>
              <span
                class="face front"
                :class="{ rev: tarot.drawn?.reversed }"
                >{{
                  tarot.drawn?.slot === i - 1 ? tarot.drawn.card_id : ""
                }}</span
              >
            </button>
          </div>
          <div v-if="tarot.drawn" class="result" role="status">
            <p>
              <strong>{{ tarot.drawn.name }}</strong
              ><span v-if="tarot.drawn.reversed">
                · {{ $t("fun.reversed") }}</span
              >
            </p>
            <p class="small">{{ tarot.drawn.meaning }}</p>
            <p v-if="tarot.drawn.reversed_note" class="small muted">
              {{ tarot.drawn.reversed_note }}
            </p>
          </div>
          <p v-if="tarotNote" class="small" role="status">{{ tarotNote }}</p>
          <p class="small muted">{{ $t("fun.tarotRule") }}</p>
        </template>
      </div>

      <!-- dice -->
      <div class="block">
        <h3>{{ $t("fun.dice") }}</h3>
        <div class="chips" role="group" :aria-label="$t('fun.sides')">
          <button
            v-for="s in SIDES"
            :key="s"
            class="btn sm"
            :class="{ on: sides === s }"
            :aria-pressed="sides === s"
            :disabled="rolling"
            @click="sides = s"
          >
            d{{ s }}
          </button>
        </div>
        <div class="row" style="margin-top: 8px">
          <button class="btn primary" :disabled="rolling" @click="rollDice">
            {{ rolling ? $t("fun.rolling") : $t("fun.roll") }}
          </button>
          <div
            class="die"
            :class="{ spin: rolling }"
            role="status"
            :aria-label="roll ? $t('fun.result', { n: roll.result }) : ''"
          >
            <template v-if="rolling">?</template
            ><template v-else-if="roll">{{ roll.result }}</template
            ><template v-else>–</template>
          </div>
          <span v-if="roll && !rolling" class="small muted"
            >d{{ roll.sides }}</span
          >
        </div>
        <p v-if="diceFailed" class="small" role="alert">
          {{ $t("fun.loadError") }}
        </p>
        <p v-if="earlier.length" class="small muted" style="margin-top: 6px">
          {{ $t("fun.history") }}:
          {{ earlier.map((r) => `d${r.sides}→${r.result}`).join(", ") }}
        </p>
        <p class="small muted">{{ $t("fun.diceRule") }}</p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.block {
  background: var(--night-2);
  border-radius: 10px;
  padding: 12px 14px;
  display: grid;
  gap: 8px;
}
.block h3 {
  font-size: 0.95rem;
}
.mindset {
  background: transparent;
  border: 1px dashed #5a60b8;
}
.quote {
  font-size: 1.1rem;
  font-style: italic;
}
.cards {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  perspective: 600px;
}
.card {
  position: relative;
  width: 44px;
  height: 70px;
  border: 0;
  padding: 0;
  background: none;
  transform-style: preserve-3d;
  transition: transform 0.6s;
}
.card:disabled:not(.flipped) {
  cursor: default;
}
.card .face {
  position: absolute;
  inset: 0;
  border-radius: 8px;
  display: grid;
  place-items: center;
  backface-visibility: hidden;
  border: 2px solid #8b91e0;
}
.card .back {
  background: repeating-linear-gradient(
    45deg,
    #3d4396,
    #3d4396 6px,
    #343a86 6px,
    #343a86 12px
  );
  color: var(--amber);
  font-size: 1.2rem;
}
.card:hover:not(:disabled) {
  transform: translateY(-5px);
}
.card .front {
  background: #fdf6dc;
  color: #2a2200;
  transform: rotateY(180deg);
  font-weight: 700;
}
.card .front.rev {
  transform: rotateY(180deg) rotate(180deg);
}
.card.flipped {
  transform: rotateY(180deg) scale(1.12);
}
.card.faded {
  opacity: 0.35;
}
.result {
  background: #fdf6dc;
  color: #2a2200;
  border-radius: 8px;
  padding: 10px 12px;
}
.result .muted {
  color: #6b5a1c;
}
.die {
  min-width: 56px;
  height: 56px;
  display: grid;
  place-items: center;
  font-size: 1.7rem;
  font-weight: 700;
  background: #fdf6dc;
  color: #2a2200;
  border-radius: 12px;
}
.die.spin {
  animation: tumble 0.65s linear;
}
@keyframes tumble {
  to {
    transform: rotate(540deg) scale(1.1);
  }
}
</style>
