-- PROPOSED Supabase/PostgreSQL schema; NOT executed. Assumes auth.users.
begin;
create table public.businesses (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null references auth.users(id),
 name text not null check (length(trim(name)) between 1 and 120),
 language text not null check (language in ('te-IN','hi-IN','en-IN')),
 created_at timestamptz not null default now()
);
create table public.parties (
 id uuid primary key default gen_random_uuid(),
 business_id uuid not null references public.businesses(id),
 display_name text not null check (length(trim(display_name)) between 1 and 120),
 unique(business_id,id)
);
create table public.ledger_events (
 id uuid primary key default gen_random_uuid(),
 business_id uuid not null references public.businesses(id),
 created_by uuid not null references auth.users(id),
 batch_id uuid not null,
 item_index integer not null check(item_index between 0 and 19),
 kind text not null check(kind in ('cash_sale','credit_sale','cash_purchase','credit_purchase','expense','customer_payment','supplier_payment')),
 amount_paise bigint not null check(amount_paise between 1 and 100000000000),
 occurred_on date not null,
 party_id uuid,
 note text not null default '' check(length(note)<=300),
 reverses_id uuid,
 created_at timestamptz not null default now(),
 unique(business_id,id),
 unique(business_id,batch_id,item_index),
 unique(business_id,reverses_id),
 foreign key(business_id,party_id) references public.parties(business_id,id),
 foreign key(business_id,reverses_id) references public.ledger_events(business_id,id),
 check(reverses_id is null or reverses_id<>id),
 check(kind not in ('credit_sale','credit_purchase','customer_payment','supplier_payment') or party_id is not null)
);
create index ledger_business_date on public.ledger_events(business_id,occurred_on);
alter table public.businesses enable row level security;
alter table public.parties enable row level security;
alter table public.ledger_events enable row level security;
-- Deny writes until transactional confirmation endpoint, reversal checks, and RLS tests exist.
revoke all on public.businesses,public.parties,public.ledger_events from anon,authenticated;
grant select on public.businesses,public.parties,public.ledger_events to authenticated;
create policy owner_business_read on public.businesses for select to authenticated using(owner_id=(select auth.uid()));
create policy owner_party_read on public.parties for select to authenticated using(exists(select 1 from public.businesses b where b.id=business_id and b.owner_id=(select auth.uid())));
create policy owner_ledger_read on public.ledger_events for select to authenticated using(exists(select 1 from public.businesses b where b.id=business_id and b.owner_id=(select auth.uid())));
commit;
