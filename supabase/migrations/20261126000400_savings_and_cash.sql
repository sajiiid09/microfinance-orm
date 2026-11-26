set search_path = mf_orm, pg_catalog;

alter table vouchers drop constraint vouchers_source_check;
alter table vouchers add constraint vouchers_source_check check (source in (
    'manual','disbursement','repayment','waiver','write_off','reversal',
    'savings_deposit','savings_withdrawal','savings_refund','savings_interest','savings_adjustment',
    'insurance_premium','insurance_claim','asset_acquisition','asset_depreciation','asset_disposal',
    'payroll','incentive'
));

create table savings_products (
    code text primary key,
    name text not null,
    kind text not null check (kind in ('ordinary','special')),
    rate numeric(5,2) not null check (rate between 0 and 100),
    term_months integer not null check (term_months between 0 and 120),
    check ((kind = 'special') = (term_months > 0))
);

create table savings_accounts (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    member_id uuid not null references members(id),
    product_code text not null references savings_products(code),
    project_code text not null references projects(code),
    opened_on date not null,
    nominee text,
    refunded_on date,
    unique (id, office_code)
);
create index savings_accounts_office on savings_accounts(office_code, member_id);
create index savings_accounts_member on savings_accounts(member_id);

create table savings_events (
    voucher_id uuid primary key references vouchers(id),
    account_id uuid not null references savings_accounts(id),
    amount numeric(14,2) not null check (amount <> 0)
);
create index savings_events_account on savings_events(account_id);

create table savings_interest_months (
    account_id uuid not null references savings_accounts(id),
    month date not null,
    voucher_id uuid not null unique references vouchers(id),
    primary key (account_id, month)
);

create table collection_receipts (
    voucher_id uuid primary key references vouchers(id),
    office_code text not null references offices(code),
    group_id uuid not null references field_groups(id),
    business_date date not null,
    category text not null check (category in ('loan','savings')),
    amount numeric(14,2) not null check (amount <> 0)
);
create index collection_receipts_scope on collection_receipts(office_code, business_date, group_id, category);

create table cash_handovers (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    group_id uuid not null references field_groups(id),
    business_date date not null,
    category text not null check (category in ('loan','savings')),
    officer_id uuid not null references staff(user_id),
    version integer not null check (version > 0),
    expected numeric(18,2) not null,
    received numeric(18,2) not null,
    reason text not null,
    actor uuid not null references staff(user_id),
    created_at timestamptz not null default now(),
    check (officer_id <> actor),
    unique (office_code, business_date, group_id, category, version)
);

create table closed_days (
    office_code text not null references offices(code),
    business_date date not null,
    collection_total numeric(18,2) not null,
    actor uuid not null references staff(user_id),
    closed_at timestamptz not null default now(),
    primary key (office_code, business_date)
);

grant select, insert on savings_products, savings_accounts, savings_events, savings_interest_months,
    collection_receipts, cash_handovers, closed_days to mf_orm_reader;
grant update (refunded_on) on savings_accounts to mf_orm_reader;
