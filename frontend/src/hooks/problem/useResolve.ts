import { viewImage } from '@/service/api';
import type { Problem, ProblemRef, ProblemType } from '@/service/api/types';
import { baseURL } from '@/service/request';
import { parseAnswers, parseStem, serializeAnswers, serializeStem } from '@/utils/answer';

/** 简答题的小题，或选择题的选项 */
export interface ProblemItem {
  question: string;
  answer?: string;
  checked?: boolean;
}

/** 便于页面展示和编辑的题目 */
export type ProblemView = Omit<Problem, 'content_problem'> & {
  stem: string;
  content_problem: ProblemItem[];
};

export interface UploadedImage {
  id: number;
  name: string;
  /** 图片地址 */
  file: string;
  status: 'finished';
}

const mapping = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('');

/** 将学生或教师填写的答案转为提交格式 */
export function resolveAnswers(type: ProblemType, items: ProblemItem[]) {
  return serializeAnswers(
    items.map(item => {
      if (type === 'choice') return item.checked ? item.question : null;
      return item.answer ?? '';
    })
  );
}

export const useResolve = () => {
  /** 将编辑中的题目转为提交格式 */
  const resolveContentProblem = (type: ProblemType, items: ProblemItem[], stem: string) => {
    const isProgramming = type === 'programming';
    return {
      content_problem: serializeStem({ stem, items: isProgramming ? [] : items.map(item => item.question) }),
      non_programming_answer: isProgramming ? '' : resolveAnswers(type, items)
    };
  };

  /**
   * 解析题目
   *
   * @param answer 要显示的答案，默认为题目的标准答案
   */
  const handleProblemDetail = (problem: Problem, answer = problem.non_programming_answer): ProblemView => {
    const { stem, items } = parseStem(problem.content_problem);

    if (problem.type === 'programming') {
      const question = items.join('|').trim();
      return { ...problem, stem, content_problem: question ? [{ question }] : [] };
    }

    const answers = parseAnswers(answer);
    // 没有填写小题时也要留出一个作答的位置
    const content_problem = (items.length ? items : ['']).map((question, index) =>
      problem.type === 'choice'
        ? { question, checked: answers[index] === question }
        : { question, answer: answers[index] ?? '' }
    );
    return { ...problem, stem, content_problem };
  };

  const getImageList = async (problem: ProblemRef): Promise<UploadedImage[]> => {
    const { data } = await viewImage(problem);
    return (data ?? []).map(item => ({
      file: new URL(item.image, baseURL).href,
      name: item.name,
      id: item.id,
      status: 'finished'
    }));
  };

  return {
    resolveContentProblem,
    handleProblemDetail,
    mapping,
    getImageList
  };
};
