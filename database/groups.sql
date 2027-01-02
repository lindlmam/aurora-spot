-- Groups for the hunt: members, their last position while they share it, and sky reports.
-- The tables are in the schema "hunt", which the web API does not show. Phones can only call the functions hunt_* below.
-- There are no accounts: joining gives the phone a random secret, and every call needs it. Only a hash of it is stored here.
create schema hunt;
revoke all on schema hunt from public, anon, authenticated;

create table hunt.groups (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 1 and 40),
  code text not null unique,
  created timestamptz not null default now()
);
create table hunt.members (
  id uuid primary key default gen_random_uuid(),
  group_id uuid not null references hunt.groups on delete cascade,
  name text not null check (char_length(name) between 1 and 24),
  secret_hash text not null unique,
  owner boolean not null default false,
  created timestamptz not null default now(),
  seen timestamptz not null default now(),
  lat double precision check (lat between 60 and 75),
  lon double precision check (lon between 5 and 35),
  place text check (char_length(place) <= 60),
  at timestamptz,          -- when the phone measured the position
  share_until timestamptz  -- after this the position is deleted
);
create index on hunt.members (group_id);
create table hunt.reports (
  id bigint generated always as identity primary key,
  member_id uuid not null references hunt.members on delete cascade,
  kind text not null check (kind in ('clear','gaps','cloud','aurora','ask')),
  lat double precision check (lat between 60 and 75),
  lon double precision check (lon between 5 and 35),
  place text check (char_length(place) <= 60),
  at timestamptz not null default now()
);
create index on hunt.reports (member_id, at);
alter table hunt.groups enable row level security;
alter table hunt.members enable row level security;
alter table hunt.reports enable row level security;

create function hunt.hash(s text) returns text language sql immutable set search_path = '' as
$$ select encode(sha256(convert_to(coalesce(s, ''), 'utf8')), 'hex') $$;

create function hunt.new_secret() returns text language sql volatile set search_path = '' as
$$ select replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '') $$;

-- Deletes what is no longer needed: positions after the sharing time, reports after 12 hours, groups nobody opened for 60 days.
create function hunt.clean() returns void language sql set search_path = '' as $$
  update hunt.members set lat = null, lon = null, place = null, at = null, share_until = null where share_until <= now();
  delete from hunt.reports where at < now() - interval '12 hours';
  delete from hunt.groups g where g.created < now() - interval '1 day'
    and not exists (select 1 from hunt.members m where m.group_id = g.id and m.seen > now() - interval '60 days');
$$;

create function hunt.me(secret text) returns hunt.members language plpgsql set search_path = '' as $$
declare m hunt.members;
begin
  update hunt.members set seen = now() where secret_hash = hunt.hash(secret) returning * into m;
  if m.id is null then raise exception 'not_a_member'; end if;
  return m;
end $$;

-- What a member may see: only the own group.
create function hunt.state(m hunt.members) returns json language sql stable set search_path = '' as $$
  select json_build_object('me', m.id, 'owner', m.owner, 'group', g.name, 'code', g.code, 'now', now(),
    'members', (select json_agg(json_build_object('id', x.id, 'name', x.name,
        'lat', case when x.share_until > now() then x.lat end, 'lon', case when x.share_until > now() then x.lon end,
        'place', case when x.share_until > now() then x.place end, 'at', case when x.share_until > now() then x.at end,
        'until', case when x.share_until > now() then x.share_until end) order by x.created)
      from hunt.members x where x.group_id = m.group_id),
    'reports', (select coalesce(json_agg(r order by r.at desc), '[]') from (
      select r.id, r.member_id as member, r.kind, r.lat, r.lon, r.place, r.at from hunt.reports r join hunt.members x on x.id = r.member_id
      where x.group_id = m.group_id and r.at > now() - interval '12 hours' order by r.at desc limit 60) r))
  from hunt.groups g where g.id = m.group_id $$;

create function hunt.add(gid uuid, my_name text, is_owner boolean) returns json language plpgsql set search_path = '' as $$
declare s text := hunt.new_secret(); m hunt.members;
begin
  insert into hunt.members (group_id, name, secret_hash, owner) values (gid, left(trim(my_name), 24), hunt.hash(s), is_owner) returning * into m;
  return json_build_object('secret', s, 'state', hunt.state(m));
end $$;

create function public.hunt_create(group_name text, my_name text) returns json language plpgsql security definer set search_path = '' as $$
declare gid uuid;
begin
  perform hunt.clean();
  -- The page is public, so this stops a stranger from filling the free database.
  if (select count(*) from hunt.groups) >= 200 or (select count(*) from hunt.groups where created > now() - interval '1 hour') >= 20 then
    raise exception 'too_many_groups'; end if;
  insert into hunt.groups (name, code) values (left(trim(group_name), 40), replace(gen_random_uuid()::text, '-', '')) returning id into gid;
  return hunt.add(gid, my_name, true);
end $$;

create function public.hunt_join(invite text, my_name text) returns json language plpgsql security definer set search_path = '' as $$
declare gid uuid;
begin
  select id into gid from hunt.groups where code = invite for update;
  if gid is null then raise exception 'bad_invite'; end if;
  if (select count(*) from hunt.members where group_id = gid) >= 40 then raise exception 'group_full'; end if;
  return hunt.add(gid, my_name, false);
end $$;

create function public.hunt_state(secret text) returns json language plpgsql security definer set search_path = '' as $$
begin return hunt.state(hunt.me(secret)); end $$;

-- Keeps only the newest position. Sharing ends by itself, after 12 hours at the latest.
create function public.hunt_share(secret text, lat double precision, lon double precision, place text, at timestamptz, share_until timestamptz)
returns json language plpgsql security definer set search_path = '' as $$
declare m hunt.members := hunt.me(secret);
begin
  perform hunt.clean();
  update hunt.members x set lat = hunt_share.lat, lon = hunt_share.lon, place = left(hunt_share.place, 60), at = least(hunt_share.at, now()),
    share_until = least(hunt_share.share_until, now() + interval '12 hours') where x.id = m.id returning * into m;
  return hunt.state(m);
end $$;

create function public.hunt_stop(secret text) returns json language plpgsql security definer set search_path = '' as $$
declare m hunt.members := hunt.me(secret);
begin
  update hunt.members x set lat = null, lon = null, place = null, at = null, share_until = null where x.id = m.id returning * into m;
  return hunt.state(m);
end $$;

create function public.hunt_report(secret text, kind text, lat double precision, lon double precision, place text)
returns json language plpgsql security definer set search_path = '' as $$
declare m hunt.members := hunt.me(secret);
begin
  if (select count(*) from hunt.reports r where r.member_id = m.id and r.at > now() - interval '1 hour') >= 40 then raise exception 'too_many_reports'; end if;
  insert into hunt.reports (member_id, kind, lat, lon, place) values (m.id, hunt_report.kind, hunt_report.lat, hunt_report.lon, left(hunt_report.place, 60));
  return hunt.state(m);
end $$;

create function public.hunt_unreport(secret text, report bigint) returns json language plpgsql security definer set search_path = '' as $$
declare m hunt.members := hunt.me(secret);
begin delete from hunt.reports r where r.id = report and r.member_id = m.id; return hunt.state(m); end $$;

-- Deletes the member with everything stored about them. The longest member takes over, an empty group is deleted.
create function public.hunt_leave(secret text) returns void language plpgsql security definer set search_path = '' as $$
declare m hunt.members := hunt.me(secret);
begin
  perform 1 from hunt.groups g where g.id = m.group_id for update;
  delete from hunt.members x where x.id = m.id;
  if not exists (select 1 from hunt.members x where x.group_id = m.group_id) then delete from hunt.groups g where g.id = m.group_id;
  elsif not exists (select 1 from hunt.members x where x.group_id = m.group_id and x.owner) then
    update hunt.members x set owner = true where x.id = (select y.id from hunt.members y where y.group_id = m.group_id order by y.created limit 1); end if;
end $$;

-- Only who made the group: remove someone. The invite link changes too, so that they cannot come back with the old one.
create function public.hunt_remove(secret text, member uuid) returns json language plpgsql security definer set search_path = '' as $$
declare m hunt.members := hunt.me(secret);
begin
  if not m.owner then raise exception 'not_allowed'; end if;
  delete from hunt.members x where x.id = member and x.group_id = m.group_id and x.id <> m.id;
  update hunt.groups g set code = replace(gen_random_uuid()::text, '-', '') where g.id = m.group_id;
  return hunt.state(m);
end $$;

revoke all on all tables in schema hunt from public, anon, authenticated;
revoke execute on all functions in schema hunt from public, anon, authenticated;
do $$ declare f regprocedure; begin
  for f in select p.oid::regprocedure from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and p.proname like 'hunt\_%' loop
    execute format('revoke execute on function %s from public, authenticated', f);
    execute format('grant execute on function %s to anon', f);
  end loop; end $$;

-- Cleans up every hour, also when nobody opens the page.
create extension if not exists pg_cron;
select cron.schedule('hunt-clean', '17 * * * *', 'select hunt.clean()');
