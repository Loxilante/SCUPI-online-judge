import { computed } from 'vue';
import { useRoute } from 'vue-router';
import type { HomeworkRef, ProblemRef } from '@/service/api/types';

/** 当前页面地址中的课程、作业和题目 */
export function useCourseRoute() {
  const route = useRoute();

  const read = (key: string) => {
    const value = route.query[key];
    return typeof value === 'string' ? value : '';
  };

  const courseName = computed(() => read('course_name'));
  const homeworkName = computed(() => read('homework_name'));
  const username = computed(() => read('username'));
  const firstName = computed(() => read('first_name'));

  const homeworkRef = computed<HomeworkRef>(() => ({
    course_name: courseName.value,
    homework_name: homeworkName.value
  }));
  const problemRef = computed<ProblemRef>(() => ({ ...homeworkRef.value, id: Number(read('problemId')) }));

  return { courseName, homeworkName, username, firstName, homeworkRef, problemRef };
}
