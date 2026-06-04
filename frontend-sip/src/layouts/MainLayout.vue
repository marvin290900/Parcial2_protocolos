<template>
  <q-layout view="hHh Lpr lFf">
    <q-header elevated class="bg-primary text-white">
      <q-toolbar class="q-py-sm">
        <q-icon name="hub" size="md" class="q-mr-md" />

        <q-toolbar-title>
          <div class="text-weight-bold text-h6">Plataforma de Gestión SIP</div>
        </q-toolbar-title>
      </q-toolbar>
    </q-header>

    <q-page-container>
      <router-view />
    </q-page-container>
  </q-layout>
</template>

<script setup>
// Código limpio: Ya no necesitamos refs, ni listas de links, ni componentes externos.
</script>

<style scoped>
/* Por si quieres darle un toque extra a la barra */
.q-toolbar {
  min-height: 65px;
}
</style>
