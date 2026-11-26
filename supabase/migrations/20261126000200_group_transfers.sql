set search_path = mf_orm, pg_catalog;

alter table field_groups add column active boolean not null default true;
grant update (active) on field_groups to mf_orm_reader;

create table group_transfers (
    id uuid primary key default gen_random_uuid(),
    source_group uuid not null unique references field_groups(id),
    destination_group uuid not null unique references field_groups(id),
    actor uuid not null references staff(user_id),
    reason text not null,
    transferred_at timestamptz not null default now()
);
grant select, insert on group_transfers to mf_orm_reader;
