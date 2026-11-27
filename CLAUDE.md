# Habits – project context

Habit tracker web app (PWA) for my girlfriend, inspired by the iOS app "Habit". Hosted on GitHub Pages and added to her iPhone home screen through Safari.

## Constraints
- No build step, no framework. Plain HTML/CSS/JS so it deploys to GitHub Pages as-is (repo Le0nard1/KeepMyPartnerAlive → https://le0nard1.github.io/KeepMyPartnerAlive/).
- All app code lives in a single `index.html` (CSS in `<style>`, JS in `<script>`).
- Data is always stored in `localStorage` under key `habits.v1`. Optional cloud sync: Supabase (config `SUPABASE_URL`/`SUPABASE_KEY` at top of the script; empty = device-only). supabase-js is loaded from jsdelivr only when configured. Each device signs in anonymously; table `habit_data` (user_id, data jsonb, updated_at) holds the whole `S` per user, last write wins by `S.updatedAt`. Later: accounts by linking an email to the anonymous user.
- Mobile-first (iPhone): safe-area insets, inputs at 16px or larger (prevents iOS zoom), dark mode through `prefers-color-scheme`.

## Files
- `index.html`: the whole app
- `manifest.webmanifest`: PWA manifest (relative paths, so it works under `/<repo>/`)
- `sw.js`: network-first service worker for offline use. Bump `CACHE` when the asset list changes.
- `icons/`: 180 (apple-touch), 192 and 512 PNG icons
- `README.md`: hosting, Supabase setup and install steps
- `supabase.sql`: table + row-level security for cloud sync
- `mascot/`: optional mascot PNGs (`idle.png` required, plus `happy.png`, `sleepy.png`, `party.png`); falls back to 🐱 emoji if missing

## Data model
```js
S = {
  habits: [{
    id, name, emoji, color,          // color = hex from COLORS
    type: 'daily' | 'weekly' | 'custom',
    days: [0..6],                    // 0 = Monday; only used for 'custom'
    target: 1..99,                   // taps per day (daily/custom) or per week (weekly)
    amount: number | null,           // optional value per tap, e.g. 250
    unit: string,                    // e.g. 'ml', 'min'; ml>=1000 is shown as L, min>=60 as h
    every: 1..4,                     // weekly only: repeat every N weeks (missing = 1)
    anchor: 'YYYY-MM-DD'             // Monday of a week the habit is active; with `every` defines active weeks
  }],
  log: { [habitId]: { [periodKey]: count } },
  petName: string,                   // optional, mascot name (default 'Mochi')
  palette: '' | 'pastel' | 'pink' | 'green',  // '' = default peach; CSS vars via :root[data-palette]
  updatedAt: number                  // ms timestamp of last local change, used for sync
}
// periodKey = 'YYYY-MM-DD' for daily/custom, 'W' + Monday's date for weekly
```

## Behaviour
- Mascot card above the list: mood from today's progress (sleepy before 10:00 with nothing done, idle, happy at >=34%, party at 100%), 5 hearts = today's progress, level = 1 + completed periods / 10. Hops on taps, cheers on completions.
- Tap effects: `burst()` spawns sparkles / ring / '+amount' text in the fixed `#fx` layer (survives re-render); done buttons twinkle. Respects prefers-reduced-motion.
- Big main button = +1, always shows ＋ (✓ when done); the count is a badge on the button for target>1. Habits with target 1 are capped at 1. Counter habits can go past the target.
- Small buttons: − (reduce) and ↻ (redo the last reduce). Redo stacks are in memory per habit+period (`redo` object) and are cleared by a new +1.
- Week strip at the top: tap a day to view or edit it. Future days are read-only. Tapping the title jumps back to today.
- Weekly habits can repeat every 1-4 weeks (`weekOn`); in off weeks they are hidden like custom habits on off days. The edit sheet picks which upcoming week is the first active one (sets `anchor`).
- Streaks: daily/custom count consecutive scheduled days that are done (an unfinished today doesn't break the streak). Weekly counts consecutive active weeks.
- `PRESETS` holds the suggested habits; the first `DEFAULT_COUNT` (8) are created on first launch.
- `save(quiet)`: quiet skips bumping `updatedAt` and pushing (startup, data pulled from cloud). Pushes are debounced 1.5 s, flushed when the app is hidden; pulls on startup / becoming visible / online.
- Edit sheet: tap a habit's name. Menu (⋯) has export/import JSON backup, add all suggestions and reset.

## Key functions (in index.html)
`load/save`, `pkey`, `every`, `weekOn`, `scheduled`, `getC/setC`, `streak`, `dayProgress`, `card`, `render`, `act(id, 'inc'|'dec'|'redo')`, `openEdit`, `readForm`, `drawPickers`.

## Ideas / next steps
- Stats/history view (month calendar or heatmap per habit)
- Reminders (Web Push on iOS 16.4+ needs a push server; local notifications aren't possible in a PWA)
- Drag-and-drop reordering, archive instead of delete
- Optional sync (e.g. Supabase/Firebase) if we want it on several devices

## Testing
`python3 -m http.server` in this folder, then open http://localhost:8000 (the service worker needs http, not file://).
