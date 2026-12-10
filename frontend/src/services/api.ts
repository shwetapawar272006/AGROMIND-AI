import { QueuedOfflineAction } from '../types';

const TOKEN_KEY = 'agromind_access_token';
const OFFLINE_CACHE_KEY = 'agromind_offline_cache_v1';
const OFFLINE_QUEUE_KEY = 'agromind_offline_queue_v1';

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

function readOfflineCache(): Record<string, { data: any; savedAt: string }> {
  try {
    return JSON.parse(localStorage.getItem(OFFLINE_CACHE_KEY) || '{}');
  } catch {
    return {};
  }
}

function writeOfflineCache(key: string, data: any) {
  try {
    const cache = readOfflineCache();
    cache[key] = { data, savedAt: new Date().toISOString() };
    localStorage.setItem(OFFLINE_CACHE_KEY, JSON.stringify(cache));
  } catch {
    // ignore storage quota overflow
  }
}

export function getOfflineQueue(): QueuedOfflineAction[] {
  try {
    return JSON.parse(localStorage.getItem(OFFLINE_QUEUE_KEY) || '[]');
  } catch {
    return [];
  }
}

export function enqueueOfflineAction(endpoint: string, method: string, body: any, label: string) {
  const queue = getOfflineQueue();
  queue.push({
    id: Math.random().toString(36).slice(2, 10),
    endpoint,
    method,
    body,
    createdAt: new Date().toISOString(),
    label,
  });
  localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(queue));
}

export async function syncOfflineQueue(): Promise<number> {
  const queue = getOfflineQueue();
  if (!queue.length || !navigator.onLine) return 0;
  const remaining: QueuedOfflineAction[] = [];
  let synced = 0;
  for (const item of queue) {
    try {
      await apiRequest(item.endpoint, { method: item.method, body: JSON.stringify(item.body) });
      synced += 1;
    } catch {
      remaining.push(item);
    }
  }
  localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(remaining));
  return synced;
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit & { cacheOffline?: boolean; offlineLabel?: string } = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...((options.headers as Record<string, string>) || {}),
  };

  try {
    const res = await fetch(path, { ...options, headers });
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try {
        const err = await res.json();
        msg = err.detail || err.message || msg;
      } catch {}
      throw new Error(msg);
    }
    const data = await res.json();
    if ((!options.method || options.method === 'GET') && options.cacheOffline !== false) {
      writeOfflineCache(path, data);
    }
    return data as T;
  } catch (err: any) {
    // Offline fallback for GET requests & queueing for selected mutations
    const isNetworkErr = !navigator.onLine || err?.name === 'TypeError';
    if (isNetworkErr && (!options.method || options.method === 'GET')) {
      const cached = readOfflineCache()[path];
      if (cached) {
        return {
          ...(Array.isArray(cached.data) ? { items: cached.data } : cached.data),
          _offline_cached: true,
          _cached_at: cached.savedAt,
        } as T;
      }
    }
    if (isNetworkErr && options.method === 'POST' && options.offlineLabel && !(options.body instanceof FormData)) {
      enqueueOfflineAction(path, options.method, JSON.parse(String(options.body || '{}')), options.offlineLabel);
      return { _queued_offline: true, status: 'Queued offline — will sync when online' } as T;
    }
    throw err;
  }
}
