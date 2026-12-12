import type {
  BrandItem,
  CitationsResponse,
  ContentBrief,
  ContentGapItem,
  ContentGapsResponse,
  HealthResponse,
  OverviewResponse,
  PromptRunDetail,
  PromptsResponse,
  RankHistoryResponse,
  RanksResponse,
  SettingsResponse,
} from './types';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const err = await resp.json();
      detail = err.detail || detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

function buildQuery(params: Record<string, string | boolean | undefined | null>): string {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '' && v !== 'all') {
      qs.set(k, String(v));
    }
  });
  const str = qs.toString();
  return str ? `?${str}` : '';
}

export const api = {
  health: () => request<HealthResponse>('/api/health'),

  overview: (params: { start_date?: string; end_date?: string; engine?: string; brand?: string }) =>
    request<OverviewResponse>(`/api/overview${buildQuery(params)}`),

  prompts: (params: { intent?: string; product_line?: string; gap_status?: string; search?: string }) =>
    request<PromptsResponse>(`/api/prompts${buildQuery(params)}`),

  createPrompt: (body: { text: string; intent: string; product_line: string; tags: string[] }) =>
    request<{ id: string }>('/api/prompts', { method: 'POST', body: JSON.stringify(body) }),

  deletePrompt: (id: string) =>
    request<{ status: string }>(`/api/prompts/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  importPromptsCsv: (csv_text: string) =>
    request<{ status: string; imported: number }>('/api/prompts/import', {
      method: 'POST',
      body: JSON.stringify({ csv_text }),
    }),

  promptRuns: (promptId: string, engine?: string) =>
    request<{ prompt: { id: string; text: string; intent: string; product_line: string; tags: string[] }; runs: PromptRunDetail[] }>(
      `/api/prompts/${encodeURIComponent(promptId)}/runs${buildQuery({ engine })}`,
    ),

  generateBrief: (prompt_id: string) =>
    request<{ id: string; generator: string; brief: ContentBrief }>('/api/brief', {
      method: 'POST',
      body: JSON.stringify({ prompt_id }),
    }),

  citations: (params: {
    engine?: string;
    page_type?: string;
    start_date?: string;
    end_date?: string;
    search?: string;
    exclude_own?: boolean;
  }) => request<CitationsResponse>(`/api/citations${buildQuery(params)}`),

  ranks: (params: { intent?: string; product_line?: string; filter?: string; search?: string }) =>
    request<RanksResponse>(`/api/ranks${buildQuery(params)}`),

  rankHistory: (keywordId: string, params?: { start_date?: string; end_date?: string }) =>
    request<RankHistoryResponse>(`/api/ranks/${encodeURIComponent(keywordId)}/history${buildQuery(params || {})}`),

  createKeyword: (body: {
    keyword: string;
    target_domain: string;
    intent: string;
    product_line: string;
    search_volume: number;
    cpc: number;
  }) => request<{ id: string }>('/api/ranks/keywords', { method: 'POST', body: JSON.stringify(body) }),

  deleteKeyword: (keywordId: string) =>
    request<{ status: string }>(`/api/ranks/keywords/${encodeURIComponent(keywordId)}`, { method: 'DELETE' }),

  contentGaps: () => request<ContentGapsResponse>('/api/content/gaps'),

  analyzeContent: (body: { own_url: string; competitor_url: string; force_refresh?: boolean }) =>
    request<ContentGapItem>('/api/content/analyze', { method: 'POST', body: JSON.stringify(body) }),

  settings: () => request<SettingsResponse>('/api/settings'),

  saveEnv: (updates: Record<string, string>) =>
    request<{ status: string; saved_keys: Record<string, boolean>; integrations: SettingsResponse['integrations'] }>(
      '/api/settings/env',
      { method: 'POST', body: JSON.stringify({ updates }) },
    ),

  saveBrands: (brands: BrandItem[]) =>
    request<{ status: string; count: number }>('/api/settings/brands', {
      method: 'PUT',
      body: JSON.stringify({ brands }),
    }),

  runGeo: (limit = 5) =>
    request<{ status: string; reason?: string; runs_completed: number; errors: Array<Record<string, string>> }>(
      '/api/actions/run-geo',
      { method: 'POST', body: JSON.stringify({ limit }) },
    ),

  runSerp: (limit = 10) =>
    request<{ status: string; reason?: string; checked: number; errors: Array<Record<string, string>> }>(
      '/api/actions/run-serp',
      { method: 'POST', body: JSON.stringify({ limit }) },
    ),

  resetDemo: () =>
    request<{ status: string; mode: string; counts: Record<string, number> }>('/api/actions/reset-demo', {
      method: 'POST',
    }),
};

export function exportCsvUrl(dataset: 'prompts' | 'gaps' | 'citations' | 'ranks' | 'content_gaps' | 'sov'): string {
  return `/api/export/${dataset}`;
}
