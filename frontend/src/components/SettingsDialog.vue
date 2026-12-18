<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { api, ApiError, type Catalog, type Telegram } from "../api";
import { isEligible, MIN_AGE, todayIso } from "../dates";
import { intlLocale } from "../i18n";
import { useSession } from "../stores/session";
import { useUi } from "../stores/ui";
import Modal from "./Modal.vue";

const emit = defineEmits<{ close: [] }>();
const props = defineProps<{ visible: boolean }>();
const { t } = useI18n();
const session = useSession();
const ui = useUi();
const u = session.user!;

const catalog = ref<Catalog | null>(null);
const channels = ref<Telegram[]>([]);
const loadError = ref(false);
const form = reactive({
  name: u.name,
  birth_date: u.birth_date,
  country: u.country,
  topics: [...u.topics],
  source_ids: [...u.source_ids],
});
const tg = reactive({ username: "", topic: u.topics[0] ?? "world" });
const touched = ref(false);
const busy = ref(false);
const error = ref("");
const tgError = ref("");
const maxDate = todayIso();
// follows the birth date field while editing, so the sections appear or disappear before saving
const eligible = computed(() => isEligible(form.birth_date));
const canUseTelegram = computed(() => u.access === "ok" && eligible.value); // channel calls are refused by the server until a saved profile is old enough

onMounted(async () => {
  try {
    // no request for the news sections is made while the saved profile is below the minimum age
    [catalog.value, channels.value] = await Promise.all([
      api.catalog(),
      u.access === "ok" ? api.telegram() : Promise.resolve([] as Telegram[]),
    ]);
  } catch {
    loadError.value = true;
  }
});

const countries = computed(() => {
  const names = new Intl.DisplayNames(intlLocale(), { type: "region" });
  return (catalog.value?.countries ?? [])
    .map((code) => ({ code, name: names.of(code) ?? code }))
    .sort((a, b) => a.name.localeCompare(b.name, intlLocale()));
});
const sourcesForTopics = computed(() =>
  (catalog.value?.sources ?? []).filter((s) => form.topics.includes(s.topic)),
);

watch(
  () => form.topics.slice(),
  (now, before) => {
    if (!catalog.value) return;
    for (const s of catalog.value.sources)
      if (
        now.includes(s.topic) &&
        !before.includes(s.topic) &&
        !form.source_ids.includes(s.id)
      )
        form.source_ids.push(s.id);
    if (!now.includes(tg.topic)) tg.topic = now[0] ?? tg.topic;
  },
);
watch(eligible, (ok) => {
  if (ok && catalog.value && !form.topics.length) {
    form.topics = [...catalog.value.topics];
    form.source_ids = catalog.value.sources.map((s) => s.id);
    tg.topic = form.topics[0];
  }
});
function toggle(list: string[], v: string) {
  const i = list.indexOf(v);
  if (i >= 0) list.splice(i, 1);
  else list.push(v);
}

const problems = computed(() => {
  const p: Record<string, string> = {};
  if (!form.name.trim()) p.name = t("auth.errName");
  if (!form.birth_date) p.birth = t("auth.errBirthRequired");
  else if (form.birth_date >= maxDate) p.birth = t("auth.errBirthFuture");
  else if (form.birth_date < "1900-01-01") p.birth = t("auth.errBirthOld");
  if (eligible.value && !form.topics.length) p.topics = t("auth.errTopics");
  else if (
    eligible.value &&
    !form.source_ids.some((id) =>
      sourcesForTopics.value.some((s) => s.id === id),
    ) &&
    !channels.value.some((c) => form.topics.includes(c.topic))
  )
    p.sources = t("auth.errSources");
  return p;
});

async function save() {
  touched.value = true;
  error.value = "";
  if (Object.keys(problems.value).length) return;
  busy.value = true;
  try {
    await session.update({
      name: form.name.trim(),
      birth_date: form.birth_date,
      country: form.country,
      ...(eligible.value
        ? { topics: form.topics, source_ids: form.source_ids }
        : {}),
    });
    ui.bumpNews();
    ui.bumpAdaptation();
    ui.bumpCalendar();
    emit("close");
  } catch (e) {
    error.value =
      e instanceof ApiError && e.status !== 0 ? e.message : t("errors.generic");
  } finally {
    busy.value = false;
  }
}

async function addChannel() {
  tgError.value = "";
  try {
    channels.value.push(await api.addTelegram(tg.username.trim(), tg.topic));
    tg.username = "";
    ui.bumpNews();
    ui.bumpAdaptation();
  } catch (e) {
    tgError.value =
      e instanceof ApiError && e.status === 409
        ? t("settings.tgDuplicate")
        : e instanceof ApiError && e.status === 422
          ? t("settings.tgInvalid")
          : t("errors.generic");
  }
}
async function removeChannel(c: Telegram) {
  try {
    await api.deleteTelegram(c.id);
    channels.value = channels.value.filter((x) => x.id !== c.id);
    ui.bumpNews();
    ui.bumpAdaptation();
  } catch {
    tgError.value = t("errors.generic");
  }
}
</script>

<template>
  <Modal
    :title="$t('settings.title')"
    @close="emit('close')"
    :visible="visible"
  >
    <div v-if="loadError" class="banner error" role="alert">
      {{ $t("errors.catalog") }}
    </div>
    <div v-else-if="!catalog" class="skeleton" style="height: 120px" />
    <div v-else class="stack">
      <h3>{{ $t("settings.profile") }}</h3>
      <label class="field"
        ><span>{{ $t("auth.name") }}</span
        ><input v-model="form.name" type="text" maxlength="80" /><small
          v-if="touched && problems.name"
          class="err"
          >{{ problems.name }}</small
        ></label
      >
      <div class="two">
        <label class="field"
          ><span>{{ $t("auth.birthDate") }}</span
          ><input
            v-model="form.birth_date"
            type="date"
            min="1900-01-01"
            :max="maxDate"
          /><small v-if="touched && problems.birth" class="err">{{
            problems.birth
          }}</small></label
        >
        <label class="field"
          ><span>{{ $t("auth.country") }}</span
          ><select v-model="form.country">
            <option v-for="c in countries" :key="c.code" :value="c.code">
              {{ c.name }}
            </option>
          </select></label
        >
      </div>

      <p v-if="!eligible && form.birth_date" class="banner" role="status">
        {{ $t("access.registerNote", { n: MIN_AGE }) }}
      </p>

      <template v-if="eligible">
        <h3>{{ $t("settings.interests") }}</h3>
        <div class="chips">
          <button
            v-for="topic in catalog.topics"
            :key="topic"
            type="button"
            class="chip"
            :class="{ on: form.topics.includes(topic) }"
            :aria-pressed="form.topics.includes(topic)"
            @click="toggle(form.topics, topic)"
          >
            {{ $t("topics." + topic) }}
          </button>
        </div>
        <small v-if="touched && problems.topics" class="err">{{
          problems.topics
        }}</small>

        <h3>{{ $t("settings.sources") }}</h3>
        <label v-for="s in sourcesForTopics" :key="s.id" class="row small">
          <input
            type="checkbox"
            :checked="form.source_ids.includes(s.id)"
            @change="toggle(form.source_ids, s.id)"
          />
          <span class="grow">{{ s.name }}</span
          ><span class="muted"
            >{{ $t("topics." + s.topic) }} · {{ s.lang.toUpperCase() }}</span
          >
        </label>
        <small v-if="touched && problems.sources" class="err">{{
          problems.sources
        }}</small>

        <template v-if="canUseTelegram">
          <h3>{{ $t("settings.telegram") }}</h3>
          <p class="muted small">{{ $t("settings.tgHint") }}</p>
          <ul
            v-if="channels.length"
            class="stack"
            style="list-style: none; padding: 0; margin: 0"
          >
            <li v-for="c in channels" :key="c.id" class="row small">
              <span class="grow">@{{ c.username }}</span
              ><span class="muted">{{ $t("topics." + c.topic) }}</span>
              <button
                class="btn sm"
                :aria-label="$t('common.delete') + ' @' + c.username"
                @click="removeChannel(c)"
              >
                {{ $t("common.delete") }}
              </button>
            </li>
          </ul>
          <form class="row" @submit.prevent="addChannel">
            <input
              v-model="tg.username"
              type="text"
              class="grow"
              :placeholder="$t('settings.tgPlaceholder')"
              :aria-label="$t('settings.tgName')"
            />
            <select
              v-model="tg.topic"
              style="width: auto"
              :aria-label="$t('settings.tgTopic')"
            >
              <option v-for="topic in form.topics" :key="topic" :value="topic">
                {{ $t("topics." + topic) }}
              </option>
            </select>
            <button class="btn" :disabled="!tg.username.trim()">
              {{ $t("common.add") }}
            </button>
          </form>
          <p v-if="tgError" class="err" role="alert">{{ tgError }}</p>
        </template>
      </template>
      <p v-if="error" class="err" role="alert">{{ error }}</p>
    </div>
    <template #footer>
      <button class="btn" @click="emit('close')">
        {{ $t("common.cancel") }}
      </button>
      <button class="btn primary" :disabled="busy || !catalog" @click="save">
        {{ busy ? $t("common.loading") : $t("common.save") }}
      </button>
    </template>
  </Modal>
</template>
