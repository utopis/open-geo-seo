import React from 'react';

const STYLES: Record<string, { label: string; cls: string }> = {
  brand_own: { label: 'Own Domain', cls: 'bg-indigo-500/15 text-indigo-400 border-indigo-500/30' },
  competitor: { label: 'Competitor', cls: 'bg-rose-500/15 text-rose-400 border-rose-500/30' },
  listicle: { label: 'Listicle', cls: 'bg-amber-500/15 text-amber-400 border-amber-500/30' },
  editorial: { label: 'Editorial', cls: 'bg-violet-500/15 text-violet-400 border-violet-500/30' },
  reddit: { label: 'Reddit', cls: 'bg-orange-500/15 text-orange-400 border-orange-500/30' },
  youtube: { label: 'YouTube', cls: 'bg-red-500/15 text-red-400 border-red-500/30' },
  review_site: { label: 'Review Site', cls: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30' },
  other: { label: 'Other', cls: 'bg-slate-500/15 text-slate-400 border-slate-500/30' },
};

export const PageTypeBadge: React.FC<{ type: string }> = ({ type }) => {
  const cfg = STYLES[type] || STYLES.other;
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-[11px] font-medium rounded-md border ${cfg.cls}`}>
      {cfg.label}
    </span>
  );
};

export const ENGINE_LABELS: Record<string, string> = {
  chatgpt: 'ChatGPT',
  perplexity: 'Perplexity',
  gemini: 'Gemini',
  claude: 'Claude',
};
