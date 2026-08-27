pragma foreign_keys = on;

create table operator (
    id integer primary key,
    normalized_name text not null
);

create index idx_operator_normalized_name
on operator(normalized_name);

create table zone (
    id integer primary key, 
    name text not null
);

create index idx_zone_name
on zone(name);

create table camera (
    id integer primary key,
    source_id text not null unique,
    lon real not null check (lon between -180 and 180),
    lat real not null check (lat between -90 and 90),

    angle real check (angle is null or (angle between 0 and 360)),
    direction real check ( direction is null or (direction between 0 and 360)),
    apparence text,

    title text,
    description text,
    zone_id integer,

    operator_id integer,
    operator_type text check(operator_type is null or operator_type in ('public', 'private')),

    foreign key (zone_id) 
        references zone(id)
        on delete set null,
    foreign key (operator_id)
        references operator(id)
        on delete set null
);

create virtual table camera_rtree using rtree(
    id,
    min_lon, max_lon,
    min_lat, max_lat
);
