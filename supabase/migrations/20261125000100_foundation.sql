create schema mf_orm;

create role mf_orm_reader nologin;
revoke all on schema mf_orm from public, anon, authenticated;
grant usage on schema mf_orm to mf_orm_reader;

create table mf_orm.offices (
    code text primary key,
    name_en text not null,
    name_bn text not null,
    kind text not null check (kind in ('head_office', 'region', 'branch')),
    parent_code text references mf_orm.offices(code),
    check ((kind = 'head_office') = (parent_code is null)),
    check (parent_code is distinct from code)
);
create index offices_parent_idx on mf_orm.offices (parent_code);

create table mf_orm.staff (
    user_id uuid primary key references auth.users(id),
    display_name text not null,
    role text not null check (role in (
        'credit_officer', 'cashier', 'supervisor', 'accountant',
        'regional_manager', 'head_office', 'specialist', 'administrator'
    )),
    office_code text not null references mf_orm.offices(code),
    active boolean not null default true
);
create index staff_office_idx on mf_orm.staff (office_code);

grant select on mf_orm.offices, mf_orm.staff to mf_orm_reader;
