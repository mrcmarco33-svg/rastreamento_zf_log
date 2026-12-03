-- =====================================================================
-- Controle de Expedições e Rastreio — Migração V7
-- Execute no SQL Editor do Supabase DEPOIS da V6. Pode ser reexecutado.
--
-- Permissão "Alterar início da expedição" por usuário.
--   - Alterar a data de início do pedido exige esta permissão (ou ser Administrador).
--   - Alterar o número do pedido continua exigindo "Editar vínculos".
-- =====================================================================

alter table public.profiles add column if not exists can_edit_start_date boolean not null default false;

create or replace function public.can_edit_start_date()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
    select exists (
        select 1 from public.profiles p
        where p.id = auth.uid() and p.is_active = true
          and (p.role = 'admin' or p.can_edit_start_date = true)
    );
$$;

grant execute on function public.can_edit_start_date() to authenticated, service_role;

drop policy if exists orders_update_policy on public.orders;
create policy orders_update_policy
on public.orders for update to authenticated
using (public.can_edit_links() or public.can_edit_start_date())
with check (public.can_edit_links() or public.can_edit_start_date());

create or replace function public.guard_order_update()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
    if auth.uid() is null then
        return new;  -- service role / SQL Editor
    end if;
    if new.expedition_start is distinct from old.expedition_start and not public.can_edit_start_date() then
        raise exception 'Sem permissão para alterar o início da expedição.' using errcode = '42501';
    end if;
    if new.order_number is distinct from old.order_number and not public.can_edit_links() then
        raise exception 'Sem permissão para alterar o número do pedido.' using errcode = '42501';
    end if;
    return new;
end;
$$;

drop trigger if exists orders_guard_update on public.orders;
create trigger orders_guard_update
before update on public.orders
for each row execute function public.guard_order_update();
