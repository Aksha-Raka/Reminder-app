# Reminder App

> A lightweight desktop app for small teams (2–10 people) to share notes, long code snippets, checklists and to-dos, with desktop notifications that keep working while the app sits in the system tray.

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![PyQt6](https://img.shields.io/badge/UI-PyQt6-41cd52)
![Supabase](https://img.shields.io/badge/backend-Supabase-3ecf8e)
![Platform](https://img.shields.io/badge/platform-Windows-0078d4)
![Status](https://img.shields.io/badge/status-early%20development-orange)

> **Status: early development.** The foundation (database schema, authentication, team handling, system tray) is in place. Feature work is tracked in the [roadmap](#roadmap).

## Table of contents

- [Features](#features)
- [How it works](#how-it-works)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Usage](#usage)
- [Data model and security](#data-model-and-security)
- [Roadmap](#roadmap)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [License](#license)

## Features

| Feature | Description | Status |
|---|---|---|
| Accounts and teams | Sign up, log in, create a team, join with an invite code (max 10 members) | In progress |
| Send notes | Send a note to selected teammates in your team | Planned |
| Note history | Browse, search and filter older notes | Planned |
| Delete for me / for everyone | Recipients can hide a note for themselves; only the author can delete it for everybody | Planned |
| Checklists | Checklist items inside a note, checked off collaboratively | Planned |
| To-do list | Team to-dos with assignee, deadline and status | Planned |
| Notifications | Native desktop toast notifications, even when the main window is closed | Planned |
| Long code snippets | Send long code as monospaced text with syntax highlighting | Planned |
| Simple UI/UX | Sidebar navigation, clean and minimal | Planned |

## How it works

```mermaid
flowchart TD
    A([Open app]) --> B{Saved session?}
    B -- yes --> C{Has a team?}
    B -- no --> D[Log in or sign up]
    D --> C
    C -- no --> E[Create a team or join with a code]
    E --> F[Main window]
    C -- yes --> F
    F --> G[Notes and code snippets]
    F --> H[To-dos and checklists]
    F --> I[System tray and notifications]
```

Closing the main window does not quit the app. It hides to the system tray, where it keeps listening for new notes and to-dos so notifications still arrive. Use **Quit** from the tray menu to exit completely.

More diagrams (layers, sequence of sending a note, notification loop, database ER) are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Tech stack

| Layer | Technology |
|---|---|
| Desktop UI | [PyQt6](https://pypi.org/project/PyQt6/) |
| Backend | [Supabase](https://supabase.com) (PostgreSQL, Auth, Realtime) |
| Python client | [`supabase-py`](https://pypi.org/project/supabase/) |
| Configuration | [`python-dotenv`](https://pypi.org/project/python-dotenv/) |

## Project structure

```
Reminder-app/
├── assets/                  # icons and images (tray icon: icon.png)
├── core/
│   ├── supabase_client.py   # connection and local session storage
│   ├── auth_service.py      # sign up, log in, log out, restore session
│   ├── team_service.py      # create team, join team, list teams
│   ├── notes_service.py     # send, list, hide, delete notes
│   ├── todo_service.py      # to-dos
│   └── notifier.py          # system tray and toast notifications
├── ui/
│   ├── login_view.py        # login and sign-up form
│   ├── team_dialog.py       # create or join a team
│   ├── main_window.py       # sidebar + content area
│   ├── notes_view.py        # daftar note, detail, form kirim note
│   └── todo_view.py         # daftar todo
├── supabase/
│   └── schema.sql           # database schema, RLS policies, RPC functions
├── docs/
│   ├── ARCHITECTURE.md      # diagrams and design decisions
│   └── DEVELOPMENT.md       # development guide and conventions
├── main.py                  # entry point
├── requirements.txt
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## Getting started

### Prerequisites

- Python 3.10 or newer
- Git
- A free [Supabase](https://supabase.com) account
- Windows 10/11 (the primary target platform)

### 1. Clone the repository

```bash
git clone https://github.com/Aksha-Raka/Reminder-app.git
cd Reminder-app
```

### 2. Create a virtual environment and install dependencies

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Set up Supabase

1. Create a new project at [supabase.com](https://supabase.com). Choose the region closest to your team.
2. Open **SQL Editor**, create a new query, paste the whole content of [`supabase/schema.sql`](supabase/schema.sql) and run it. This creates the tables, Row Level Security policies, helper functions and realtime publication.
3. Go to **Authentication → Sign In / Providers → Email** and turn off **Confirm email** while developing. Turn it back on before real use.
4. Go to **Project Settings → API Keys** and copy the **Project URL** and the **publishable key** (`sb_publishable_...`).

> Never put the `sb_secret_...` / `service_role` key in this app or in the repository.

### 4. Configure environment variables

```bash
copy .env.example .env
```

Edit `.env`:

```env
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_ANON_KEY=sb_publishable_xxxxxxxx
```

`.env` is listed in `.gitignore` and must never be committed.

### 5. Run

```bash
python main.py
```

## Usage

1. **Sign up** with an email, password and display name, then log in.
2. **Create a team**, or **join** one with an 8-character invite code from a teammate. A team holds up to 10 people.
3. Share the invite code (shown in the window header) with your teammates.
4. Use the sidebar to switch between **Notes**, **To-dos** and **Checklists**.
5. Close the window to keep the app running in the system tray. Right-click the tray icon and choose **Quit** to exit.

## Data model and security

Data lives in a shared Supabase PostgreSQL database. Every table has **Row Level Security (RLS)** enabled, so the database itself enforces who can see or change what, even if someone calls the API directly with the public key.

| Table | Who can read it |
|---|---|
| `profiles` | yourself and people you share a team with |
| `teams`, `team_members` | members of the team |
| `notes` | the author and the recipients |
| `note_recipients` | the recipient (own row) and the note's author |
| `checklist_items` | anyone who can see the parent note |
| `todos` | members of the team |

Sending a note creates one row in `notes` and one row per recipient in `note_recipients`. That split is what makes **delete for me** (set `hidden = true` on your own recipient row) different from **delete for everyone** (the author deletes the note row, which cascades).

See the ER diagram in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#6-database-er-diagram).

## Roadmap

- [x] Database schema with RLS and RPC functions
- [x] Supabase connection and session handling
- [x] Login / sign-up screen (starter)
- [x] Create or join a team (starter)
- [x] Main window with sidebar and system tray (starter)
- [x] Notes: send, list, mark as read, hide, delete (starter, untested against a live project)
- [x] To-dos and checklists (starter)
- [x] Notifications via polling (Supabase Realtime later)
- [ ] Long code snippets with syntax highlighting
- [ ] Dark / light theme
- [ ] Start with Windows (autostart option)
- [ ] Windows installer / packaged `.exe`

## Documentation

- [Architecture and diagrams](docs/ARCHITECTURE.md)
- [Development guide](docs/DEVELOPMENT.md)

## Contributing

1. Create a branch from `main`: `git checkout -b feature/short-description`
2. Keep commits small and use [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `refactor:`).
3. Never commit secrets (`.env`, secret keys, database passwords).
4. Open a pull request with a short description of what changed and how you tested it.

Coding conventions and the recommended workflow for adding a feature are in the [development guide](docs/DEVELOPMENT.md).

## License

Distributed under the license in the [LICENSE](LICENSE) file.
