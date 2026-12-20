<script setup lang="tsx">
/* eslint-disable */
import { ref } from 'vue';
import { RouterLink } from 'vue-router';
import { getHomeworkRecords } from '@/service/api';
import type { StudentScore } from '@/service/api/types';
import { useAppStore } from '@/store/modules/app';
import { useTable } from '@/hooks/common/table';
import { useCourseRoute } from '@/hooks/common/course-route';
import { $t } from '@/locales';
import { NButton } from 'naive-ui';
const appStore = useAppStore();
const { homeworkRef } = useCourseRoute();
const { columns, filteredColumns, data, loading, getData } = useTable<
  any,
  typeof getHomeworkRecords,
  'index' | 'operate'
>({
  apiFn: getHomeworkRecords,
  transformer: res => {
    const list: any = res.data || [];
    return {
      data: list,
      pageNum: 1,
      pageSize: 10,
      total: list.length
    };
  },
  apiParams: homeworkRef.value,
  columns: () => [
    {
      key: 'first_name',
      title: 'Name',
      align: 'center'
    },
    {
      key: 'username',
      title: 'ID',
      align: 'center'
    },
    {
      key: 'score',
      title: 'Score',
      align: 'center'
    },
    {
      key: 'operate',
      title: $t('common.operate'),
      align: 'center',
      width: 150,
      render: (row: any) => (
        <div class="flex-center">
          <RouterLink to={{ path: '/home/homework-records-detail', query: studentQuery(row) }}>
            <NButton type="primary" ghost size="small">
              {'Detail'}
            </NButton>
          </RouterLink>
        </div>
      )
    }
  ]
});
const checkedRowKeys = ref<string[]>([]);

function studentQuery({ username, first_name }: StudentScore) {
  return { ...homeworkRef.value, username, first_name };
}
</script>

<template>
  <div class="flex-vertical-stretch gap-16px overflow-hidden <sm:overflow-auto">
    <NCard title="Course Records" :bordered="false" size="small" class="card-wrapper sm:flex-1-hidden">
      <template #header-extra>
        <TableHeaderOperation
          v-model:columns="filteredColumns"
          :disabled-delete="checkedRowKeys.length === 0"
          :loading="loading"
          :disabledAdd="true"
          @refresh="getData"
        />
      </template>
      <NDataTable
        v-model:checked-row-keys="checkedRowKeys"
        :columns="columns"
        :data="data"
        size="small"
        :flex-height="!appStore.isMobile"
        :scroll-x="640"
        :loading="loading"
        :row-key="item => item.id"
        class="sm:h-full"
      />
    </NCard>
  </div>
</template>

<style scoped></style>
