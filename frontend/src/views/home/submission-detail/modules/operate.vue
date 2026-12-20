<script setup lang="ts">
import { reactive, ref, watch } from 'vue';
import { commentForQuestion } from '@/service/api/course';
import type { LatestSubmission, ProblemRef, Submission } from '@/service/api/types';

defineOptions({
  name: 'GradingDrawer'
});

const props = defineProps<{ problem: ProblemRef; submission: Submission | LatestSubmission | null }>();
const emit = defineEmits<{ submitted: [] }>();

const visible = defineModel<boolean>('visible', {
  default: false
});

const isSaving = ref(false);
const model = reactive({
  score: null as number | null,
  comment: '',
  stylescore: null as number | null,
  implescore: null as number | null
});

function closeDrawer() {
  visible.value = false;
}

async function handleSubmit() {
  if (!props.submission?.id) return;
  if (model.score === null) {
    window.$message?.error('Please input the score');
    return;
  }
  isSaving.value = true;
  const { error } = await commentForQuestion(props.problem, { ...model, submission_id: props.submission.id });
  isSaving.value = false;
  if (!error) {
    window.$message?.success('Update Success!');
    closeDrawer();
    emit('submitted');
  }
}

watch(visible, () => {
  if (visible.value && props.submission) {
    const { score, comment, stylescore, implescore } = props.submission;
    Object.assign(model, { score, comment: comment ?? '', stylescore, implescore });
  }
});
</script>

<template>
  <NDrawer v-model:show="visible" display-directive="show" :width="480">
    <NDrawerContent title="Comment" :native-scrollbar="false" closable>
      <NForm :model="model" label-placement="top">
        <NFormItem label="Score">
          <NInputNumber v-model:value="model.score" :min="0" :precision="0" placeholder="Please Input score" />
        </NFormItem>
        <NFormItem label="Comment">
          <NInput
            v-model:value="model.comment"
            type="textarea"
            :autosize="{ minRows: 3, maxRows: 15 }"
            placeholder="Please Input comment"
          />
        </NFormItem>
        <NFormItem label="AI Style Score (0-100, reference only, not counted)">
          <NInputNumber v-model:value="model.stylescore" :min="0" :max="100" :precision="0" clearable />
        </NFormItem>
        <NFormItem label="AI Implementation Score (0-100, reference only, not counted)">
          <NInputNumber v-model:value="model.implescore" :min="0" :max="100" :precision="0" clearable />
        </NFormItem>
      </NForm>
      <template #footer>
        <NSpace :size="16">
          <NButton @click="closeDrawer">Cancel</NButton>
          <NButton type="primary" :loading="isSaving" @click="handleSubmit">Update</NButton>
        </NSpace>
      </template>
    </NDrawerContent>
  </NDrawer>
</template>
