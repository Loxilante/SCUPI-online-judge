<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { VMarkdownView } from 'vue3-markdown';
import 'vue3-markdown/dist/style.css';
import AceEditor from '@/components/custom/aceEditor.vue';
import type { ProblemView, UploadedImage } from '@/hooks/problem/useResolve';
import type { CodeAnswer } from '@/utils/answer';

const props = defineProps<{ item: ProblemView; imageList: UploadedImage[]; code: CodeAnswer | null }>();

const mode = computed(() => (props.code?.language === 'java' ? 'java' : 'c_cpp'));
const activeFile = ref('');
/** 切换提交后重新创建编辑器，编辑器只在创建时读取内容 */
const version = ref(0);

watch(
  () => props.code,
  code => {
    version.value += 1;
    activeFile.value = code?.files[0]?.name ?? '';
  },
  { immediate: true }
);
</script>

<template>
  <div class="code">
    <div class="left" :style="{ width: '500px' }">
      <VMarkdownView :content="props.item.stem" mode="light" />
      <div class="images">
        <img v-for="img in props.imageList" :key="img.id" class="img" :src="img.file" />
      </div>
      <div v-for="(item, index) in props.item.content_problem" :key="index" class="item">
        <VMarkdownView :content="item.question" mode="light" />
      </div>
    </div>
    <div class="right" :style="{ width: 'calc(100% - 500px)' }">
      <NTabs
        v-if="props.code"
        :key="version"
        v-model:value="activeFile"
        style="height: 100%"
        type="card"
        tab-style="min-width: 80px;"
      >
        <NTabPane v-for="(file, index) in props.code.files" :key="file.name" style="height: 100%" :name="file.name">
          <div class="editorItem">
            <AceEditor
              :value="[{ question: file.content }]"
              :just-for-code="true"
              :mode="mode"
              :disabled="true"
              :id-key="`-view-${version}-${index}`"
              width="100%"
              height="calc(100% - 28px)"
            />
          </div>
        </NTabPane>
      </NTabs>
    </div>
  </div>
</template>

<style scoped>
.code {
  display: flex;
  flex: 1;
  min-height: 0;
  margin-top: 10px;
}

.left,
.right,
.editorItem,
.editorItem > div {
  height: 100%;
}

.left {
  width: 350px;
  margin-right: 20px;
  overflow-y: auto;
}

.editorItem {
  margin-top: 12px;
}
</style>
