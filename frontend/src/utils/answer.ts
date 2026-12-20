/**
 * 题面与答案的存储格式，对应后端的 backend/assignment/answers.py
 *
 * - 编程题提交：{"language": "cpp", "files": [{"name": "main.cpp", "content": "..."}]}
 * - 选择题、简答题的答案：{"answers": ["选项文本", null]}，null 表示未选中
 * - 题面：{"stem": "题干", "items": ["选项或小题"]}
 *
 * 旧数据使用 <-&...&-> 分隔符拼接，这里只保留读取支持。
 */

export type Language = 'cpp' | 'java';

export interface CodeFile {
  name: string;
  content: string;
}

export interface CodeAnswer {
  language: Language;
  files: CodeFile[];
}

export interface Stem {
  stem: string;
  items: string[];
}

const LEGACY_BLOCK = /<-&([\s\S]*?)&->/g;
const LEGACY_STEM = /\^stem([\s\S]*)stem\$/;

function parseJson(raw: string, key: string) {
  if (!raw.trimStart().startsWith('{')) return null;
  try {
    const data = JSON.parse(raw);
    return key in data ? data : null;
  } catch {
    return null;
  }
}

function parseLegacyBlocks(raw: string) {
  return [...raw.matchAll(LEGACY_BLOCK)].map(match => match[1]);
}

export function serializeCode(answer: CodeAnswer) {
  return JSON.stringify(answer);
}

export function parseCode(raw: string): CodeAnswer {
  const data = parseJson(raw, 'files');
  if (data) return data;

  const [language, ...blocks] = parseLegacyBlocks(raw);
  const files: CodeFile[] = [];
  for (let index = 0; index + 1 < blocks.length; index += 2) {
    files.push({ name: blocks[index], content: blocks[index + 1] });
  }
  return { language: language === 'java' ? 'java' : 'cpp', files };
}

export function serializeAnswers(answers: (string | null)[]) {
  return JSON.stringify({ answers });
}

export function parseAnswers(raw: string | null | undefined): (string | null)[] {
  if (!raw) return [];
  return parseJson(raw, 'answers')?.answers ?? parseLegacyBlocks(raw);
}

export function serializeStem(content: Stem) {
  return JSON.stringify(content);
}

export function parseStem(raw: string): Stem {
  const data = parseJson(raw, 'stem');
  if (data) return data;

  const stem = raw.match(LEGACY_STEM)?.[1] ?? '';
  const items = raw.replace(LEGACY_STEM, '').replace('<-&', '').replace('&->', '');
  return { stem, items: items ? items.split('|') : [] };
}
