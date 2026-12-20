<script setup lang="ts">
import { VMarkdownView } from 'vue3-markdown';
import 'vue3-markdown/dist/style.css';
import { type ProblemView, type UploadedImage, useResolve } from '@/hooks/problem/useResolve';

const props = defineProps<{ item: ProblemView; imageList: UploadedImage[] }>();
const { mapping } = useResolve();
</script>

<template>
  <div class="code">
    <VMarkdownView :content="props.item.stem" mode="light" />
    <div class="images">
      <img v-for="img in props.imageList" :key="img.id" class="img" :src="img.file" />
    </div>
    <div v-if="props.item.type === 'text'">
      <div v-for="(item, index) in props.item.content_problem" :key="index" class="item">
        <p class="item-span">
          {{ item.question }}，
          <NInput type="textarea" :value="item.answer" readonly size="small" placeholder="" class="input" />
        </p>
      </div>
    </div>
    <div v-if="props.item.type === 'choice'">
      <div v-for="(item, index) in props.item.content_problem" :key="index" class="item">
        <NCheckbox disabled :checked="item.checked" class="item-span">
          {{ mapping[index] }}. {{ item.question }}
        </NCheckbox>
      </div>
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
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

.img {
  display: block;
  width: 200px;
  margin-top: 10px;
  margin-bottom: 10px;
}
</style>
