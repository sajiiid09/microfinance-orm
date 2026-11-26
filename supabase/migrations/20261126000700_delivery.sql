set search_path = mf_orm, pg_catalog;

create table import_batches (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    channel text not null check (channel in ('member_csv','handheld')),
    actor uuid not null references staff(user_id),
    created_at timestamptz not null default now()
);
create index import_batches_office on import_batches(office_code, created_at);

create table provider_events (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    channel text not null check (channel in ('wallet','handheld')),
    reference text not null,
    fingerprint text not null,
    status text not null check (status in ('applied','rejected')),
    reason text,
    voucher_id uuid unique references vouchers(id),
    actor uuid not null references staff(user_id),
    created_at timestamptz not null default now(),
    unique (office_code, channel, reference)
);

create table import_rows (
    batch_id uuid not null references import_batches(id),
    row_number integer not null check (row_number >= 2),
    status text not null check (status in ('applied','duplicate','rejected')),
    reason text,
    record_id uuid,
    primary key (batch_id, row_number)
);

create table staff_access_history (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    staff_id uuid not null references staff(user_id),
    actor uuid not null references staff(user_id),
    previous_role text not null,
    new_role text not null,
    previous_active boolean not null,
    new_active boolean not null,
    reason text not null,
    created_at timestamptz not null default now()
);
create index staff_access_history_office on staff_access_history(office_code, created_at);

create function mf_orm.change_branch_staff(
    request_actor uuid, branch text, target uuid, target_role text, target_active boolean, change_reason text
) returns mf_orm.staff_access_history
language plpgsql security definer set search_path = pg_catalog, mf_orm
as $$
declare
    prior mf_orm.staff;
    entry mf_orm.staff_access_history;
begin
    if request_actor = target or target_role not in ('credit_officer','supervisor','cashier','accountant','specialist')
       or not exists (select 1 from mf_orm.staff s where s.user_id = request_actor
                      and s.role = 'administrator' and s.active)
       or not exists (select 1 from mf_orm.offices where code = branch and kind = 'branch') then
        raise insufficient_privilege using message = 'staff administration denied';
    end if;
    select * into strict prior from mf_orm.staff where user_id = target and office_code = branch
        and role in ('credit_officer','supervisor','cashier','accountant','specialist') for update;
    update mf_orm.staff set role = target_role, active = target_active where user_id = target;
    insert into mf_orm.staff_access_history
        (office_code, staff_id, actor, previous_role, new_role, previous_active, new_active, reason)
    values (branch, target, request_actor, prior.role, target_role, prior.active, target_active, change_reason)
    returning * into entry;
    return entry;
end;
$$;
revoke all on function mf_orm.change_branch_staff(uuid,text,uuid,text,boolean,text) from public;
grant execute on function mf_orm.change_branch_staff(uuid,text,uuid,text,boolean,text) to mf_orm_reader;

create table recovery_history (
    id uuid primary key default gen_random_uuid(),
    kind text not null check (kind in ('backup','restore_rehearsal')),
    status text not null check (status in ('verified','failed')),
    digest text,
    detail text not null,
    created_at timestamptz not null default now()
);

grant select, insert on import_batches, import_rows, provider_events to mf_orm_reader;
grant select on staff_access_history, recovery_history to mf_orm_reader;
