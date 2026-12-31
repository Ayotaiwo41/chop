alter table ingredients
    add column usable_percent integer not null default 100 check (usable_percent between 1 and 100),
    add column grams_each integer check (grams_each > 0),
    add column grams_per_ml numeric check (grams_per_ml > 0),
    add column aisles text[] not null default '{}',
    add column min_package_grams integer not null default 1 check (min_package_grams > 0);

comment on column ingredients.usable_percent is 'Share of the package weight left after peel, stems or can liquid.';
comment on column ingredients.grams_each is 'Usable weight of one item sold by count.';
comment on column ingredients.aisles is 'Store aisles this may come from, so scented products never match.';
comment on column ingredients.min_package_grams is 'Keeps canned beans, sold in smaller sizes, from matching dry ones.';
