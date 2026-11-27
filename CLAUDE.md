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
- `mascot/kitten.glb`: 3D mascot (Meshy model, Mixamo rig, 8 clips, ~2 MB), made from `Assets/` with `python tools/optimize_glb.py <in.glb> mascot/kitten.glb` (keeps the clips in `KEEP`, flattens root motion, 1024 px JPEG texture). `Assets/` holds the 35-64 MB Meshy originals and is git-ignored (GitHub rejects files >100 MB).
- `mascot/acc/*.glb`: 16 accessories (~3.7 MB total), see Wardrobe below
- `mascot/*.png` (optional): 2D fallback images per mood (`idle.png`, `happy.png`, `sleepy.png`, `party.png`); without them and without WebGL a 🐱 emoji is shown

## Data safety (the app is live and in daily use; her data exists only on her phone)
- Never rename the localStorage key `habits.v1`, the repo name, or the URL path: her home-screen app is tied to that origin and path, and a change starts her with an empty app.
- Data is versioned: `S.v` vs `DATA_V`. `norm()` is the migration chain (runs on load, import and cloud pull); before migrating it saves a copy to `habits.v1.before-v<N>`. Unreadable data is kept in `habits.v1.broken.<ts>` instead of being overwritten. To change the data shape: add an `if (v < N) {...}` step and bump `DATA_V`.
- Only *add* fields to `S`, always with a default in `norm()`. Never rename, remove or change the meaning/type of an existing field (habit `id`s, `log` keys, period key format `YYYY-MM-DD` / `W…`). If a change is unavoidable, write a migration in `norm()` that converts old data, and keep it.
- Never call reset/`localStorage.clear()` or overwrite `S` in code that runs on startup. Test data changes only on localhost, never on the live site.
- Keep `sw.js` network-first for the app files so updates reach her, and bump `CACHE` when the asset list changes.
- Test on localhost (load an exported backup via ⋯ → Import if needed) before pushing. Push only when asked.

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
  updatedAt: number,                 // ms timestamp of last local change, used for sync
  coins: number,                     // starts at 30; +DAY_REWARD (5) when all daily habits of a day are done
  paid: { 'YYYY-MM-DD': 1 },         // days already rewarded (each day pays once)
  owned: [itemId], equip: { head, face, neck }   // wardrobe; `norm()` fills defaults whenever S is replaced
}
// periodKey = 'YYYY-MM-DD' for daily/custom, 'W' + Monday's date for weekly
```

## Behaviour
- Mascot card above the list: mood from today's progress (sleepy before 10:00 with nothing done, idle, happy at >=34%, party at 100%), 5 hearts = today's progress, level = 1 + completed periods / 10. Hops on taps, cheers on completions.
- 3D mascot: module script at the end of index.html (three.js 0.160 via importmap from jsdelivr, cached by sw.js). `ACTIONS` maps app actions to clips with start/dur: tick → Clapping_Run (clapping 2.8-11.5 s), drink → Stand_and_Drink, done → Cheer_with_Both_Hands_Up, party (all done) → Happy_jump_f, wave (tap mascot) → Wave_One_Hand, idle → Idle_03 with Short_Breathe_and_Look_Around every 15-30 s. Classic script calls `window.pet3d.play(name)` via `petReact(kind, text, action)`; `isDrink(h)` picks drink by name/unit/emoji. `pet3d.headBone` (mixamorigHead) is where accessories will attach. Rendering pauses when off-screen or hidden.
- Wardrobe: floating shop button (bottom left, `.shopfab`, same style as the + fab, bag icon; the coin balance is only shown inside the sheet) opens `#shop` with Head / Face / Neck tabs. `ITEMS` (id, cat, name, icon), all cost `PRICE` (10); `DAY_REWARD` 5 per perfect day, 30 starter coins. Item ids are saved in S.owned/S.equip, so never rename them. First tap on an unowned item asks, second buys; tapping owned items toggles them; the ∅ tile takes off.
- Accessory 3D: `mascot/acc/<id>.glb` (Meshy originals in `Assets/Accessories/`, shrunk with `python tools/optimize_acc.py <in.glb> mascot/acc/<id>.glb 48 512` (mustache: add `"(y < -0.15) & (abs(x) < 0.22)"` to cut off the clip; scarf: `"" "0.3,75,0.35"` bends the tail down so it hangs): vertex clustering per UV island, ~5-18k tris, 512 px JPEG, centered, Y up, front +Z). Loaded lazily when worn. Placement per item in `FIT` (module script): anchor top/face/neck + width and offsets in head radii (hr), measured on the rest pose by raycasts, converted to bone-local space with the stored rest matrices and added to mixamorigHead / mixamorigNeck. Tune live in the console: `Object.assign(pet3d.FIT.bell, {y: -.2}); pet3d.refit()`. Don't use skeleton.pose() on this rig (it breaks the bone scale). New item: add GLB + ITEMS entry + FIT entry.
- Tap effects: `burst()` spawns sparkles / ring / '+amount' text in the fixed `#fx` layer (survives re-render); done buttons twinkle. Respects prefers-reduced-motion.
- Big main button = +1, always shows ＋ (✓ when done); the count is a badge on the button for target>1. Habits with target 1 are capped at 1. Counter habits can go past the target.
- Small buttons: − (reduce by 1) and ↺ (reset the period's count to 0).
- + button (bottom right) opens `#manage` ("Your habits"): New habit, tap a row or ✎ to edit, ↑/↓ to reorder, 🗑 deletes on the second tap. Edits started there return to the list after Save/Delete (`edit.fromManage`). The New habit form also lists existing habits as chips (`#exist`) to jump into editing one.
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
