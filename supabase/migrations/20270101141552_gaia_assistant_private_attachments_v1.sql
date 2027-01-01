create table if not exists public.gaia_assistant_attachments (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  conversation_id uuid not null,
  storage_path text not null unique,
  file_name text not null,
  mime_type text not null,
  byte_size bigint not null check (byte_size > 0 and byte_size <= 10485760),
  sha256_hex text not null check (sha256_hex ~ '^[0-9a-f]{64}$'),
  extracted_text text not null default '',
  processing_status text not null default 'stored'
    check (processing_status in ('stored','ready','unsupported','failed')),
  created_at timestamptz not null default now(),
  constraint gaia_assistant_attachments_conversation_owner_fk
    foreign key (conversation_id, user_id)
    references public.gaia_conversations(id, user_id) on delete cascade
);

create index if not exists gaia_assistant_attachments_owner_conversation_idx
  on public.gaia_assistant_attachments(user_id, conversation_id, created_at desc);

alter table public.gaia_assistant_attachments enable row level security;
revoke all on public.gaia_assistant_attachments from anon, authenticated;
grant all on public.gaia_assistant_attachments to service_role;

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'gaia-assistant-private',
  'gaia-assistant-private',
  false,
  10485760,
  array[
    'application/pdf',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'text/plain',
    'image/jpeg',
    'image/png',
    'image/webp'
  ]
)
on conflict (id) do update set
  public = false,
  file_size_limit = 10485760,
  allowed_mime_types = excluded.allowed_mime_types;
