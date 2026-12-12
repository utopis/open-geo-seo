export type NavTab =
  | 'overview'
  | 'prompts'
  | 'citations'
  | 'ranks'
  | 'content'
  | 'settings';

export interface HealthResponse {
  status: string;
  mode: 'demo' | 'live';
  has_live_keys: boolean;
  configured_ai_engines: string[];
  serp_provider: string | null;
  version: string;
  counts: {
    prompts: number;
    ai_runs: number;
    citations: number;
    keywords: number;
    serp_ranks: number;
  };
}

export interface BrandItem {
  id: string;
  name: string;
  domains: string[];
  is_primary: boolean;
  color: string;
}

export interface OverviewResponse {
  mode: 'demo' | 'live';
  target_brand: string;
  kpis: {
    ai_visibility_score: number;
    visibility_delta_wow: number;
    mention_rate_pct: number;
    share_of_voice_pct: number;
    avg_position: number | null;
    avg_sentiment: number;
    total_citations: number;
    own_citation_share_pct: number;
    unique_cited_domains: number;
    prompts_total: number;
    prompts_won: number;
    prompts_partial: number;
    competitor_gaps: number;
    keywords_total: number;
    avg_serp_rank: number;
    top3_keywords: number;
    top10_keywords: number;
    rank_winners_30d: number;
    rank_losers_30d: number;
  };
  sov_by_engine: Array<Record<string, string | number>>;
  visibility_trend: Array<Record<string, string | number>>;
  brand_leaderboard: Array<{
    brand_name: string;
    is_primary_brand: boolean;
    mentioned_runs: number;
    mention_rate_pct: number;
    share_of_voice_pct: number;
    avg_position: number;
    avg_sentiment: number;
    visibility_score: number;
    color: string;
  }>;
  weekly_digest: {
    visibility_delta_wow: number;
    top_rank_movers: Array<{
      keyword_id: string;
      keyword: string;
      current_position: number;
      delta_7d: number;
      delta_30d: number;
      search_volume: number;
    }>;
  };
  meta: {
    min_date: string | null;
    max_date: string | null;
    brands: BrandItem[];
    engines: string[];
  };
}

export interface PromptEngineCell {
  run_id: string;
  model: string;
  run_date: string;
  mentioned: boolean;
  position: number | null;
  competitor_count: number;
  sentiment_score: number;
  sentiment_label: string;
}

export interface PromptRow {
  prompt_id: string;
  prompt_text: string;
  intent: string;
  product_line: string;
  tags: string[];
  engines_tested: number;
  engines_mentioned: number;
  brand_visibility_pct: number;
  avg_brand_position: number | null;
  total_competitor_mentions: number;
  cited_url_count: number;
  own_cited_urls: number;
  last_run_date: string | null;
  gap_status: 'won' | 'partial' | 'competitor_gap' | 'unclaimed';
  engines: Record<string, PromptEngineCell>;
}

export interface PromptsResponse {
  items: PromptRow[];
  total: number;
  status_counts?: {
    all: number;
    won: number;
    partial: number;
    competitor_gap: number;
    unclaimed: number;
  };
  filters: {
    intents: string[];
    product_lines: string[];
  };
}

export interface PromptRunDetail {
  id: string;
  prompt_id: string;
  engine: string;
  model: string;
  source_label: string;
  run_date: string;
  run_timestamp: string;
  answer_text: string;
  sentiment_score: number;
  sentiment_label: string;
  latency_ms: number;
  is_demo: boolean;
  mentions: Array<{
    brand_name: string;
    is_primary_brand: boolean;
    mentioned: boolean;
    position: number | null;
    mention_count: number;
    sentiment_score: number;
    snippet: string;
  }>;
  citations: Array<{
    url: string;
    domain: string;
    title: string;
    page_type: string;
    position: number;
    is_own_domain: boolean;
    is_competitor_domain: boolean;
  }>;
}

export interface ContentBrief {
  title: string;
  target_prompt: string;
  product_line: string;
  primary_brand: string;
  winning_competitors: string[];
  recommended_page_type: string;
  target_word_count: number;
  recommended_h1: string;
  outline: string[];
  key_entities_to_include: string[];
  questions_to_answer: string[];
  outreach_and_pr_targets: Array<{ domain: string; url: string; page_type: string }>;
  top_cited_domains: string[];
  schema_checklist: string[];
}

export interface CitationDomainRow {
  domain: string;
  page_type: string;
  is_own_domain: boolean;
  is_competitor_domain: boolean;
  citation_count: number;
  citation_share_pct: number;
  unique_urls: number;
  unique_prompts: number;
  engines_count: number;
  chatgpt_citations: number;
  perplexity_citations: number;
  gemini_citations: number;
  claude_citations: number;
  avg_citation_rank: number;
  last_cited_date: string | null;
  outreach_priority: number;
  top_urls: Array<{
    url: string;
    title: string;
    cite_count: number;
    prompt_count: number;
  }>;
}

export interface CitationsResponse {
  items: CitationDomainRow[];
  total_domains: number;
  by_page_type: Array<{
    page_type: string;
    citation_count: number;
    domain_count: number;
  }>;
}

export interface RankRow {
  keyword_id: string;
  keyword: string;
  target_domain: string;
  intent: string;
  product_line: string;
  search_volume: number;
  cpc: number;
  latest_date: string | null;
  current_position: number | null;
  position_7d_ago: number | null;
  position_30d_ago: number | null;
  delta_7d: number;
  delta_30d: number;
  best_position: number | null;
  worst_position: number | null;
  avg_position_90d: number | null;
  ranking_url: string;
  serp_features: string[];
  source: string;
  sparkline: Array<{ date: string; position: number | null }>;
}

export interface RanksResponse {
  items: RankRow[];
  total: number;
  summary: {
    total_keywords: number;
    avg_position: number;
    top3: number;
    top10: number;
    winners_30d: number;
    losers_30d: number;
    ai_overview_count: number;
  };
  filters: {
    intents: string[];
    product_lines: string[];
  };
}

export interface RankHistoryResponse {
  keyword: {
    keyword_id: string;
    keyword: string;
    target_domain: string;
    current_position: number | null;
    delta_7d: number;
    delta_30d: number;
    search_volume: number;
    ranking_url: string;
    serp_features: string[];
  };
  history: Array<{
    date: string;
    position: number | null;
    ranking_url: string;
    serp_features: string[];
    top_competitors: string[];
    source: string;
  }>;
}

export interface ContentGapItem {
  id: string;
  own_url: string;
  competitor_url: string;
  competitor_domain: string;
  own_word_count: number;
  competitor_word_count: number;
  own_heading_count: number;
  competitor_heading_count: number;
  coverage_score: number;
  missing_headings: string[];
  missing_keywords: string[];
  shared_keywords: string[];
  recommendations: string[];
  created_at: string;
  own_fetch_method?: string;
  competitor_fetch_method?: string;
}

export interface ContentGapsResponse {
  gaps: ContentGapItem[];
  crawled_pages: Array<{
    id: string;
    url: string;
    domain: string;
    title: string;
    page_type: string;
    word_count: number;
    headings: string[];
    entities: string[];
    fetch_method: string;
    fetched_at: string;
  }>;
  suggested_targets: Array<{
    url: string;
    domain: string;
    title: string;
    page_type: string;
    cite_count: number;
  }>;
}

export interface IntegrationStatus {
  id: string;
  name: string;
  category: 'ai_engine' | 'serp' | 'content';
  env_keys: string[];
  required_key: string;
  default_model?: string;
  docs_url: string;
  description: string;
  configured: boolean;
  keys: Record<
    string,
    {
      configured: boolean;
      masked: string;
      is_secret: boolean;
      default: string;
    }
  >;
}

export interface SettingsResponse {
  mode: 'demo' | 'live';
  has_live_keys: boolean;
  configured_ai_engines: string[];
  serp_provider: string | null;
  duckdb_path: string;
  seeded_at: string;
  integrations: IntegrationStatus[];
  brands: BrandItem[];
}
