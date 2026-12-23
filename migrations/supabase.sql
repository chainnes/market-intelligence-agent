-- Supabase / Postgres schema for the Market Intelligence Agent.
-- Apply in the Supabase SQL editor when you are ready to move off local SQLite.
-- Sample rows should keep is_sample = true so synthetic data stays labeled.

create extension if not exists "pgcrypto";

create table if not exists public.competitors (
    id text primary key,
    name text not null,
    website text,
    sector text,
    notes text,
    is_sample boolean not null default true,
    created_at timestamptz not null default now()
);

create table if not exists public.sources (
    id text primary key,
    name text not null,
    kind text not null check (kind in ('rss', 'web', 'sample', 'n8n')),
    url text,
    is_sample boolean not null default true,
    created_at timestamptz not null default now()
);

create table if not exists public.signals (
    id text primary key,
    source_id text references public.sources(id),
    competitor_id text references public.competitors(id),
    title text not null,
    url text,
    summary text,
    body text,
    published_at timestamptz,
    collected_at timestamptz not null default now(),
    content_hash text not null unique,
    signal_type text,
    sentiment text,
    importance integer,
    analysis_mode text,
    analysis_json jsonb,
    is_sample boolean not null default true
);

create table if not exists public.briefs (
    id text primary key,
    title text not null,
    competitor_id text references public.competitors(id),
    period_start timestamptz,
    period_end timestamptz,
    headline text,
    summary text,
    implications text,
    recommended_actions text,
    signal_ids jsonb not null default '[]'::jsonb,
    analysis_mode text,
    created_at timestamptz not null default now(),
    is_sample boolean not null default true
);

create table if not exists public.alerts (
    id text primary key,
    brief_id text references public.briefs(id),
    signal_id text references public.signals(id),
    severity text not null check (severity in ('low', 'medium', 'high', 'critical')),
    title text not null,
    body text,
    created_at timestamptz not null default now(),
    is_sample boolean not null default true
);

create table if not exists public.pipeline_runs (
    id text primary key,
    started_at timestamptz not null default now(),
    finished_at timestamptz,
    status text not null,
    analysis_mode text,
    signals_collected integer default 0,
    briefs_created integer default 0,
    alerts_created integer default 0,
    notes text,
    error text
);

create index if not exists idx_signals_competitor on public.signals(competitor_id);
create index if not exists idx_signals_collected on public.signals(collected_at desc);
create index if not exists idx_briefs_created on public.briefs(created_at desc);
create index if not exists idx_alerts_severity on public.alerts(severity);

alter table public.competitors enable row level security;
alter table public.sources enable row level security;
alter table public.signals enable row level security;
alter table public.briefs enable row level security;
alter table public.alerts enable row level security;
alter table public.pipeline_runs enable row level security;

-- Read access for authenticated dashboard users. Tighten for production.
create policy "authenticated read competitors"
    on public.competitors for select to authenticated using (true);
create policy "authenticated read sources"
    on public.sources for select to authenticated using (true);
create policy "authenticated read signals"
    on public.signals for select to authenticated using (true);
create policy "authenticated read briefs"
    on public.briefs for select to authenticated using (true);
create policy "authenticated read alerts"
    on public.alerts for select to authenticated using (true);
create policy "authenticated read pipeline_runs"
    on public.pipeline_runs for select to authenticated using (true);
