<script setup lang="ts">
import { ref } from 'vue';
import { useMessage } from 'naive-ui';
import { VMarkdownView } from 'vue3-markdown';
import 'vue3-markdown/dist/style.css';
import { type ProblemView, type UploadedImage, resolveAnswers, useResolve } from '@/hooks/problem/useResolve';
import { codeSubmit } from '@/service/api/course';
import type { ProblemRef } from '@/service/api/types';

const props = defineProps<{ problem: ProblemRef; item: ProblemView; imageList: UploadedImage[] }>();
const emit = defineEmits<{ submitted: [] }>();

const message = useMessage();
const { mapping } = useResolve();
const isSubmitting = ref(false);

async function handleSubmit() {
  isSubmitting.value = true;
  const { error } = await codeSubmit(props.problem, resolveAnswers(props.item.type, props.item.content_problem));
  isSubmitting.value = false;
  if (!error) {
    message.success('submit success!');
    emit('submitted');
  }
}
</script>

<!-- eslint-disable vue/no-mutating-props -->
<template>
  <div style="height: 100%">
    <div class="code">
      <div>
        <VMarkdownView :content="props.item.stem" mode="light" />
        <div class="images">
          <img v-for="img in props.imageList" :key="img.id" class="img" :src="img.file" />
        </div>
        <div v-if="props.item.type === 'text'">
          <div v-for="(item, index) in props.item.content_problem" :key="index" class="item">
            <p class="item-span">
              {{ item.question }}，
              <NInput
                v-model:value="item.answer"
                type="textarea"
                size="small"
                placeholder="Please Input Answer"
                class="input"
              />
            </p>
          </div>
        </div>
        <div v-if="props.item.type === 'choice'">
          <div v-for="(item, index) in props.item.content_problem" :key="index" class="item">
            <NCheckbox v-model:checked="item.checked" class="item-span">
              {{ mapping[index] }}. {{ item.question }}
            </NCheckbox>
          </div>
        </div>
      </div>
    </div>
    <div class="submit-btns">
      <NButton type="primary" :loading="isSubmitting" :disabled="isSubmitting" @click="handleSubmit">Submit</NButton>
    </div>
  </div>
</template>

<style scoped>
.item-span {
  display: flex;
  font-size: 14px;
  padding-bottom: 8px;
  color: #666;
}

.input {
  width: 700px;
}

.code {
  height: calc(100% - 40px);
  overflow-y: auto;
}

.img {
  display: block;
  width: 200px;
  margin-top: 10px;
  margin-bottom: 10px;
}

.submit-btns {
  display: flex;
  justify-content: flex-end;
}
</style>
