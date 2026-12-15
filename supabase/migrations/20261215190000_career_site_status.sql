-- Result of the last time the robot read each career page, shown on the "Sites de carreira" screen.
alter table public.sites_carreira add column last_checked_at timestamptz;
alter table public.sites_carreira add column last_found_count integer;
alter table public.sites_carreira add column last_error text;
