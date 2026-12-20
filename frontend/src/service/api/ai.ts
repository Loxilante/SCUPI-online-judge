import { request } from '../request';

export function getAPIKeys() {
  return request<any>({
    url: '/home/user/apikeys/',
    method: 'get'
  });
}

export function addAPIKey(data: any) {
  return request<any>({
    url: '/home/user/apikeys/',
    method: 'post',
    data
  });
}

export function updateAPIKey(data: any) {
  return request<any>({
    url: `/home/user/apikeys/${data.id}/`,
    method: 'put',
    data
  });
}

export function deleteAPIKey(data: any) {
  return request<any>({
    url: `/home/user/apikeys/${data.id}/`,
    method: 'delete',
    data: {
      password: data.password
    }
  });
}

export function getAISettings(data: any) {
  return request<any>({
    url: `/home/${data.course_name}/${data.homework_name}/ai/${data.id}/`,
    method: 'get'
  });
}

export function updateAISettings(data: any) {
  return request<any>({
    url: `/home/${data.course_name}/${data.homework_name}/ai/${data.id}/`,
    method: 'put',
    data
  });
}

export function deleteAISettings(data: any) {
  return request<any>({
    url: `/home/${data.course_name}/${data.homework_name}/ai/${data.id}/`,
    method: 'delete'
  });
}