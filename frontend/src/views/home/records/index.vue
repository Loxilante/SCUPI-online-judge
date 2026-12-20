<script setup lang="tsx">
/* eslint-disable */
import { ref } from 'vue';
import { RouterLink } from 'vue-router';
import { useBoolean } from '@sa/hooks';
import { getQuestionRecords } from '@/service/api';
import { useAppStore } from '@/store/modules/app';
import { useTable } from '@/hooks/common/table';
import { useCourseRoute } from '@/hooks/common/course-route';
import { $t } from '@/locales';
//@ts-ignore
import MenuOperateDrawer from '@/views/home/submission-detail/modules/operate.vue';
import { NButton } from 'naive-ui';
const appStore = useAppStore();
const { bool: drawerVisible, setTrue: openDrawer } = useBoolean();
const { problemRef } = useCourseRoute();

function handleEdit(row:any) {
  editingData.value = row;
  openDrawer();
}
const { columns, filteredColumns, data, loading, getData } = useTable<
  any,
  typeof getQuestionRecords,
  'index' | 'operate'
>({
  apiFn: getQuestionRecords,
  transformer: res => {
    const list: any = res.data || [];
    return {
      data: list,
      pageNum: 1,
      pageSize: 10,
      total: list.length
    };
  },
  apiParams: problemRef.value,
  columns: () => [
    {
      key: 'first_name',
      title: 'Name',
      width: 100,
      align: 'center'
    },
    {
      key: 'username',
      title: 'ID',
      width: 150,
      align: 'center'
    },
    {
      key: 'score',
      title: 'Score',
      width: 60,
      align: 'center'
    },
    {
      key: 'stylescore',
      title: 'AI Style',
      width: 60,
      align: 'center'
    },
    {
      key: 'implescore',
      title: 'AI Implementation',
      width: 80,
      align: 'center'
    },
    {
      key: 'status',
      title: 'Status',
      width: 80,
      align: 'center'
    },
    {
      key: 'operate',
      title: $t('common.operate'),
      align: 'center',
      width: 150,
      render: (row: any) => (
        <div class="flex-center justify-end gap-8px">
          <NButton disabled={!row.id} onClick={()=>{
            handleEdit(row)
          }} type="primary" ghost size="small">
            {'Comment'}
          </NButton>
          <RouterLink to={{ path: '/home/submission-detail', query: submissionQuery(row.username) }}>
            <NButton type="primary" ghost size="small">
              {'Submission Detail'}
            </NButton>
          </RouterLink>
        </div>
      )
    }
  ]
});
function submissionQuery(username: string) {
  const { id, ...homework } = problemRef.value;
  return { ...homework, problemId: id, username };
}

const checkedRowKeys = ref<string[]>([]);

/** the editing row data */
const editingData = ref<any>(null);
</script>

<template>
  <div class="flex-vertical-stretch gap-16px overflow-hidden <sm:overflow-auto">
    <NCard title="Class Submissions" :bordered="false" size="small" class="card-wrapper sm:flex-1-hidden">
      <template #header-extra>
        <TableHeaderOperation v-model:columns="filteredColumns" :disabled-delete="checkedRowKeys.length === 0"
          :loading="loading" @refresh="getData" />
      </template>
      <NDataTable v-model:checked-row-keys="checkedRowKeys" :columns="columns" :data="data" size="small"
        :flex-height="!appStore.isMobile" :scroll-x="900" :loading="loading" :row-key="item => item.id"
        class="sm:h-full" />
      <MenuOperateDrawer v-model:visible="drawerVisible" :problem="problemRef" :submission="editingData"
        @submitted="getData" />
    </NCard>
  </div>
</template>

<style scoped></style>
