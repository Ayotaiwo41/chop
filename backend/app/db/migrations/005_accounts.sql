create table saved_plans (
    user_id uuid not null references auth.users (id) on delete cascade,
    plan_id uuid not null references plans (id) on delete cascade,
    saved_at timestamptz not null default now(),
    primary key (user_id, plan_id)
);

create table favorite_recipes (
    user_id uuid not null references auth.users (id) on delete cascade,
    recipe_id integer not null references recipes (id) on delete cascade,
    saved_at timestamptz not null default now(),
    primary key (user_id, recipe_id)
);

create index saved_plans_plan_id on saved_plans (plan_id);
create index favorite_recipes_recipe_id on favorite_recipes (recipe_id);

comment on table saved_plans is 'Deleting the account deletes these rows. The shared plan itself stays, with no link to a person.';

alter table saved_plans enable row level security;
alter table favorite_recipes enable row level security;

revoke all on saved_plans, favorite_recipes from anon, authenticated;
