create table ingredients (
    id integer primary key,
    slug text not null unique,
    name text not null,
    tab text not null,
    allergens text[],
    diets text[] not null,
    is_pantry boolean not null,
    safe_temp_f integer,
    search_term text not null,
    must_include text[] not null,
    must_exclude text[] not null,
    substitute_id integer references ingredients (id) deferrable initially deferred,
    fdc_id integer not null,
    kcal numeric not null check (kcal >= 0),
    protein_g numeric not null check (protein_g >= 0),
    carbs_g numeric not null check (carbs_g >= 0),
    fat_g numeric not null check (fat_g >= 0),
    fiber_g numeric not null check (fiber_g >= 0),
    sodium_mg numeric not null check (sodium_mg >= 0)
);

comment on column ingredients.allergens is 'Null means unknown, which counts as unsafe.';
comment on column ingredients.kcal is 'Nutrition columns are per 100 g.';

create table recipes (
    id integer primary key,
    slug text not null unique,
    name text not null,
    recipe_group text not null,
    cuisine text not null,
    meal_type text not null,
    minutes integer not null check (minutes > 0),
    equipment text[] not null,
    skill text not null,
    servings integer not null check (servings > 0),
    tip text not null,
    photo_url text,
    photo_credit text,
    allergens text[],
    diets text[] not null,
    kcal numeric not null,
    protein_g numeric not null,
    carbs_g numeric not null,
    fat_g numeric not null,
    fiber_g numeric not null,
    sodium_mg numeric not null
);

comment on column recipes.kcal is 'Macros are per serving, calculated from ingredient grams.';

create table recipe_ingredients (
    recipe_id integer not null references recipes (id) on delete cascade,
    ingredient_id integer not null references ingredients (id),
    grams integer not null check (grams > 0),
    primary key (recipe_id, ingredient_id)
);

create index recipe_ingredients_ingredient_id on recipe_ingredients (ingredient_id);

create table recipe_steps (
    recipe_id integer not null references recipes (id) on delete cascade,
    position integer not null check (position > 0),
    instruction text not null,
    primary key (recipe_id, position)
);

alter table schema_migrations enable row level security;
alter table ingredients enable row level security;
alter table recipes enable row level security;
alter table recipe_ingredients enable row level security;
alter table recipe_steps enable row level security;

revoke all on schema_migrations, ingredients, recipes, recipe_ingredients, recipe_steps
from anon, authenticated;
