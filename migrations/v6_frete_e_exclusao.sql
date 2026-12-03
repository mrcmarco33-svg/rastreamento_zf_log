-- =====================================================================
-- Controle de Expedições e Rastreio — Migração V6
-- Execute no SQL Editor do Supabase DEPOIS da V5. Pode ser reexecutado.
--
--   1. Permissões "Alterar data de frete" e "Excluir registros" por usuário.
--   2. Data Frete ajustada manualmente (não é sobrescrita pela importação).
--   3. Exclusão de pedidos/NFs por quem tem a permissão.
--   4. Lista de NFs ignoradas na importação (NFs excluídas não voltam).
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Permissões
-- ---------------------------------------------------------------------
alter table public.profiles add column if not exists can_edit_freight boolean not null default false;
alter table public.profiles add column if not exists can_delete_records boolean not null default false;

create or replace function public.can_edit_freight()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
    select exists (
        select 1 from public.profiles p
        where p.id = auth.uid() and p.is_active = true
          and (p.role = 'admin' or p.can_edit_freight = true)
    );
$$;

create or replace function public.can_delete_records()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
    select exists (
        select 1 from public.profiles p
        where p.id = auth.uid() and p.is_active = true
          and (p.role = 'admin' or p.can_delete_records = true)
    );
$$;

grant execute on function public.can_edit_freight() to authenticated, service_role;
grant execute on function public.can_delete_records() to authenticated, service_role;

-- ---------------------------------------------------------------------
-- 2. Data Frete ajustada
-- ---------------------------------------------------------------------
alter table public.tracking_current add column if not exists data_frete_manual date;
alter table public.tracking_current add column if not exists data_frete_manual_by uuid references auth.users(id) on delete set null;
alter table public.tracking_current add column if not exists data_frete_manual_at timestamptz;

create or replace function public.guard_freight_manual()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
    if auth.uid() is null then
        return new;  -- service role / SQL Editor
    end if;
    if (tg_op = 'INSERT' and new.data_frete_manual is not null)
       or (tg_op = 'UPDATE' and new.data_frete_manual is distinct from old.data_frete_manual) then
        if not public.can_edit_freight() then
            raise exception 'Sem permissão para alterar a data de frete.' using errcode = '42501';
        end if;
    end if;
    return new;
end;
$$;

drop trigger if exists tracking_current_guard_freight on public.tracking_current;
create trigger tracking_current_guard_freight
before insert or update on public.tracking_current
for each row execute function public.guard_freight_manual();

drop policy if exists tracking_current_insert_policy on public.tracking_current;
create policy tracking_current_insert_policy
on public.tracking_current for insert to authenticated
with check (public.has_app_role(array['admin','operator']) or public.can_edit_freight());

drop policy if exists tracking_current_update_policy on public.tracking_current;
create policy tracking_current_update_policy
on public.tracking_current for update to authenticated
using (public.has_app_role(array['admin','operator']) or public.can_edit_freight())
with check (public.has_app_role(array['admin','operator']) or public.can_edit_freight());

-- ---------------------------------------------------------------------
-- 3. Exclusão de registros
-- ---------------------------------------------------------------------
drop policy if exists orders_delete_policy on public.orders;
create policy orders_delete_policy
on public.orders for delete to authenticated
using (public.can_delete_records());

drop policy if exists invoices_delete_policy on public.invoices;
create policy invoices_delete_policy
on public.invoices for delete to authenticated
using (public.can_delete_records());

drop policy if exists tracking_current_delete_policy on public.tracking_current;
create policy tracking_current_delete_policy
on public.tracking_current for delete to authenticated
using (public.can_delete_records());

drop policy if exists tracking_history_delete_policy on public.tracking_history;
create policy tracking_history_delete_policy
on public.tracking_history for delete to authenticated
using (public.can_delete_records());

-- Ao excluir um pedido, as NFs ficam sem pedido automaticamente; isso não
-- deve exigir a permissão de editar vínculos.
create or replace function public.guard_invoice_relink()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
    if auth.uid() is null then
        return new;
    end if;
    if old.order_id is not null
       and new.order_id is distinct from old.order_id
       and not public.can_edit_links() then
        if new.order_id is null
           and not exists (select 1 from public.orders o where o.id = old.order_id) then
            return new;  -- pedido excluído (on delete set null)
        end if;
        raise exception 'Sem permissão para alterar vínculos já existentes entre pedidos e NFs.'
            using errcode = '42501';
    end if;
    return new;
end;
$$;

-- ---------------------------------------------------------------------
-- 4. NFs ignoradas na importação
-- ---------------------------------------------------------------------
create table if not exists public.ignored_invoices (
    nf_number text primary key,
    deleted_at timestamptz not null default now(),
    deleted_by uuid references auth.users(id) on delete set null
);

alter table public.ignored_invoices enable row level security;

drop policy if exists ignored_invoices_select_policy on public.ignored_invoices;
create policy ignored_invoices_select_policy
on public.ignored_invoices for select to authenticated
using (public.is_active_app_user());

drop policy if exists ignored_invoices_insert_policy on public.ignored_invoices;
create policy ignored_invoices_insert_policy
on public.ignored_invoices for insert to authenticated
with check (public.can_delete_records());

drop policy if exists ignored_invoices_update_policy on public.ignored_invoices;
create policy ignored_invoices_update_policy
on public.ignored_invoices for update to authenticated
using (public.can_delete_records())
with check (public.can_delete_records());

drop policy if exists ignored_invoices_delete_policy on public.ignored_invoices;
create policy ignored_invoices_delete_policy
on public.ignored_invoices for delete to authenticated
using (public.can_delete_records());

grant select, insert, update, delete on public.ignored_invoices to authenticated;
grant all on public.ignored_invoices to service_role;
