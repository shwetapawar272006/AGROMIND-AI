import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiRequest, setToken } from './api';

const storage = new Map<string, string>();

beforeEach(() => {
  storage.clear();
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => storage.get(key) ?? null,
    setItem: (key: string, value: string) => storage.set(key, value),
    removeItem: (key: string) => storage.delete(key),
  });
  vi.stubGlobal('navigator', { onLine: true });
  vi.stubGlobal('fetch', vi.fn());
});

afterEach(() => vi.unstubAllGlobals());

describe('apiRequest', () => {
  it('sends the access token and returns the backend JSON response', async () => {
    setToken('test-access-token');
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ fields: 2 }), { status: 200 }));

    await expect(apiRequest('/api/fields')).resolves.toEqual({ fields: 2 });
    expect(vi.mocked(fetch).mock.calls[0][1]?.headers).toMatchObject({
      Authorization: 'Bearer test-access-token',
      'Content-Type': 'application/json',
    });
  });

  it('surfaces backend validation errors to the caller', async () => {
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ detail: 'Field name is required' }), { status: 422 }));

    await expect(apiRequest('/api/fields', { method: 'POST', body: '{}' })).rejects.toThrow('Field name is required');
  });

  it('returns the last successful GET response when the network fails', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(new Response(JSON.stringify([{ id: 7 }]), { status: 200 }))
      .mockRejectedValueOnce(new TypeError('Failed to fetch'));

    await expect(apiRequest('/api/fields')).resolves.toEqual([{ id: 7 }]);
    await expect(apiRequest('/api/fields')).resolves.toMatchObject({ items: [{ id: 7 }], _offline_cached: true });
  });
});
