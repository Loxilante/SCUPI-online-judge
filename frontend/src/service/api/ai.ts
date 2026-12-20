import { request } from '../request';
import type { AISettings, APIKey, APIKeyForm, ProblemRef } from './types';
import { homeworkUrl } from './url';

/** 当前用户的 API Key。接口只返回打码后的内容 */
export function getAPIKeys() {
  return request<APIKey[]>({ url: '/home/user/apikeys/', method: 'get' });
}

export function addAPIKey(data: APIKeyForm) {
  return request<APIKey>({ url: '/home/user/apikeys/', method: 'post', data });
}

/** 修改和删除 API Key 需要再次输入登录密码 */
export function updateAPIKey(id: number, data: Partial<APIKeyForm> & { password: string }) {
  return request<APIKey>({ url: `/home/user/apikeys/${id}/`, method: 'put', data });
}

export function deleteAPIKey(id: number, password: string) {
  return request({ url: `/home/user/apikeys/${id}/`, method: 'delete', data: { password } });
}

export function getAISettings(problem: ProblemRef) {
  return request<AISettings>({ url: homeworkUrl(problem, 'ai', problem.id), method: 'get' });
}

export function updateAISettings(problem: ProblemRef, data: AISettings) {
  return request<AISettings>({ url: homeworkUrl(problem, 'ai', problem.id), method: 'put', data });
}
