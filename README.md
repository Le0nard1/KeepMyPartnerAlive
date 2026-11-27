# Habits

A small habit tracker that runs in the browser and can be added to the home screen. It works offline, and can optionally sync to a free Supabase database.

- Daily, weekly (x times per week, every 1–4 weeks) and custom-day habits (e.g. Mon/Wed/Fri)
- Counter habits: one big ＋ button, e.g. 💧 8 × 250 ml = 2 L, with sparkles on every tap
- Small **−** (reduce) and **↺** (reset to 0) buttons next to the big button
- The **+** button opens your habit list: add new ones, edit, reorder or delete existing ones
- Week strip with a progress ring for each day; tap a past day to fill in what you forgot
- Mascot that reacts to today's progress, streaks 🔥, suggested habits
- Color palettes (Peach, Pastel, Pink, Green), backup export/import (in the ⋯ menu)

## Host on GitHub Pages (as a second site next to an existing one)

Every repository can have its own Pages site. If `Le0nard1.github.io` is the existing website, this repo (`KeepMyPartnerAlive`) is served at **https://le0nard1.github.io/KeepMyPartnerAlive/** and doesn't touch the other site.

1. On GitHub: **New repository** → name `KeepMyPartnerAlive` → Public → *Create repository* (no README).
2. Push this folder:
   ```
   git init
   git add .
   git commit -m "Habits app"
   git branch -M main
   git remote add origin https://github.com/Le0nard1/KeepMyPartnerAlive.git
   git push -u origin main
   ```
   (Or on the web: *uploading an existing file* → drag in `index.html`, `manifest.webmanifest`, `sw.js`, `icons/`, `mascot/` → commit.)
3. Repo → **Settings → Pages** → Source: *Deploy from a branch* → Branch `main`, folder `/ (root)` → Save.
4. After about a minute it's live at `https://le0nard1.github.io/KeepMyPartnerAlive/`.

If the existing website uses a custom domain, the new site is served under that domain instead, e.g. `https://yourdomain.com/KeepMyPartnerAlive/`.

## Cloud sync with Supabase (optional, free)

Without this the app keeps data on the phone only (localStorage). With it, every change is also saved to a database.

1. Create a free account and a new project on [supabase.com](https://supabase.com).
2. **SQL Editor** → paste the contents of `supabase.sql` → *Run*. This creates one table, `habit_data`, with row-level security.
3. **Authentication → Sign In / Providers** → turn on **Allow anonymous sign-ins** → Save.
4. **Project Settings → API**: copy the *Project URL* and the *anon public* key into the top of the `<script>` in `index.html`:
   ```js
   const SUPABASE_URL = 'https://xxxx.supabase.co';
   const SUPABASE_KEY = 'eyJ...';
   ```
   The anon key is meant to be public; row-level security makes sure each user only sees their own row.
5. Push the change. ⋯ → Settings now shows "☁️ Synced to the cloud".

How it works now: each device signs in as an anonymous user, and the whole app state is stored as one JSON row (last write wins). Later, real accounts can be added by letting an anonymous user add an email (`supabase.auth.updateUser({ email })`); they keep the same user id, so the data stays.

Good to know: free Supabase projects pause after about a week with no activity (daily use keeps it awake; a paused project can be resumed in the dashboard, and the app keeps working locally meanwhile). Until accounts exist, deleting the home-screen app also loses the link to that cloud row, so ⋯ → *Export backup* is still useful.

## Add it to the phone

- **iPhone:** open the link in **Safari** → Share → **Add to Home Screen**.
- **Android:** open it in Chrome → ⋮ → **Install app** / *Add to Home screen*.

## Mascot

Put PNGs (square, transparent background, ~512 px) in `mascot/`: `idle.png`, and optionally `happy.png`, `sleepy.png`, `party.png`. Without them a 🐱 emoji is shown.

## Good to know

- On iPhone, the home-screen app has its own storage, separate from Safari, so add it to the home screen first and track from there.
- To update the app, push the changed files. The app loads the newest version whenever it's online.
- Tap a habit's name to edit it, reorder it or delete it. Tap the title to jump back to today.
