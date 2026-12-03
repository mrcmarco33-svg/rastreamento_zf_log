-- =====================================================================
-- Controle de Expedições e Rastreio — Migração V5
-- Execute UMA VEZ no SQL Editor do Supabase, depois de publicar a V5 do app.
-- O script pode ser reexecutado sem efeitos colaterais (as correções de dados
-- de uso único ficam registradas em public.app_migrations).
--
-- O que faz:
--   1. Permissão por usuário para editar vínculos (profiles.can_edit_links)
--      e a regra no banco que impede quem não tem permissão de alterar
--      vínculos já existentes.
--   2. Colunas de data reais (calculadas a partir do texto) em tracking_current.
--   3. Limpa NFs e campos importados no formato do Excel (="37095"),
--      unificando NFs duplicadas (37095 e ="37095").
--   4. Corrige o fuso horário das ocorrências já gravadas (antes eram salvas
--      como UTC; agora são interpretadas no horário de America/Manaus).
--      Se a transportadora informar horários de Brasília, troque
--      'America/Manaus' por 'America/Sao_Paulo' abaixo e defina
--      APP_TIMEZONE = "America/Sao_Paulo" nos Secrets do Streamlit.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Permissão para editar vínculos
-- ---------------------------------------------------------------------
alter table public.profiles add column if not exists can_edit_links boolean not null default false;

create or replace function public.can_edit_links()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
    select exists (
        select 1
        from public.profiles p
        where p.id = auth.uid()
          and p.is_active = true
          and (p.role = 'admin' or p.can_edit_links = true)
    );
$$;

grant execute on function public.can_edit_links() to authenticated, service_role;

-- Vincular NF livre continua liberado para Operador; mover/desvincular NF já
-- vinculada exige a permissão (ou ser Administrador).
create or replace function public.guard_invoice_relink()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
    -- Chamadas com a secret key (service role) ou pelo SQL Editor não têm auth.uid().
    if auth.uid() is null then
        return new;
    end if;
    if old.order_id is not null
       and new.order_id is distinct from old.order_id
       and not public.can_edit_links() then
        raise exception 'Sem permissão para alterar vínculos já existentes entre pedidos e NFs.'
            using errcode = '42501';
    end if;
    return new;
end;
$$;

drop trigger if exists invoices_guard_relink on public.invoices;
create trigger invoices_guard_relink
before update of order_id on public.invoices
for each row execute function public.guard_invoice_relink();

drop policy if exists invoices_update_policy on public.invoices;
create policy invoices_update_policy
on public.invoices for update to authenticated
using (public.has_app_role(array['admin','operator']) or public.can_edit_links())
with check (public.has_app_role(array['admin','operator']) or public.can_edit_links());

-- Corrigir número/data de um pedido passa a exigir a permissão de vínculos.
drop policy if exists orders_update_policy on public.orders;
create policy orders_update_policy
on public.orders for update to authenticated
using (public.can_edit_links())
with check (public.can_edit_links());

-- ---------------------------------------------------------------------
-- 2. Colunas de data reais
-- ---------------------------------------------------------------------
create or replace function public.br_date(t text)
returns date
language plpgsql
immutable
as $$
declare
    m text[];
begin
    if t is null or btrim(t) = '' then
        return null;
    end if;
    m := regexp_match(t, '(\d{1,2})/(\d{1,2})/(\d{2,4})');
    if m is not null then
        return make_date(
            case when length(m[3]) = 2 then 2000 + m[3]::int else m[3]::int end,
            m[2]::int,
            m[1]::int
        );
    end if;
    m := regexp_match(t, '(\d{4})-(\d{1,2})-(\d{1,2})');
    if m is not null then
        return make_date(m[1]::int, m[2]::int, m[3]::int);
    end if;
    return null;
exception when others then
    return null;
end;
$$;

alter table public.tracking_current
    add column if not exists data_frete_dt date generated always as (public.br_date(data_frete)) stored;
alter table public.tracking_current
    add column if not exists prazo_entrega_dt date generated always as (public.br_date(prazo_entrega)) stored;
alter table public.tracking_current
    add column if not exists emissao_cte_dt date generated always as (public.br_date(emissao_cte)) stored;

create index if not exists tracking_current_prazo_idx on public.tracking_current(prazo_entrega_dt);

-- ---------------------------------------------------------------------
-- Controle das correções de dados de uso único
-- ---------------------------------------------------------------------
create table if not exists public.app_migrations (
    name text primary key,
    applied_at timestamptz not null default now()
);
alter table public.app_migrations enable row level security;
grant all on public.app_migrations to service_role;

-- ---------------------------------------------------------------------
-- 3. Limpeza do formato Excel ="..."
-- ---------------------------------------------------------------------
-- 3a. Campos de texto do rastreio
do $$
declare
    col text;
    tbl text;
begin
    foreach tbl in array array['tracking_current', 'tracking_history'] loop
        foreach col in array array[
            'data_frete','tipo_frete','minuta','cte','serie','emissao_cte','destinatario',
            'cidade_destinatario','uf_destinatario','volumes','peso_real','valor_nf',
            'total_frete','prazo_entrega','ultima_ocorrencia','data_ultima_ocorrencia'
        ] loop
            execute format(
                'update public.%I set %I = btrim(regexp_replace(%I, ''^=\s*'', ''''), ''" '') where %I like ''=%%''',
                tbl, col, col, col
            );
        end loop;
    end loop;
end;
$$;

-- 3b. NFs: unifica ="37095" com 37095
do $$
declare
    r record;
    clean text;
    clean_order bigint;
begin
    for r in
        select nf_number, order_id, first_seen_at
        from public.invoices
        where nf_number like '=%' or nf_number like '"%'
    loop
        clean := btrim(regexp_replace(r.nf_number, '[="'' ]', '', 'g'));
        if clean = '' or clean = r.nf_number then
            continue;
        end if;

        select order_id into clean_order from public.invoices where nf_number = clean;
        if not found then
            insert into public.invoices (nf_number, order_id, first_seen_at)
            values (clean, r.order_id, r.first_seen_at);
        elsif clean_order is null and r.order_id is not null then
            update public.invoices set order_id = r.order_id where nf_number = clean;
        elsif clean_order is not null and r.order_id is not null and clean_order <> r.order_id then
            raise notice 'NF % estava em dois pedidos (% e %); mantido o vínculo da NF sem aspas.',
                clean, clean_order, r.order_id;
        end if;

        -- Rastreio atual: fica com a ocorrência mais recente das duas versões.
        insert into public.tracking_current as tc (
            nf_number, data_frete, tipo_frete, minuta, cte, serie, emissao_cte, destinatario,
            cidade_destinatario, uf_destinatario, volumes, peso_real, valor_nf, total_frete,
            prazo_entrega, ultima_ocorrencia, data_ultima_ocorrencia, occurrence_ts,
            source_filename, updated_at
        )
        select clean, data_frete, tipo_frete, minuta, cte, serie, emissao_cte, destinatario,
               cidade_destinatario, uf_destinatario, volumes, peso_real, valor_nf, total_frete,
               prazo_entrega, ultima_ocorrencia, data_ultima_ocorrencia, occurrence_ts,
               source_filename, updated_at
        from public.tracking_current
        where nf_number = r.nf_number
        on conflict (nf_number) do update set
            data_frete = excluded.data_frete,
            tipo_frete = excluded.tipo_frete,
            minuta = excluded.minuta,
            cte = excluded.cte,
            serie = excluded.serie,
            emissao_cte = excluded.emissao_cte,
            destinatario = excluded.destinatario,
            cidade_destinatario = excluded.cidade_destinatario,
            uf_destinatario = excluded.uf_destinatario,
            volumes = excluded.volumes,
            peso_real = excluded.peso_real,
            valor_nf = excluded.valor_nf,
            total_frete = excluded.total_frete,
            prazo_entrega = excluded.prazo_entrega,
            ultima_ocorrencia = excluded.ultima_ocorrencia,
            data_ultima_ocorrencia = excluded.data_ultima_ocorrencia,
            occurrence_ts = excluded.occurrence_ts,
            source_filename = excluded.source_filename,
            updated_at = excluded.updated_at
        where excluded.occurrence_ts is not null
          and (tc.occurrence_ts is null or excluded.occurrence_ts > tc.occurrence_ts);

        update public.tracking_history set nf_number = clean where nf_number = r.nf_number;
        delete from public.tracking_current where nf_number = r.nf_number;
        delete from public.invoices where nf_number = r.nf_number;
    end loop;
end;
$$;

-- ---------------------------------------------------------------------
-- 4. Fuso horário das ocorrências já gravadas (uso único)
-- ---------------------------------------------------------------------
do $$
begin
    if not exists (select 1 from public.app_migrations where name = 'v5_occurrence_ts_timezone') then
        update public.tracking_current
           set occurrence_ts = (occurrence_ts at time zone 'UTC') at time zone 'America/Manaus'
         where occurrence_ts is not null;
        update public.tracking_history
           set occurrence_ts = (occurrence_ts at time zone 'UTC') at time zone 'America/Manaus'
         where occurrence_ts is not null;
        insert into public.app_migrations (name) values ('v5_occurrence_ts_timezone');
    end if;
end;
$$;
