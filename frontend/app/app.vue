<template>
  <NuxtLoadingIndicator color="#72dcc9" />
  <NuxtLayout>
    <NuxtPage :page-key="(route) => route.path" />
  </NuxtLayout>
</template>
