import axios, { AxiosError } from 'axios';
import type { HealthStatus } from '@/types/forensics';

const DEFAULT_API_BASE = 'http://127.0.0.1:8000';

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ||
  DEFAULT_API_BASE;

export const api = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  timeout: 30000,
});

export const rootApi = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
});

export function extractApiErrorMessage(error: unknown): string {
  if (axios.isCancel(error)) {
    return 'Request cancelled.';
  }
  if (error instanceof AxiosError) {
    const data = error.response?.data as { detail?: unknown; message?: string } | undefined;
    if (data?.detail) {
      if (typeof data.detail === 'string') return data.detail;
      if (Array.isArray(data.detail)) {
        return data.detail
          .map((item: { msg?: string; loc?: Array<string | number> }) =>
            item?.msg ? `${item.loc?.slice(-1)[0] ?? 'field'}: ${item.msg}` : JSON.stringify(item)
          )
          .join('; ');
      }
    }
    if (data?.message) return data.message;
    if (error.code === 'ECONNABORTED') return 'Request timed out while waiting for backend.';
    if (!error.response) {
      return `Unable to reach CYRUS backend at ${API_BASE_URL}. Confirm FastAPI is running.`;
    }
    return `HTTP ${error.response.status}: ${error.response.statusText || 'Request failed'}`;
  }
  if (error instanceof Error) return error.message;
  return 'An unexpected error occurred.';
}

export async function fetchHealthStatus(signal?: AbortSignal): Promise<HealthStatus> {
  const { data } = await rootApi.get<HealthStatus>('/health', { signal });
  return data;
}
