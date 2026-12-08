-- =====================================================================
--  Reminder App - skema database Supabase
--  Cara pakai: Supabase Dashboard -> SQL Editor -> New query -> paste -> Run
--  Aman dijalankan sekali di project baru.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. TABEL
-- ---------------------------------------------------------------------

-- Profil user (nama tampilan). Dibuat otomatis lewat trigger saat sign up.
create table public.profiles (
  id           uuid primary key references auth.users(id) on delete cascade,
  display_name text not null,
  created_at   timestamptz not null default now()
);

-- Tim. Anggota gabung pakai invite_code.
create table public.teams (
  id          uuid primary key default gen_random_uuid(),
  name        text not null,
  invite_code text not null unique
              default upper(substr(md5(random()::text || clock_timestamp()::text), 1, 8)),
  created_by  uuid not null default auth.uid() references public.profiles(id),
  created_at  timestamptz not null default now()
);

create table public.team_members (
  team_id   uuid not null references public.teams(id) on delete cascade,
  user_id   uuid not null references public.profiles(id) on delete cascade,
  role      text not null default 'member' check (role in ('owner', 'member')),
  joined_at timestamptz not null default now(),
  primary key (team_id, user_id)
);

-- Note. kind = 'text' atau 'code' (untuk kirim code panjang).
create table public.notes (
  id         uuid primary key default gen_random_uuid(),
  team_id    uuid not null references public.teams(id) on delete cascade,
  author_id  uuid not null default auth.uid() references public.profiles(id),
  title      text not null default '',
  body       text not null default '',
  kind       text not null default 'text' check (kind in ('text', 'code')),
  language   text,                       -- misal 'python', dipakai buat syntax highlight
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Penerima note. Inilah yang bikin "hapus buat gua" vs "hapus buat semua":
--   hidden = true  -> note disembunyiin cuma buat penerima itu
--   hapus baris di tabel notes (oleh pembuat) -> hilang buat semua
create table public.note_recipients (
  note_id uuid not null references public.notes(id) on delete cascade,
  user_id uuid not null references public.profiles(id) on delete cascade,
  is_read boolean not null default false,
  hidden  boolean not null default false,
  primary key (note_id, user_id)
);

-- Checklist item di dalam note.
create table public.checklist_items (
  id       uuid primary key default gen_random_uuid(),
  note_id  uuid not null references public.notes(id) on delete cascade,
  text     text not null,
  done     boolean not null default false,
  position int not null default 0
);

-- Todo tim.
create table public.todos (
  id          uuid primary key default gen_random_uuid(),
  team_id     uuid not null references public.teams(id) on delete cascade,
  title       text not null,
  description text not null default '',
  assignee_id uuid references public.profiles(id) on delete set null,
  deadline    timestamptz,
  status      text not null default 'open' check (status in ('open', 'doing', 'done')),
  created_by  uuid not null default auth.uid() references public.profiles(id),
  created_at  timestamptz not null default now()
);

create index notes_team_created_idx   on public.notes (team_id, created_at desc);
create index recipients_user_idx      on public.note_recipients (user_id);
create index checklist_note_idx       on public.checklist_items (note_id, position);
create index todos_team_idx           on public.todos (team_id, status);

-- ---------------------------------------------------------------------
-- 2. FUNGSI BANTU (security definer supaya policy RLS ga saling rekursif)
-- ---------------------------------------------------------------------

create or replace function public.is_team_member(tid uuid, uid uuid default auth.uid())
returns boolean language sql security definer stable set search_path = public as $$
  select exists (select 1 from team_members where team_id = tid and user_id = uid);
$$;

create or replace function public.shares_team_with(other uuid)
returns boolean language sql security definer stable set search_path = public as $$
  select exists (
    select 1
    from team_members a
    join team_members b on a.team_id = b.team_id
    where a.user_id = auth.uid() and b.user_id = other
  );
$$;

create or replace function public.is_note_author(nid uuid)
returns boolean language sql security definer stable set search_path = public as $$
  select exists (select 1 from notes where id = nid and author_id = auth.uid());
$$;

create or replace function public.is_note_recipient(nid uuid)
returns boolean language sql security definer stable set search_path = public as $$
  select exists (select 1 from note_recipients where note_id = nid and user_id = auth.uid());
$$;

create or replace function public.can_see_note(nid uuid)
returns boolean language sql security definer stable set search_path = public as $$
  select public.is_note_author(nid) or public.is_note_recipient(nid);
$$;

-- ---------------------------------------------------------------------
-- 3. TRIGGER: bikin profil otomatis saat user baru daftar
-- ---------------------------------------------------------------------

create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, display_name)
  values (
    new.id,
    coalesce(nullif(new.raw_user_meta_data->>'display_name', ''), split_part(new.email, '@', 1))
  );
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- Update updated_at otomatis di notes
create or replace function public.touch_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create trigger notes_touch_updated_at
  before update on public.notes
  for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------------
-- 4. FUNGSI RPC: bikin tim & gabung tim (maks 10 orang)
-- ---------------------------------------------------------------------

create or replace function public.create_team(team_name text)
returns public.teams
language plpgsql security definer set search_path = public as $$
declare
  t public.teams;
begin
  if auth.uid() is null then
    raise exception 'Belum login';
  end if;
  if length(trim(team_name)) = 0 then
    raise exception 'Nama tim ga boleh kosong';
  end if;

  insert into teams (name, created_by) values (trim(team_name), auth.uid())
  returning * into t;

  insert into team_members (team_id, user_id, role) values (t.id, auth.uid(), 'owner');
  return t;
end;
$$;

create or replace function public.join_team(code text)
returns public.teams
language plpgsql security definer set search_path = public as $$
declare
  t public.teams;
  member_count int;
begin
  if auth.uid() is null then
    raise exception 'Belum login';
  end if;

  select * into t from teams where invite_code = upper(trim(code));
  if not found then
    raise exception 'Kode undangan ga valid';
  end if;

  select count(*) into member_count from team_members where team_id = t.id;
  if member_count >= 10 and not exists (
    select 1 from team_members where team_id = t.id and user_id = auth.uid()
  ) then
    raise exception 'Tim udah penuh (maks 10 orang)';
  end if;

  insert into team_members (team_id, user_id) values (t.id, auth.uid())
  on conflict do nothing;

  return t;
end;
$$;

-- ---------------------------------------------------------------------
-- 5. ROW LEVEL SECURITY
--    Tanpa ini, siapa pun yang punya anon key bisa baca semua data.
-- ---------------------------------------------------------------------

alter table public.profiles        enable row level security;
alter table public.teams           enable row level security;
alter table public.team_members    enable row level security;
alter table public.notes           enable row level security;
alter table public.note_recipients enable row level security;
alter table public.checklist_items enable row level security;
alter table public.todos           enable row level security;

-- profiles: lihat diri sendiri + orang sesama tim
create policy "profiles_select" on public.profiles
  for select to authenticated
  using (id = auth.uid() or public.shares_team_with(id));
create policy "profiles_update_own" on public.profiles
  for update to authenticated
  using (id = auth.uid()) with check (id = auth.uid());

-- teams: cuma anggota yang bisa lihat. Insert lewat create_team().
create policy "teams_select" on public.teams
  for select to authenticated
  using (public.is_team_member(id));
create policy "teams_delete_creator" on public.teams
  for delete to authenticated
  using (created_by = auth.uid());

-- team_members: lihat sesama anggota, boleh keluar tim sendiri. Insert lewat join_team().
create policy "members_select" on public.team_members
  for select to authenticated
  using (public.is_team_member(team_id));
create policy "members_leave" on public.team_members
  for delete to authenticated
  using (user_id = auth.uid());

-- notes: kelihatan buat pembuat + penerima. Edit/hapus cuma pembuat.
create policy "notes_select" on public.notes
  for select to authenticated
  using (author_id = auth.uid() or public.is_note_recipient(id));
create policy "notes_insert" on public.notes
  for insert to authenticated
  with check (author_id = auth.uid() and public.is_team_member(team_id));
create policy "notes_update_author" on public.notes
  for update to authenticated
  using (author_id = auth.uid()) with check (author_id = auth.uid());
create policy "notes_delete_author" on public.notes
  for delete to authenticated
  using (author_id = auth.uid());

-- note_recipients: penerima lihat barisnya sendiri, pembuat lihat semua penerima.
-- Penerima cuma boleh ubah is_read & hidden (dikunci lewat GRANT di bawah).
create policy "recipients_select" on public.note_recipients
  for select to authenticated
  using (user_id = auth.uid() or public.is_note_author(note_id));
create policy "recipients_insert_author" on public.note_recipients
  for insert to authenticated
  with check (
    public.is_note_author(note_id)
    and exists (
      select 1 from public.notes n
      where n.id = note_id and public.is_team_member(n.team_id, user_id)
    )
  );
create policy "recipients_update_own" on public.note_recipients
  for update to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "recipients_delete_author" on public.note_recipients
  for delete to authenticated
  using (public.is_note_author(note_id));

revoke update on public.note_recipients from authenticated;
grant  update (is_read, hidden) on public.note_recipients to authenticated;

-- checklist_items: semua yang bisa lihat note boleh centang. Tambah/hapus item cuma pembuat.
create policy "checklist_select" on public.checklist_items
  for select to authenticated
  using (public.can_see_note(note_id));
create policy "checklist_insert_author" on public.checklist_items
  for insert to authenticated
  with check (public.is_note_author(note_id));
create policy "checklist_update_visible" on public.checklist_items
  for update to authenticated
  using (public.can_see_note(note_id)) with check (public.can_see_note(note_id));
create policy "checklist_delete_author" on public.checklist_items
  for delete to authenticated
  using (public.is_note_author(note_id));

revoke update on public.checklist_items from authenticated;
grant  update (done) on public.checklist_items to authenticated;

-- todos: semua anggota tim boleh lihat & update, hapus cuma pembuat.
create policy "todos_select" on public.todos
  for select to authenticated
  using (public.is_team_member(team_id));
create policy "todos_insert" on public.todos
  for insert to authenticated
  with check (public.is_team_member(team_id) and created_by = auth.uid());
create policy "todos_update" on public.todos
  for update to authenticated
  using (public.is_team_member(team_id)) with check (public.is_team_member(team_id));
create policy "todos_delete_creator" on public.todos
  for delete to authenticated
  using (created_by = auth.uid());

-- ---------------------------------------------------------------------
-- 6. REALTIME (buat notifikasi). Realtime tetap ikut aturan RLS di atas.
-- ---------------------------------------------------------------------

alter publication supabase_realtime add table
  public.notes, public.note_recipients, public.todos, public.checklist_items;
