set search_path = mf_orm, pg_catalog;

create table field_groups (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    name text not null,
    officer_id uuid references staff(user_id),
    meeting_day integer not null check (meeting_day between 1 and 7),
    unique (office_code, name),
    unique (id, office_code)
);

create table members (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    group_id uuid not null,
    name text not null,
    phone text,
    joined_on date not null,
    active boolean not null default true,
    foreign key (group_id, office_code) references field_groups(id, office_code)
);
create index members_office on members(office_code, name);

create table passbooks (
    number text primary key,
    member_id uuid not null references members(id),
    issued_on date not null,
    actor uuid not null references staff(user_id),
    unique (member_id)
);

create table field_holidays (
    office_code text not null references offices(code),
    day date not null,
    name text not null,
    primary key (office_code, day)
);

create table member_transfers (
    id uuid primary key default gen_random_uuid(),
    member_id uuid not null references members(id),
    source_group uuid not null references field_groups(id),
    destination_group uuid not null references field_groups(id),
    actor uuid not null references staff(user_id),
    reason text not null,
    transferred_at timestamptz not null default now()
);
create index member_transfers_member on member_transfers(member_id);

create table accounts (
    code text primary key,
    name text not null,
    kind text not null check (kind in ('asset','liability','equity','income','expense'))
);

create table projects (
    code text primary key,
    name text not null
);

create table closed_periods (
    office_code text not null references offices(code),
    month date not null check (extract(day from month) = 1),
    actor uuid not null references staff(user_id),
    closed_at timestamptz not null default now(),
    primary key (office_code, month)
);

create table vouchers (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    project_code text not null references projects(code),
    business_date date not null,
    memo text not null,
    source text not null check (source in ('manual','disbursement','repayment','waiver','write_off','reversal')),
    status text not null check (status in ('draft','approved','posted')),
    created_by uuid not null references staff(user_id),
    approved_by uuid references staff(user_id),
    posted_by uuid references staff(user_id),
    posted_at timestamptz,
    reverses uuid unique references vouchers(id),
    check ((status = 'posted') = (posted_at is not null and posted_by is not null))
);
create index vouchers_office on vouchers(office_code, business_date);

create table voucher_lines (
    voucher_id uuid not null references vouchers(id),
    position integer not null,
    account_code text not null references accounts(code),
    debit numeric(14,2) not null check (debit >= 0),
    credit numeric(14,2) not null check (credit >= 0),
    check ((debit > 0) <> (credit > 0)),
    primary key (voucher_id, position)
);

create table loan_products (
    code text primary key,
    name text not null,
    rate numeric(5,2) not null check (rate between 0 and 100),
    installments integer not null check (installments between 1 and 52)
);

create table loans (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    member_id uuid not null references members(id),
    product_code text not null references loan_products(code),
    project_code text not null references projects(code),
    principal numeric(14,2) not null check (principal > 0),
    rate numeric(5,2) not null,
    installments integer not null,
    status text not null check (status in ('proposed','approved','rejected','active','settled','written_off','cancelled')),
    created_by uuid not null references staff(user_id),
    approved_by uuid references staff(user_id),
    disbursed_on date,
    disbursement_id uuid unique references vouchers(id)
);
create index loans_office on loans(office_code);
create index loans_member on loans(member_id);

create table installments (
    loan_id uuid not null references loans(id),
    number integer not null,
    due_date date not null,
    principal numeric(14,2) not null check (principal >= 0),
    interest numeric(14,2) not null check (interest >= 0),
    primary key (loan_id, number)
);

create table loan_events (
    voucher_id uuid primary key references vouchers(id),
    loan_id uuid not null references loans(id),
    principal numeric(14,2) not null,
    interest numeric(14,2) not null
);
create index loan_events_loan on loan_events(loan_id);

create table commands (
    actor uuid not null references staff(user_id),
    key uuid not null,
    fingerprint text not null,
    result jsonb not null,
    executed_at timestamptz not null default now(),
    primary key (actor, key)
);

-- The API identity can change operational records while staff and office directory stay read-only.
grant select, insert on field_groups, members, passbooks, field_holidays, member_transfers,
    accounts, projects, closed_periods, vouchers, voucher_lines, loan_products, loans,
    installments, loan_events, commands to mf_orm_reader;
grant update (officer_id) on field_groups to mf_orm_reader;
grant update (group_id, office_code, active) on members to mf_orm_reader;
grant update (status, approved_by, posted_by, posted_at) on vouchers to mf_orm_reader;
grant update (status, approved_by, disbursed_on, disbursement_id) on loans to mf_orm_reader;
