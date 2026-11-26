set search_path = mf_orm, pg_catalog;

create table insurance_products (
    code text primary key,
    name text not null,
    premium numeric(14,2) not null check (premium > 0),
    benefit_limit numeric(14,2) not null check (benefit_limit > 0)
);

create table insurance_policies (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    member_id uuid not null references members(id),
    product_code text not null references insurance_products(code),
    project_code text not null references projects(code),
    opened_on date not null
);
create index insurance_policies_office on insurance_policies(office_code);
create index insurance_policies_member on insurance_policies(member_id);

create table insurance_premiums (
    policy_id uuid not null references insurance_policies(id),
    month date not null,
    voucher_id uuid not null unique references vouchers(id),
    primary key (policy_id, month)
);

create table insurance_claims (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    policy_id uuid not null references insurance_policies(id),
    claim_date date not null,
    amount numeric(14,2) not null check (amount > 0),
    reason text not null,
    filed_by uuid not null references staff(user_id),
    status text not null default 'filed' check (status in ('filed','approved','rejected','paid')),
    decided_by uuid references staff(user_id),
    voucher_id uuid unique references vouchers(id)
);
create index insurance_claims_office on insurance_claims(office_code);
create index insurance_claims_policy on insurance_claims(policy_id);

create table assets (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    project_code text not null references projects(code),
    code text not null,
    name text not null,
    location text not null,
    acquired_on date not null,
    cost numeric(14,2) not null check (cost > 0),
    useful_months integer not null check (useful_months between 1 and 240),
    acquisition_id uuid not null unique references vouchers(id),
    disposed_on date,
    unique (office_code, code)
);

create table depreciation_entries (
    asset_id uuid not null references assets(id),
    month date not null,
    amount numeric(14,2) not null check (amount > 0),
    voucher_id uuid not null unique references vouchers(id),
    primary key (asset_id, month)
);

create table asset_disposals (
    asset_id uuid primary key references assets(id),
    proceeds numeric(14,2) not null check (proceeds >= 0),
    voucher_id uuid not null unique references vouchers(id)
);

create table payroll_runs (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    employee_id uuid not null references staff(user_id),
    project_code text not null references projects(code),
    month date not null,
    gross numeric(14,2) not null check (gross > 0),
    deductions numeric(14,2) not null check (deductions >= 0 and deductions < gross),
    created_by uuid not null references staff(user_id),
    approved_by uuid references staff(user_id),
    voucher_id uuid unique references vouchers(id),
    unique (office_code, employee_id, month)
);

create table officer_targets (
    id uuid primary key default gen_random_uuid(),
    office_code text not null references offices(code),
    officer_id uuid not null references staff(user_id),
    project_code text not null references projects(code),
    month date not null,
    target numeric(14,2) not null check (target > 0),
    rate numeric(5,2) not null check (rate > 0 and rate <= 100),
    created_by uuid not null references staff(user_id),
    actual numeric,
    voucher_id uuid unique references vouchers(id),
    unique (office_code, officer_id, month)
);

grant select, insert on insurance_products, insurance_policies, insurance_premiums, insurance_claims,
    assets, depreciation_entries, asset_disposals, payroll_runs, officer_targets to mf_orm_reader;
grant update (status, decided_by, voucher_id) on insurance_claims to mf_orm_reader;
grant update (disposed_on) on assets to mf_orm_reader;
grant update (approved_by, voucher_id) on payroll_runs to mf_orm_reader;
grant update (actual, voucher_id) on officer_targets to mf_orm_reader;
