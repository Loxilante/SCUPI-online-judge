import { onUnmounted } from 'vue';
import type { FlatResponseData } from '@sa/axios';

const INTERVAL = 1000;
const TIMEOUT = 3 * 60 * 1000;

/** 轮询后台任务的结果，离开页面后自动停止 */
export function usePolling() {
  let disposed = false;

  onUnmounted(() => {
    disposed = true;
  });

  /**
   * 重复查询，直到 isPending 返回 false
   *
   * @returns 最后一次查询的结果，超时后它可能仍处于等待状态；查询失败或已离开页面时返回 null
   */
  async function poll<T>(
    fetchResult: () => Promise<FlatResponseData<T>>,
    isPending: (result: T) => boolean
  ): Promise<T | null> {
    const deadline = Date.now() + TIMEOUT;
    // disposed 会在 onUnmounted 中改变，且每次查询必须等上一次完成
    /* eslint-disable no-await-in-loop, no-unmodified-loop-condition */
    while (!disposed) {
      await new Promise(resolve => {
        setTimeout(resolve, INTERVAL);
      });
      if (disposed) return null;

      const { data, error } = await fetchResult();
      if (error) return null;
      if (!isPending(data) || Date.now() > deadline) return data;
    }
    return null;
  }

  return { poll };
}
