alter table plans add column gap_recipes jsonb not null default '[]';

comment on column plans.gap_recipes is 'AI drafts used in this plan, as [{recipe, meals}].';
