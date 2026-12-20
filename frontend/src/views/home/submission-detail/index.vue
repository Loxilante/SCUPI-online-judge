<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import dayjs from 'dayjs';
import { useBoolean } from '@sa/hooks';
import { useCourseRoute } from '@/hooks/common/course-route';
import { type UploadedImage, useResolve } from '@/hooks/problem/useResolve';
import { getCourseUsers, getProblemDetail, removeSubmission, viewSubmissionRecord } from '@/service/api/course';
import type { Problem, Submission } from '@/service/api/types';
import { useAuthStore } from '@/store/modules/auth';
import { hasPermission } from '@/store/modules/auth/shared';
import { $t } from '@/locales';
import { parseCode } from '@/utils/answer';
import Code from './modules/Code.vue';
import Description from './modules/Description.vue';
import GradingDrawer from './modules/operate.vue';

const { courseName, problemRef, username: routeUsername } = useCourseRoute();
const authStore = useAuthStore();
const { handleProblemDetail, getImageList } = useResolve();
const { bool: drawerVisible, setTrue: openDrawer } = useBoolean();

const users = ref<{ label: string; value: string }[]>([]);
const curUsername = ref<string>(routeUsername.value || authStore.userInfo.username);
const imageList = ref<UploadedImage[]>([]);

const problem = ref<Problem | null>(null);
const submissions = ref<Submission[]>([]);
const selected = ref(0);

const submission = computed<Submission | null>(() => submissions.value[selected.value] ?? null);
const submissionOptions = computed(() =>
  submissions.value.map((item, index) => ({
    value: index,
    label: `submit time:${dayjs(item.submit_time).format('YYYY-MM-DD HH:mm:ss')}`
  }))
);

/** 题目与所选提交中填写的答案 */
const view = computed(() => problem.value && handleProblemDetail(problem.value, submission.value?.content_answer ?? ''));
const code = computed(() => submission.value && parseCode(submission.value.content_answer));

async function getData() {
  const username = curUsername.value;
  const [problems, records] = await Promise.all([
    getProblemDetail(problemRef.value),
    viewSubmissionRecord(problemRef.value, username)
  ]);
  // 等待期间切换了学生
  if (username !== curUsername.value) return;

  problem.value = problems.data?.[0] ?? null;
  submissions.value = records.data ?? [];
  selected.value = 0;
}

/** 切换到上一个或下一个学生 */
function moveUser(offset: number) {
  const index = users.value.findIndex(item => item.value === curUsername.value);
  const target = users.value[index + offset];
  if (index < 0 || !target) return;
  curUsername.value = target.value;
  getData();
}

async function handleDelete() {
  if (!submission.value) return;
  const { error } = await removeSubmission(problemRef.value, submission.value.id);
  if (!error) getData();
}

onMounted(async () => {
  getData();
  getImageList(problemRef.value).then(images => {
    imageList.value = images;
  });
  if (hasPermission('level2')) {
    const { data } = await getCourseUsers(courseName.value);
    users.value = (data ?? []).map(item => ({ label: `${item.first_name} ${item.username}`, value: item.username }));
  }
});
</script>

<template>
  <div class="flex-vertical-stretch gap-16px overflow-hidden <sm:overflow-auto">
    <NCard :title="problem?.title" :bordered="false" size="small" class="card-wrapper sm:flex-1-hidden">
      <div class="header">
        <div class="header-cont">
          <span v-p="'level2'" class="arrow" @click="moveUser(-1)">
            <SvgIcon class="icons" icon="teenyicons:left-solid" />
          </span>
          <NSelect
            v-model:value="curUsername"
            v-p="'level2'"
            class="select"
            filterable
            :options="users"
            @update:value="getData"
          />
          <span v-p="'level2'" class="arrow" @click="moveUser(1)">
            <SvgIcon class="icons" icon="teenyicons:right-solid" />
          </span>
          <template v-if="submission">
            <span class="score">Score:{{ submission.score ?? '-' }}/{{ problem?.score }}</span>
            <span v-if="submission.stylescore !== null || submission.implescore !== null" class="ai-score">
              AI reference, not counted: Style {{ submission.stylescore ?? '-' }}/100, Implementation
              {{ submission.implescore ?? '-' }}/100
            </span>
            <NTag v-if="submission.status !== 'done'" class="tag" type="warning">{{ submission.status }}</NTag>
            <NSelect v-model:value="selected" class="select" :options="submissionOptions" />
            <NButton v-p="'level2'" class="action" type="warning" @click="openDrawer">Comment</NButton>
            <NPopconfirm positive-text="Ok" negative-text="Cancel" @positive-click="handleDelete">
              <template #trigger>
                <NButton v-p="'level2'" class="action" type="error">Delete</NButton>
              </template>
              {{ $t('common.confirmDelete') }}
            </NPopconfirm>
          </template>
          <span v-else class="score">No submission</span>
          <NButton class="action" @click="getData">{{ $t('common.refresh') }}</NButton>
        </div>
        <div class="header-comment">Comment：{{ submission?.comment }}</div>
      </div>
      <template v-if="view">
        <Code v-if="view.type === 'programming'" :item="view" :image-list="imageList" :code="code" />
        <Description v-else :item="view" :image-list="imageList" />
      </template>
    </NCard>
    <GradingDrawer
      v-model:visible="drawerVisible"
      :problem="problemRef"
      :submission="submission"
      @submitted="getData"
    />
  </div>
</template>

<style lang="scss" scoped>
.header {
  background-color: #7f56d9;
  border-radius: 5px;
  box-shadow: 1px 1px 12px rgba(0, 0, 0, 0.6);
  margin-bottom: 8px;
  padding: 10px;
}
.header-cont {
  display: flex;
  align-items: center;
  min-height: 70px;
}
.header-comment {
  color: #fff;
  max-height: 30vh;
  overflow-y: auto;
  white-space: pre-wrap;
}
.arrow {
  display: inline-flex;
  width: 30px;
  height: 24px;
  align-items: center;
  cursor: pointer;
}
.icons {
  color: #fff;
  margin-right: 5px;
}
.score {
  flex-shrink: 0;
  margin-right: 16px;
  font-weight: bold;
  font-size: 16px;
  color: #fff;
}
.ai-score {
  margin-right: 16px;
  font-size: 12px;
  color: #fff;
}
.tag {
  margin-right: 8px;
}
.action {
  margin-left: 8px;
  color: #fff;
}
.select {
  width: 220px;
  background-color: transparent;
  color: #fff;
  margin-right: 8px;
}
.flex-vertical-stretch :deep(.n-card__content) {
  display: flex;
  flex-direction: column;
  flex: auto;
  height: calc(100% - 50px);
}
</style>
