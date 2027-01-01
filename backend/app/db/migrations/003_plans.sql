create table plans (
    id uuid primary key,
    created_at timestamptz not null default now(),
    store text not null,
    location_id text,
    budget_cents integer not null check (budget_cents > 0),
    meals integer not null check (meals > 0),
    variety text not null,
    diets text[] not null,
    allergies text[] not null
);

comment on table plans is 'No prices, products, calorie targets or body stats are saved.';

create table plan_recipes (
    plan_id uuid not null references plans (id) on delete cascade,
    recipe_id integer not null references recipes (id) on delete cascade,
    meals integer not null check (meals > 0),
    primary key (plan_id, recipe_id)
);

create index plan_recipes_recipe_id on plan_recipes (recipe_id);

alter table plans enable row level security;
alter table plan_recipes enable row level security;

revoke all on plans, plan_recipes from anon, authenticated;
