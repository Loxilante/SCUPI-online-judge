<script setup lang="ts">
import { computed, h, ref } from 'vue';
import { useDialog, useMessage } from 'naive-ui';
import { VMarkdownView } from 'vue3-markdown';
import 'vue3-markdown/dist/style.css';
import AceEditor from '@/components/custom/aceEditor.vue';
import { usePolling } from '@/hooks/problem/usePolling';
import type { ProblemView, UploadedImage } from '@/hooks/problem/useResolve';
import { codeSubmit, getCodeRun, getSubmissionResult, runcode } from '@/service/api/course';
import type { ProblemRef, SubmissionResult } from '@/service/api/types';
import { serializeCode } from '@/utils/answer';

/** 编辑器的语言模式 */
type EditorMode = 'c_cpp' | 'java';

interface Panel {
  id: number;
  label: string;
  /** 编辑器的内容，未编辑过时为空数组 */
  code: { question: string }[];
}

const props = defineProps<{ problem: ProblemRef; item: ProblemView; imageList: UploadedImage[] }>();
const emit = defineEmits<{ submitted: [] }>();

const message = useMessage();
const dialog = useDialog();
const { poll } = usePolling();

const MAX_FILES = 10;
const defaultFileNames: Record<EditorMode, string> = { c_cpp: 'main.cpp', java: 'Main.java' };

// ---------- 代码文件 ----------

let nextPanelId = 0;
function createPanel(label: string): Panel {
  nextPanelId += 1;
  return { id: nextPanelId, label, code: [] };
}

const mode = ref<EditorMode>('c_cpp');
const panels = ref<Panel[]>([createPanel(defaultFileNames.c_cpp)]);
const activePanel = ref(panels.value[0].id);

const addable = computed(() => ({ disabled: panels.value.length >= MAX_FILES }));
const closable = computed(() => panels.value.length > 1);

function setMode(value: EditorMode) {
  if (value === mode.value) return;
  const previousName = defaultFileNames[mode.value];
  mode.value = value;
  panels.value.forEach(panel => {
    if (panel.label === previousName) panel.label = defaultFileNames[value];
  });
}

function closePanel(id: number) {
  const index = panels.value.findIndex(panel => panel.id === id);
  if (index < 0) return;
  panels.value.splice(index, 1);
  if (id === activePanel.value) {
    activePanel.value = panels.value[Math.min(index, panels.value.length - 1)].id;
  }
}

/** 正在重命名的文件，为 null 时表示新建 */
const renaming = ref<Panel | null>(null);
const fileName = ref('');
const fileNameVisible = ref(false);

function editFileName(panel: Panel | null) {
  renaming.value = panel;
  fileName.value = panel?.label ?? '';
  fileNameVisible.value = true;
}

function handleTabDoubleClick(event: MouseEvent) {
  const target = event.target as HTMLElement;
  if (!target.className.includes('n-tabs-tab__label')) return;
  const panel = panels.value.find(item => item.label === target.textContent);
  if (panel) editFileName(panel);
}

function confirmFileName() {
  const name = fileName.value.trim();
  if (!name) {
    message.error('File name is empty');
    return false;
  }
  if (panels.value.some(panel => panel.label === name && panel !== renaming.value)) {
    message.error('File name already exists');
    return false;
  }
  if (renaming.value) {
    renaming.value.label = name;
  } else {
    const panel = createPanel(name);
    panels.value.push(panel);
    activePanel.value = panel.id;
  }
  return true;
}

/** 收集所有文件，忽略没有内容的文件。没有任何代码时返回 null */
function collectCode() {
  const files = panels.value
    .map(panel => ({ name: panel.label, content: panel.code[0]?.question ?? '' }))
    .filter(file => file.content);
  if (!files.length) {
    message.error('Please enter your code first');
    return null;
  }
  return serializeCode({ language: mode.value === 'java' ? 'java' : 'cpp', files });
}

// ---------- 预运行 ----------

const spaceLimit = ref('65536');
const timeLimit = ref('1000');
const commandLineArguments = ref('');
const standardInput = ref('');
const standardOutput = ref('');
const isRunning = ref(false);

async function preTest() {
  const code = collectCode();
  if (!code) return;

  isRunning.value = true;
  standardOutput.value = 'Running...';
  standardOutput.value = await runOnce(code);
  isRunning.value = false;
}

async function runOnce(code: string) {
  const { data, error } = await runcode({
    code,
    space_limit: Number(spaceLimit.value),
    time_limit: Number(timeLimit.value),
    command_line_arguments: commandLineArguments.value,
    standard_input: standardInput.value
  });
  if (error) return '';

  const result = await poll(
    () => getCodeRun(data.id),
    run => run.status === 'pending'
  );
  if (!result) return '';
  if (result.status === 'pending') return 'The judge is busy, please try again later.';

  const usage = [`exit code: ${result.return_value ?? '-'}`];
  if (result.run_time !== null) usage.push(`time: ${result.run_time}`);
  if (result.run_space !== null) usage.push(`memory: ${result.run_space}`);
  return `${result.output}\n\n[${usage.join(', ')}]`;
}

// ---------- 提交 ----------

const isSubmitting = ref(false);

const isJudging = ({ status }: SubmissionResult) => status === 'pending' || status === 'judging';

async function handleSubmit() {
  const code = collectCode();
  if (!code) return;

  isSubmitting.value = true;
  const { data, error } = await codeSubmit(props.problem, code);
  if (!error) {
    message.success('Submitted, waiting for the result');
    const result = await poll(() => getSubmissionResult(props.problem, data.submission_id), isJudging);
    if (result) showResult(result);
  }
  isSubmitting.value = false;
}

function showResult(result: SubmissionResult) {
  if (isJudging(result)) {
    message.warning('The judge is busy. Check the result later in Submission History.');
    return;
  }
  emit('submitted');

  const lines = [result.comment ?? ''];
  if (result.status === 'reviewing') {
    lines.push('AI review is in progress. Check it later in Submission History.');
  }
  dialog.create({
    title: result.status === 'error' ? 'Judge failed, please submit again' : `Score: ${result.score}/${props.item.score}`,
    content: () => h('div', { style: 'white-space: pre-wrap; max-height: 60vh; overflow: auto' }, lines.join('\n\n')),
    positiveText: 'OK'
  });
}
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
        v-model:value="activePanel"
        style="height: 100%"
        type="card"
        :addable="addable"
        :closable="closable"
        tab-style="min-width: 80px;"
        @dblclick="handleTabDoubleClick"
        @close="closePanel"
        @add="editFileName(null)"
      >
        <NTabPane v-for="panel in panels" :key="panel.id" style="height: 100%" :name="panel.id" :tab="panel.label">
          <div class="editorItem">
            <AceEditor
              v-model:value="panel.code"
              :just-for-code="true"
              :mode="mode"
              :id-key="`-edit-${panel.id}`"
              width="100%"
              height="100%"
              @change="setMode"
            />
          </div>
        </NTabPane>
      </NTabs>
      <div class="buttonGroup">
        <div class="button-flex">
          <NFormItem label-placement="left" label="Space (KB)" class="button-input">
            <NInput v-model:value="spaceLimit" />
          </NFormItem>
          <NFormItem label-placement="left" label="Time (ms)" class="button-input">
            <NInput v-model:value="timeLimit" />
          </NFormItem>
          <NFormItem label-placement="left" label="Comm Args" class="button-input">
            <NInput v-model:value="commandLineArguments" placeholder="command_line_arguments" />
          </NFormItem>
          <NFormItem label-placement="left" label="Input" class="button-input">
            <NInput v-model:value="standardInput" type="textarea" placeholder="Please Enter Input" />
          </NFormItem>
          <NFormItem label-placement="left" label="Output" class="button-input">
            <NInput :value="standardOutput" readonly type="textarea" placeholder="" />
          </NFormItem>
        </div>
        <div class="submit-btns">
          <NButton class="submit-btn" type="success" :loading="isRunning" :disabled="isRunning" @click="preTest">
            Pretest
          </NButton>
          <NButton type="primary" :loading="isSubmitting" :disabled="isSubmitting" @click="handleSubmit">Submit</NButton>
        </div>
      </div>
    </div>
    <NModal
      v-model:show="fileNameVisible"
      preset="dialog"
      title="Code FileName"
      positive-text="Confirm"
      negative-text="Cancel"
      @positive-click="confirmFileName"
    >
      <NInput v-model:value="fileName" placeholder="Please Input Code FileName" />
    </NModal>
  </div>
</template>

<style scoped>
.code {
  display: flex;
  height: calc(100% - 130px);
  overflow-y: auto;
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

.right {
  overflow-y: hidden;
}

.editorItem {
  margin-top: 12px;
}

.button-flex {
  display: flex;
  align-items: center;
}

.buttonGroup {
  position: fixed;
  padding-right: 20px;
  right: 0;
  width: 100%;
  height: 120px;
  display: flex;
  align-items: center;
  bottom: 0;
  z-index: 200;
  background-color: #fff;
  justify-content: flex-end;
  box-shadow: 1px 1px 12px rgba(0, 0, 0, 0.2);
}

.button-input {
  margin-right: 20px;
  width: 200px;
  display: flex;
  align-items: center;
}

.submit-btns {
  display: flex;
}

.submit-btn {
  margin-right: 64px;
}

.right :deep(.n-tabs-nav) {
  overflow-x: auto;
}

.right :deep(.n-tabs-nav-scroll-content) {
  display: flex;
  flex-wrap: nowrap;
}
</style>
