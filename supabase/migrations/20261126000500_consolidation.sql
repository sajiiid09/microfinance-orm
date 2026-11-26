set search_path = mf_orm, pg_catalog;

create table branch_project_mappings (
    office_code text not null references offices(code),
    project_code text not null references projects(code),
    consolidated_code text not null references projects(code),
    primary key (office_code, project_code)
);

create table branch_submissions (
    id uuid primary key default gen_random_uuid(),
    office_code text not null,
    month date not null,
    actor uuid not null references staff(user_id),
    submitted_at timestamptz not null default now(),
    received_by uuid references staff(user_id),
    received_at timestamptz,
    reviewed_by uuid references staff(user_id),
    reviewed_at timestamptz,
    unique (office_code, month),
    foreign key (office_code, month) references closed_periods(office_code, month)
);
create index branch_submissions_month on branch_submissions(month, office_code);

create table branch_snapshot_lines (
    submission_id uuid not null references branch_submissions(id),
    project_code text not null references projects(code),
    account_code text not null references accounts(code),
    debit numeric not null check (debit >= 0),
    credit numeric not null check (credit >= 0),
    primary key (submission_id, project_code, account_code)
);

grant select, insert on branch_project_mappings, branch_submissions, branch_snapshot_lines to mf_orm_reader;
grant update (consolidated_code) on branch_project_mappings to mf_orm_reader;
grant update (received_by, received_at, reviewed_by, reviewed_at) on branch_submissions to mf_orm_reader;
