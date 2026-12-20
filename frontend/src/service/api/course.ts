import { request } from '../request';
import type {
  CodeRun,
  CodeRunForm,
  Course,
  CourseForm,
  GradeForm,
  Homework,
  HomeworkForm,
  HomeworkRef,
  LatestSubmission,
  Member,
  NewUser,
  PendingCodeRun,
  Problem,
  ProblemForm,
  ProblemImage,
  ProblemRef,
  ProblemScore,
  StudentScore,
  Submission,
  SubmissionResult,
  TestCase,
  User
} from './types';
import { courseUrl, homeworkUrl } from './url';

// ---------- 课程 ----------

export function getCourseList() {
  return request<Course[]>({ url: '/home/', method: 'get' });
}

export function addCourse(data: CourseForm) {
  return request({ url: '/home/', method: 'post', data });
}

export function updateCourse(course_name: string, data: CourseForm) {
  return request({ url: courseUrl(course_name, 'member'), method: 'put', data });
}

export function removeCourse(course_name: string) {
  return request({ url: '/home/', method: 'delete', data: { course_name } });
}

/** 课程中的所有成员，包括教师 */
export function getCourseUsers(course_name: string) {
  return request<Member[]>({ url: courseUrl(course_name, 'member'), method: 'get' });
}

// ---------- 作业 ----------

export function getHomeworkByCourse(data: { course_name: string }) {
  return request<Homework[]>({ url: courseUrl(data.course_name), method: 'get' });
}

export function addHomeworkToCourse(course_name: string, data: HomeworkForm) {
  return request({ url: courseUrl(course_name), method: 'post', data });
}

export function updateHomeworkToCourse(course_name: string, data: HomeworkForm) {
  return request({ url: courseUrl(course_name), method: 'put', data });
}

export function removeHomeworkToCourse(course_name: string, name: string) {
  return request({ url: courseUrl(course_name), method: 'delete', data: { name } });
}

// ---------- 题目 ----------

export function getProblemByHomework(homework: HomeworkRef) {
  return request<Problem[]>({ url: homeworkUrl(homework), method: 'get' });
}

export function getProblemDetail(problem: ProblemRef) {
  return request<Problem[]>({ url: homeworkUrl(problem), method: 'get', params: { problem_id: problem.id } });
}

export function addProblemByHomework(homework: HomeworkRef, data: ProblemForm[]) {
  return request<Problem[]>({ url: homeworkUrl(homework), method: 'post', data });
}

export function updateProblemByHomework(homework: HomeworkRef, data: ProblemForm[]) {
  return request<Problem[]>({ url: homeworkUrl(homework), method: 'put', data });
}

export function removeQuestion(problem: ProblemRef) {
  return request({ url: homeworkUrl(problem), method: 'delete', data: { delete_id: [problem.id] } });
}

export function uploadImage(problem: ProblemRef, image: File) {
  const data = new FormData();
  data.append('image', image);
  data.append('name', image.name);
  return request({
    url: homeworkUrl(problem, 'image', problem.id),
    method: 'post',
    data,
    // 默认的 application/json 会让 axios 把 FormData 转成 JSON
    headers: { 'Content-Type': 'multipart/form-data' }
  });
}

export function removeImage(problem: ProblemRef, image_id: number) {
  return request({
    url: homeworkUrl(problem, 'image', problem.id),
    method: 'delete',
    data: { image_id: [image_id] }
  });
}

export function viewImage(problem: ProblemRef) {
  return request<ProblemImage[]>({ url: homeworkUrl(problem, 'image', problem.id), method: 'get' });
}

// ---------- 测试用例 ----------

export function queryCodeCase(problem: ProblemRef) {
  return request<TestCase[]>({ url: homeworkUrl(problem, 'programming', problem.id), method: 'get' });
}

export function createCodeCase(problem: ProblemRef, data: TestCase[]) {
  return request<TestCase[]>({ url: homeworkUrl(problem, 'programming', problem.id), method: 'post', data });
}

export function updateCodeCase(problem: ProblemRef, data: TestCase[]) {
  return request<TestCase[]>({ url: homeworkUrl(problem, 'programming', problem.id), method: 'put', data });
}

export function removeCodeCase(problem: ProblemRef, delete_id: number) {
  return request({
    url: homeworkUrl(problem, 'programming', problem.id),
    method: 'delete',
    data: { delete_id: [delete_id] }
  });
}

// ---------- 提交与判题 ----------

/** 预运行代码。返回运行 id，结果用 getCodeRun 查询 */
export function runcode(data: CodeRunForm) {
  return request<PendingCodeRun>({ url: '/runcode/', method: 'post', data });
}

export function getCodeRun(id: string) {
  return request<CodeRun>({ url: `/runcode/${id}/`, method: 'get' });
}

/** 提交答案。编程题返回时尚未判题，结果用 getSubmissionResult 查询 */
export function codeSubmit(problem: ProblemRef, content_answer: string) {
  return request<SubmissionResult>({
    url: homeworkUrl(problem, 'submit'),
    method: 'post',
    data: { id: problem.id, content_answer }
  });
}

export function getSubmissionResult(homework: HomeworkRef, submission_id: number) {
  return request<SubmissionResult>({ url: homeworkUrl(homework, 'submission', submission_id), method: 'get' });
}

/** 某位学生在一道题目上的全部提交 */
export function viewSubmissionRecord(problem: ProblemRef, username: string) {
  return request<Submission[]>({ url: homeworkUrl(problem, problem.id, username), method: 'get' });
}

/** 所有成员在一道题目上的最新提交 */
export function getQuestionRecords(problem: ProblemRef) {
  return request<LatestSubmission[]>({ url: homeworkUrl(problem, problem.id, 'all'), method: 'get' });
}

export function commentForQuestion(problem: ProblemRef, data: GradeForm) {
  return request({ url: homeworkUrl(problem, problem.id), method: 'put', data });
}

export function removeSubmission(problem: ProblemRef, submission_id: number) {
  return request({ url: homeworkUrl(problem, problem.id), method: 'delete', data: { delete_id: [submission_id] } });
}

// ---------- 成绩 ----------

/** 所有成员的作业总得分 */
export function getHomeworkRecords(homework: HomeworkRef) {
  return request<StudentScore[]>({ url: homeworkUrl(homework, 'getstuscore', 'all'), method: 'get' });
}

/** 某位学生在作业中每道题的得分 */
export function getHomeworkByStudenetIdRecords(data: HomeworkRef & { username: string }) {
  return request<ProblemScore[]>({ url: homeworkUrl(data, 'getscore', data.username), method: 'get' });
}

// ---------- 账户 ----------

export function getAllUsers() {
  return request<User[]>({ url: '/home/user/', method: 'get' });
}

export function createUser(data: NewUser) {
  return request({ url: '/home/user/', method: 'post', data });
}

export function removeUser(delete_username: string) {
  return request({ url: '/home/user/', method: 'delete', data: { delete_username } });
}
