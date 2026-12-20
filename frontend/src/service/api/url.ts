import type { HomeworkRef } from './types';

/** 课程名、作业名由用户填写，可能含有空格、# 等字符，拼接路径时必须编码 */
function buildPath(...segments: (string | number)[]) {
  return `/${segments.map(segment => encodeURIComponent(segment)).join('/')}/`;
}

export function userUrl(username: string) {
  return buildPath('home', 'user', username);
}

export function courseUrl(courseName: string, ...rest: (string | number)[]) {
  return buildPath('home', courseName, ...rest);
}

export function homeworkUrl(homework: HomeworkRef, ...rest: (string | number)[]) {
  return buildPath('home', homework.course_name, homework.homework_name, ...rest);
}
