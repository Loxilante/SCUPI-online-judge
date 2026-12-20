<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useCourseRoute } from '@/hooks/common/course-route';
import { type ProblemView, type UploadedImage, useResolve } from '@/hooks/problem/useResolve';
import { getProblemDetail } from '@/service/api/course';
import Code from './modules/Code.vue';
import Description from './modules/Description.vue';

const { problemRef } = useCourseRoute();
const { handleProblemDetail, getImageList } = useResolve();

const isLoading = ref(true);
const imageList = ref<UploadedImage[]>([]);
const model = ref<ProblemView | null>(null);

async function getData() {
  isLoading.value = true;
  const { data } = await getProblemDetail(problemRef.value);
  if (data?.length) {
    // 作业截止后接口会返回标准答案，答题页面不显示
    const view = handleProblemDetail(data[0], null);
    view.content_problem.forEach(item => {
      item.question = item.question.split('，__')[0];
    });
    model.value = view;
  }
  isLoading.value = false;
}

/** 只更新得分，保留正在填写的答案 */
async function refreshScore() {
  const { data } = await getProblemDetail(problemRef.value);
  if (data?.length && model.value) {
    model.value.score_get = data[0].score_get;
  }
}

onMounted(async () => {
  getData();
  imageList.value = await getImageList(problemRef.value);
});
</script>

<template>
  <div class="flex-vertical-stretch gap-16px overflow-hidden <sm:overflow-auto">
    <div v-if="isLoading" class="loading-container">
      <NSpin size="large" />
    </div>
    <NCard
      v-else-if="model"
      :title="`${model.title} Score:${model.score_get}/${model.score}`"
      :bordered="false"
      size="small"
      class="card-wrapper sm:flex-1-hidden"
    >
      <Code
        v-if="model.type === 'programming'"
        :problem="problemRef"
        :item="model"
        :image-list="imageList"
        @submitted="refreshScore"
      />
      <Description v-else :problem="problemRef" :item="model" :image-list="imageList" @submitted="refreshScore" />
    </NCard>
    <div v-else class="empty-container">
      <NEmpty description="Unable to load the problem, please refresh the webpage." />
    </div>
  </div>
</template>

<style lang="scss" scoped>
:deep(.n-card-header__main) {
  font-size: 30px;
  color: #6941c6 !important;
}
.flex-vertical-stretch :deep(.n-card__content) {
  flex: auto;
  height: calc(100% - 50px);
}
.loading-container,
.empty-container {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  background-color: #fff;
  border-radius: 8px;
}
</style>
