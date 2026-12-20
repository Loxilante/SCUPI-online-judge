/** 后端接口的数据类型，字段说明见 backend/api_document.md */

/** 定位一次作业 */
export interface HomeworkRef {
  course_name: string;
  homework_name: string;
}

/** 定位一道题目 */
export interface ProblemRef extends HomeworkRef {
  id: number;
}

export type Role = 'administrator' | 'teacher' | 'student';

export interface LoginResult {
  access: string;
  refresh: string;
  role: Role;
  username: string;
  first_name: string;
}

export interface Member {
  username: string;
  first_name: string;
}

export interface User extends Member {
  email: string;
}

export interface NewUser {
  new_username: string;
  new_user_password: string;
  new_user_email: string;
  new_user_group: string;
  new_user_first_name: string;
}

export interface Course {
  course_name: string;
}

export interface CourseForm extends Course {
  students_list: string[];
}

export interface HomeworkForm {
  name: string;
  description: string;
  due_date: Date;
}

export interface Homework {
  name: string;
  description: string;
  created_time: string;
  due_date: string;
  sum_score: number;
  score_get: number;
}

export type ProblemType = 'text' | 'choice' | 'programming';

export interface AISettings {
  sample: string | null;
  sample_explanation: string | null;
  style_criteria: string | null;
  implement_criteria: string | null;
  additional: string | null;
}

/** 答案和 AI 设置只返回给教师，或在作业截止后返回给学生 */
export interface Problem extends Partial<AISettings> {
  id: number;
  title: string;
  content_problem: string;
  score: number;
  type: ProblemType;
  response_limit: number | null;
  score_get: number;
  non_programming_answer?: string | null;
  allow_ai?: boolean;
  selected_key?: number | null;
}

/** 输入框中的数字以字符串提交，由后端校验 */
export interface ProblemForm extends Partial<AISettings> {
  id?: number;
  title: string;
  content_problem: string;
  non_programming_answer: string;
  score: number | string;
  type: ProblemType;
  response_limit: number | string | null;
  allow_ai: boolean;
  selected_key: number | null;
}

export interface ProblemImage {
  id: number;
  problem: number;
  image: string;
  name: string;
}

export interface TestCase {
  id?: number;
  command_line_arguments: string | null;
  standard_input: string | null;
  standard_output: string;
  time_limit: number | string;
  space_limit: number | string;
  score: number | string;
}

/** reviewing 表示判题已完成，正在等待 AI 评审；error 表示判题系统故障，不计入提交次数 */
export type SubmissionStatus = 'pending' | 'judging' | 'reviewing' | 'done' | 'error';

interface Grade {
  /** 未评分时为 null */
  score: number | null;
  comment: string | null;
  /** AI 参考分，不计入得分 */
  stylescore: number | null;
  implescore: number | null;
}

export interface SubmissionResult extends Grade {
  id: number;
  submission_id: number;
  status: SubmissionStatus;
}

export interface Submission extends Grade {
  id: number;
  user_id: number;
  problem_id: number;
  submit_time: string;
  content_answer: string;
  status: SubmissionStatus;
}

/** 没有提交过的成员，提交相关的字段全部为 null */
export type LatestSubmission = Member & { [Key in keyof Submission]: Submission[Key] | null };

export interface GradeForm extends Grade {
  submission_id: number;
}

export interface CodeRunForm {
  code: string;
  space_limit: number;
  time_limit: number;
  command_line_arguments: string;
  standard_input: string;
}

export interface PendingCodeRun {
  id: string;
  status: 'pending';
}

export interface FinishedCodeRun {
  id: string;
  status: 'done';
  return_value: number | null;
  output: string;
  /** 已带单位，例如 "5 ms" */
  run_time: string | null;
  /** 已带单位，例如 "3500 KB" */
  run_space: string | null;
}

export type CodeRun = PendingCodeRun | FinishedCodeRun;

export interface StudentScore extends Member {
  assignment_id: number;
  assignment_name: string;
  score: number;
}

export interface ProblemScore {
  problem_id: number;
  title: string;
  score: number | null;
}

export interface APIKey {
  id: number;
  platform: string;
  name: string;
  key_display: string;
  created_time: string;
}

export interface APIKeyForm {
  platform: string;
  name: string;
  api_key: string;
}
