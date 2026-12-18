<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import AdaptationTile from "../components/AdaptationTile.vue";
import CalendarTile from "../components/CalendarTile.vue";
import FunTile from "../components/FunTile.vue";
import HabitsTile from "../components/HabitsTile.vue";
import LangSwitch from "../components/LangSwitch.vue";
import NewsTile from "../components/NewsTile.vue";
import ProfileTile from "../components/ProfileTile.vue";
import RestrictedTile from "../components/RestrictedTile.vue";
import SettingsDialog from "../components/SettingsDialog.vue";
import { useSession } from "../stores/session";

const session = useSession();
const router = useRouter();
const settingsOpen = ref(false);

function logout() {
  session.logout();
  router.push("/login");
}
</script>

<template>
  <div v-if="session.user" class="shell">
    <header class="topbar">
      <div>
        <h1>{{ $t("dash.hello", { name: session.user.name }) }}</h1>
        <p class="sub">
          {{
            session.hasAccess ? $t("dash.subtitle") : $t("dash.subtitleLimited")
          }}
        </p>
      </div>
      <span class="spacer" />
      <LangSwitch />
      <button class="btn" @click="settingsOpen = true">
        {{ session.hasAccess ? $t("nav.settings") : $t("nav.profileOnly") }}
      </button>
      <button class="btn" @click="logout">{{ $t("nav.logout") }}</button>
    </header>

    <main class="grid">
      <CalendarTile class="span-7" />
      <HabitsTile class="span-5" />
      <!-- Nothing below is mounted for users under the minimum age, so none of these tiles makes a request. -->
      <template v-if="session.hasAccess">
        <NewsTile class="span-7" @open-settings="settingsOpen = true" />
        <div class="span-5 stack"><FunTile /><ProfileTile /></div>
        <AdaptationTile class="span-7" />
      </template>
      <template v-else>
        <RestrictedTile class="span-7" @open-settings="settingsOpen = true" />
        <ProfileTile class="span-5" />
      </template>
    </main>
    <SettingsDialog @close="settingsOpen = false" :visible="settingsOpen" />
  </div>
</template>
