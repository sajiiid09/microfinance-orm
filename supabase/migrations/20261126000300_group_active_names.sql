alter table mf_orm.field_groups drop constraint field_groups_office_code_name_key;
create unique index field_groups_active_name on mf_orm.field_groups(office_code, name) where active;
