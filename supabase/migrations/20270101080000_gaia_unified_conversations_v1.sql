-- GAIA unified assistant cloud conversation store.
-- Existing social chat and legacy chat_history tables are intentionally untouched.

create table if not exists public.gaia_conversations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null default 'New chat' check (char_length(title) between 1 and 120),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  archived_at timestamptz,
  unique (id, user_id)
);

create index if not exists gaia_conversations_user_updated_idx
  on public.gaia_conversations (user_id, updated_at desc)
  where archived_at is null;

create table if not exists public.gaia_conversation_messages (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('user', 'assistant', 'system')),
  content text not null check (char_length(content) <= 30000),
  status text not null default 'completed'
    check (status in ('pending', 'completed', 'failed', 'withheld')),
  client_message_id uuid,
  metadata jsonb not null default '{}'::jsonb
    check (jsonb_typeof(metadata) = 'object'),
  created_at timestamptz not null default now(),
  constraint gaia_conversation_messages_owner_fk
    foreign key (conversation_id, user_id)
    references public.gaia_conversations(id, user_id) on delete cascade,
  constraint gaia_conversation_messages_client_id_unique
    unique (user_id, client_message_id)
);

create index if not exists gaia_conversation_messages_order_idx
  on public.gaia_conversation_messages (conversation_id, created_at asc, id asc);

alter table public.gaia_conversations enable row level security;
alter table public.gaia_conversation_messages enable row level security;

grant select, insert, update, delete on public.gaia_conversations to authenticated;
grant select, insert, update, delete on public.gaia_conversation_messages to authenticated;

drop policy if exists gaia_conversations_select_own on public.gaia_conversations;
create policy gaia_conversations_select_own on public.gaia_conversations
  for select to authenticated using ((select auth.uid()) = user_id);

drop policy if exists gaia_conversations_insert_own on public.gaia_conversations;
create policy gaia_conversations_insert_own on public.gaia_conversations
  for insert to authenticated with check ((select auth.uid()) = user_id);

drop policy if exists gaia_conversations_update_own on public.gaia_conversations;
create policy gaia_conversations_update_own on public.gaia_conversations
  for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists gaia_conversations_delete_own on public.gaia_conversations;
create policy gaia_conversations_delete_own on public.gaia_conversations
  for delete to authenticated using ((select auth.uid()) = user_id);

drop policy if exists gaia_conversation_messages_select_own on public.gaia_conversation_messages;
create policy gaia_conversation_messages_select_own on public.gaia_conversation_messages
  for select to authenticated using (
    (select auth.uid()) = user_id
    and exists (
      select 1 from public.gaia_conversations c
      where c.id = conversation_id and c.user_id = (select auth.uid())
    )
  );

drop policy if exists gaia_conversation_messages_insert_own on public.gaia_conversation_messages;
create policy gaia_conversation_messages_insert_own on public.gaia_conversation_messages
  for insert to authenticated with check (
    (select auth.uid()) = user_id
    and exists (
      select 1 from public.gaia_conversations c
      where c.id = conversation_id and c.user_id = (select auth.uid())
    )
  );

drop policy if exists gaia_conversation_messages_update_own on public.gaia_conversation_messages;
create policy gaia_conversation_messages_update_own on public.gaia_conversation_messages
  for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists gaia_conversation_messages_delete_own on public.gaia_conversation_messages;
create policy gaia_conversation_messages_delete_own on public.gaia_conversation_messages
  for delete to authenticated using ((select auth.uid()) = user_id);
