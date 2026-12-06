# Zodiac Great Race: Goat Edition — Product Requirements Document

| | |
|---|---|
| Status | Playable prototype (v0.8, single player, 2 tracks) |
| Engine | Godot 4.7.2, Compatibility renderer, Web (HTML5) export |
| Target release | Soft launch 18–22 Jan 2027 · Lunar New Year 6 Feb 2027 · Chap Goh Mei finale 20 Feb 2027 |
| Last updated | 6 Dec 2026 |

This document is the source of truth for the game. It describes what exists today (sections 1–9) and what is planned (sections 10–12). When the code and this document disagree, update one of them so they match again.

---

## 1. Summary

A casual 3D kart racer set during Lunar New Year 2027, the Year of the Fire Goat. The player picks one of the 12 Chinese zodiac animals and races seven AI rivals around a festive course, using Lunar New Year–themed items. The theme comes from the legend of the Jade Emperor's Great Race, which set the order of the zodiac. The Goat is the featured character: it is always in the race and has a special ability drawn from the folk tale where the Goat, Monkey and Rooster crossed the river together.

**Pillars**

1. **Instant fun.** A race lasts under a minute, the kart accelerates by itself, and the controls fit one thumb on each side.
2. **Festive and kind.** It is bright, lucky and cheerful. Every failure state is light-hearted, and the Goat is always cute and lucky.
3. **Plays anywhere.** A browser link opens it on phone or desktop with no install.
4. **Easy to extend.** Every character, object and track is its own asset file, so new content stays consistent.

**Audience:** families and casual players in Malaysia, Singapore and the wider Lunar New Year audience, including non-Chinese-speaking players. All UI is in English, and Chinese characters are decorative.

---

## 2. Platforms and technical constraints

- **Primary:** mobile browsers (iOS Safari, Android Chrome) in landscape. **Secondary:** desktop browsers.
- Godot **4.7.2**, **GL Compatibility** renderer (WebGL 2). No Forward+ or Mobile-renderer-only features (no SDFGI, no volumetric fog, no GPU particles; use CPUParticles3D).
- Web export is **single-threaded** (`variant/thread_support=false`), so it runs on any static host without special server headers.
- Engine download is about 40 MB (`index.wasm`, about 10 MB compressed). The game data (`index.pck`) is about 0.3 MB.
- Hosting: GitHub Pages, deployed by the GitHub Actions workflow `.github/workflows/pages.yml`, which publishes `build/web/` on pushes to `main`.
- UI scaling: `display/window/stretch` = `canvas_items` + `expand`, base size 640 × 640, so UI scales with the shorter side of the screen.

---

## 3. Core gameplay

### 3.1 Race format

- 8 racers: the player, the Goat (if the player didn't pick it) and the rest drawn at random from the other 10 animals.
- 3 laps (`TrackData.laps`). The race ends for the player on crossing the line after the final lap. AI racers keep racing behind the results screen.
- Starting grid: 2 columns 4 m either side of the centre line, rows 11 m apart. The player starts in grid slot 6 (index 5).
- Countdown 3‑2‑1 then **"Huat!"** (a Hokkien cheer for prosperity).
- Ranking: finished racers by finish time, then everyone else by lap progress.
- A typical race takes about 50–55 s (about 17 s per lap).

### 3.2 Controls

| Input | Steer | Brake | Use item | Pause |
|---|---|---|---|---|
| Keyboard | ← → or A/D | ↓ or S | Space, ↑ or W | P or Esc |
| Touch | Steering bar, half see-through. Landscape: bottom left. Portrait: nearly full width, centred a little below the middle (70% down), with the Raft meter centred under it. Steering is **relative, like a trackpad**: where the thumb lands counts as straight ahead, and sliding left or right from there steers (full lock at 110 UI px, 4% dead zone). | — | Item box, bottom right | II button, top right |

- Acceleration is automatic.
- Player input goes through a response curve, `Kart.steer_curve(x) = sign(x)·(0.3|x| + 0.7|x|³)`, so small slides or taps turn gently and the turn builds up towards full lock (half input gives about a quarter of the turn). This follows playtest feedback asking for a trackpad-like feel with a slower initial steer.
- Keyboard steering eases in over about 0.35 s while a key is held and snaps back at 7 units/s on release, then goes through the same curve.
- Finally, the kart's steering eases towards the curved input at 9 units/s, and turn rate is proportional to that value, constant at race speed.
- Leaving the browser tab or app pauses the game.

### 3.3 Kart handling (per character, stats 1–5)

| Property | Formula |
|---|---|
| Top speed | 30 + 1.5 × Speed m/s |
| Acceleration | 15 + 3.5 × Accel m/s² (× 2.5 while boosting) |
| Turn rate | 1.9 + 0.22 × Handling rad/s, scaled by clamp(v/16 + 0.2, 0, 1) |
| Weight | Pushes lighter karts aside in collisions (collision distance 3 m) |
| Braking | 52 m/s² |
| Above top speed | Slows by 38 m/s² |

Surfaces and modifiers:

| Condition | Top speed |
|---|---|
| Road or bridge | × 1.0 |
| Grass (more than 0.6 m beyond the road edge) | × 0.52 |
| River (off the bridges) | × 0.34, with splash |
| Boost (item, pad or Raft) | × 1.45 |
| Lantern Float | × 1.06, ignores surface penalties |

When a racer is hit, it spins out (speed decays with factor 0.2 per second, no control), then is immune for 1 s. Hits don't stack while spinning.

### 3.3a Karts: ancient Chinese chariots, three themes

Every kart is based on an ancient Chinese chariot without the horse: a lacquered carriage box (舆) with gold rails, a curved front shaft (辕), and four big spoked wooden wheels with bronze hubs (larger at the back). The carriage floor sits at about 0.62 m and the rear wall is low, so the chase camera sees the rider.

| Theme | 中文 | Look |
|---|---|---|
| Imperial Chariot | 御车 | Crossbar with gold bells on the shaft, gold medallions on the sides, twin yellow pennants at the back. Default. |
| Dragon Chariot | 龙车 | Gold dragon-head prow with horns, whiskers and teeth; scales along the sides; curling tail with gold fins. |
| Lion Dance Chariot | 醒狮车 | Lion-dance head on the front (big eyes, gold lids, mirror, horn, white fur beard), fur puffs along the rails, fluffy tail. |

- Themes are **cosmetic only**: every kart drives the same, and the menu says so.
- The lacquered parts (materials named `Paint` and `PaintDark`) take the character's kart colour, so each animal stays recognisable in any theme.
- The player picks a theme on the character select screen. The choice is saved in `user://settings.cfg` (`[player] kart_theme`), and every animal in the showroom switches to it, as a live preview.
- AI racers get a random theme each race.

### 3.4 Goat Raft (drafting)

- A racer **drafts** when another racer is 2.6–12.5 m ahead within about 25° of its heading, and its own speed is above 12 m/s.
- While drafting, the Raft meter fills at 0.4/s × `raft_multiplier`. When not drafting it drains at 0.12/s.
- A full meter gives a 1.3 s boost and resets.
- The Goat has `raft_multiplier = 2.0`, so its meter fills twice as fast. The toast for this is "Goat Raft boost! 三羊开泰".

### 3.5 Catch-up (rubber banding)

- AI top speed × `rb`, where `rb = skill × clamp(1 − (AI progress − player progress) × 0.0006, 0.88, 1.1)`.
- Progress is counted in track samples (about 1 m each). `skill` is random per AI racer, 0.93–0.99.
- Item odds favour racers near the back (see 4.2).

### 3.6 Item boxes and boost pads

- Item boxes: gold cubes with **福** hung upside down on every side (倒 "upside down" sounds like 到 "arrives", so the fortune arrives). The track has 3 rows of 3 boxes, at 14%, 46% and 78% of the lap.
- Pickup radius 2.6 m. A box respawns after 3 s. You can hold only one item.
- When the player picks up an item, the HUD slot spins through the icons for 1 s before the item is decided.
- When the player drives through a box, a **New Year greeting (新年祝贺)** pops up in the middle of the screen for about 3 s: the Chinese phrase in brush calligraphy, with pinyin and an English meaning underneath. The game cycles through all 90 greetings in `assets/text/greetings.json` in random order before repeating any. It shows greetings for the player only, not AI racers, and only when the box is active.
- Boost pads: gold chevrons at 25% and 62% of the lap. Driving over one gives at least 0.9 s of boost.

---

## 4. Items

### 4.1 Item list

| Item | Effect | Asset |
|---|---|---|
| **Ang Pow Boost** | Boost for 1.5 s | (HUD icon only) |
| **Firecracker** | Flies along the track at 66 m/s for up to 2.4 s, at the thrower's lateral offset (clamped to ±7 m). The first other racer within 2.6 m spins out for 1.2 s. | `assets/items/firecracker.tscn` |
| **Mandarin Orange** | Dropped 3.4 m behind. Lasts 25 s. The first racer within 2.4 m spins out for 1.0 s. | `assets/items/mandarin_orange.tscn` |
| **Lion Mask** | Shield for 8 s. Blocks one hit, then disappears. | `assets/items/lion_shield.tscn` |
| **Lantern Float** | 3.5 s: the kart floats 1.2 m up, is immune to hits and hazards, and ignores grass and water. | `assets/items/lantern_float.tscn` |
| **Nian Roar** | The current leader (if it isn't you) spins out for 1.9 s. A purple ring expands from the leader. | `assets/items/nian_ring.tscn` |

### 4.2 Item odds

Let t = place / 7, where place is 0 for 1st and 7 for 8th. The relative weights are:

| Item | Weight |
|---|---|
| Ang Pow Boost | 0.10 + 0.35t |
| Firecracker | 0.30 |
| Mandarin Orange | 0.42 − 0.32t |
| Lion Mask | 0.26 − 0.12t |
| Lantern Float | 0.05 + 0.20t |
| Nian Roar | 0.10 + 0.10t, only in 6th–8th; otherwise 0 |

### 4.3 AI item use

AI racers wait 0.6–3.1 s after a pickup, then:

- Firecracker: fire only when a racer is up to 40 samples ahead (with a small chance to fire anyway).
- Orange: drop only when a racer is up to 30 samples behind (small chance anyway).
- Boost: don't use while off the road.
- Everything else: use straight away.

AI racers also steer around oranges up to 13 m ahead.

---

## 5. Characters

All 12 zodiac animals, in legend order. Each one is a `CharacterData` resource plus a rider scene in `assets/characters/<id>/`.

| # | id | Name | 中文 | Speed | Accel | Handling | Weight | Kart colour | Look |
|---|---|---|---|---|---|---|---|---|---|
| 1 | rat | Rat | 鼠 | 2 | 5 | 5 | 1 | #2f7fc4 | Grey, round ears |
| 2 | ox | Ox | 牛 | 3 | 2 | 2 | 5 | #2f6b3a | Brown, cream horns |
| 3 | tiger | Tiger | 虎 | 5 | 2 | 3 | 4 | #262626 | Orange, pointed ears, stripes |
| 4 | rabbit | Rabbit | 兔 | 3 | 5 | 4 | 1 | #e85d9a | White, long ears |
| 5 | dragon | Dragon | 龙 | 5 | 3 | 2 | 4 | #f6c344 | Red, gold antlers |
| 6 | snake | Snake | 蛇 | 3 | 3 | 5 | 2 | #7b3fa0 | Green, no ears |
| 7 | horse | Horse | 马 | 5 | 3 | 3 | 3 | #e4e4e4 | Brown, pointed ears |
| 8 | **goat** | **Goat** | **羊** | 3 | 4 | 4 | 3 | #c4161c (Fire Goat red) | Cream, curled horns, beard, tuft. **Special: Raft ×2** |
| 9 | monkey | Monkey | 猴 | 3 | 4 | 5 | 2 | #19a0a8 | Tan, round ears |
| 10 | rooster | Rooster | 鸡 | 4 | 4 | 3 | 2 | #d94f1e | Yellow, red comb, beak, wattle |
| 11 | dog | Dog | 狗 | 4 | 3 | 3 | 3 | #3d5a99 | Tan, floppy ears |
| 12 | pig | Pig | 猪 | 3 | 3 | 3 | 5 | #4a8f5a | Pink, snout, small ears |

Zodiac personalities shown on the character select screen: Rat "Quick-witted and resourceful", Ox "Strong, steady and dependable", Tiger "Brave, bold and confident", Rabbit "Gentle, quick and lucky", Dragon "Powerful, proud and lucky", Snake "Wise, calm and graceful", Horse "Energetic and free-spirited", Goat "Kind, calm and creative", Monkey "Clever, curious and playful", Rooster "Proud, hardworking and punctual", Dog "Loyal, honest and friendly", Pig "Generous, easygoing and warm". All positive, in keeping with section 9.

Stat totals range from 12 to 14. The Goat's balanced stats plus its Raft special make it the recommended pick for new players.

---

## 6. Tracks

Tracks are listed in `Data.TRACKS` (track select order; the first is the default for new players). Each is a `TrackData` resource in `assets/tracks/`. The player's choice is saved in `user://settings.cfg` (`[player] track`). A track is built when a race starts, and only rebuilt when the player picks a different one.

### 6.0 Lantern Festival Oval (元宵环道) · Easy ★☆☆

Defined in `assets/tracks/lantern_oval.tres`. Made for beginners learning the controls.

- A stadium oval: two 180 m straights joined by two constant 50 m-radius turns, about 674 m a lap, 3 laps. Flat, with no river (`has_river = false`).
- Extra-wide road: half-width 13 m (River Crossing has 10 m). Item boxes sit 6 m apart across the road.
- Item boxes at 14%, 50% and 86% of the lap; boost pads at 4% and 47% (on the straights); couplet archways at 9%, 42%, 62% and 95%.
- Four grandstands (`assets/props/grandstand.tscn`: five red and cream tiers, roof, lanterns, a 恭喜发财 banner) along the outside of both straights. Scenery keeps clear of them.
- A pagoda in the infield, 220 trees and 200 bushes, lantern posts and hills as on River Crossing.

### 6.1 River Crossing (渡河赛道) · Medium ★★☆

Defined in `assets/tracks/river_crossing.tres` (`TrackData`).

- A closed Catmull-Rom loop through 14 control points, resampled to 648 points about 1 m apart (lap length about 648 m). The world is 280 × 195 m.
- Road half-width 10 m, with red/white curbs (1.5 m) and a dashed yellow centre line.
- **River:** runs east–west along z = 92 + 7·sin(x/36), half-width 6 m, with sandy banks. The road crosses it twice on **wooden bridges**: the road rises 0.9 m, has plank colouring, and red rails on posts.
- **Start/finish:** a checkered line at sample 0 and the red **起点 START** gate.
- **Couplet archways:** 5 red archways over the road at 5%, 31%, 53%, 69% and 90% of the lap (`TrackData.couplet_gates`; moved forward automatically if one would land on a bridge). Each shows a **spring couplet (新年对联)** in gold brush calligraphy: the upper line (上联) on the right board as you drive towards it, the lower line (下联) on the left board, and the banner (横批) across the top. Every race picks a fresh random set from the 68 couplets in `assets/text/couplets.json`, with no repeats within a race.
- Scenery: lantern posts every 22 samples on both sides. 300 trees (blossom 34%, mandarin 21%, broad shade trees 45%, two model variants each) kept at least 7 m from the road edge and clear of the river. 260 roadside bushes (green 62%, flowering bougainvillea-style 38%) placed 4.4–16 m from the road edge. Also 26 distant hills and pagodas at up to 4 spots. Counts and mixes are in `TrackData` (`tree_count`, `bush_count`, `tree_mix`, `bush_mix`).
- Lighting: a clear blue midday sky with soft clouds (`assets/environment/sky_clouds.gdshader`) and one fixed sun 38° up. The sky shader draws the sun disc where the DirectionalLight3D shines from, so the visible sun and the shadows agree. ACES tonemapping, moderate ambient light and a light blue haze keep it from looking washed out (`assets/environment/festival_day.tres`; sun settings in `main.gd` `_env()`).

---

## 7. Screens and UI

| Screen | Contents |
|---|---|
| **Loading (web)** | Custom HTML page (`web/shell.html`) in place of Godot's splash. Deep red background, two swaying lanterns, the "Zodiac Great Race" title (Lilita One from Google Fonts, falling back to a system font offline), "Goat Edition · 羊年大吉 2027", a gold progress bar with a percentage, then "Starting engines…". It fades out once the game starts. The Godot boot splash image is turned off (`application/boot_splash/show_image=false`), so the in-game boot shows only the deep red background. |
| **Character select (menu)** | A full-screen 3D **showroom** (`scripts/showroom.gd`), built far from the track at x = −700. All 12 animals sit on their chariots (in the player's chosen kart theme and their own colour) on podiums 7.5 m apart (`assets/props/showroom_podium.tscn`: red base, gold rim, gold moon gate, a backdrop disc in a dark shade of the animal's colour, two lanterns). The camera glides along the row. The selected animal turns slowly on its turntable and bobs gently; the others face the camera at an angle. **Browse** by dragging or swiping anywhere outside the buttons (snaps to the nearest animal, with a flick carrying further), the ◀ ▶ buttons, a horizontal trackpad swipe or mouse wheel, or the ← → / A D keys. The overlay shows: the logo (top left); a **How to play** button (top right) opening a panel with the controls, 福 boxes, Goat Raft, surfaces and the item list; the animal's name and Chinese character (brush font), its zodiac **personality** (`CharacterData.personality`), its zodiac years (e.g. "Year of the Goat: 2003 · 2015 · 2027"), and page dots; a **stats card** (Speed, Accel, Handling, Weight bars and any special); the **Kart** theme picker ("looks only"); and a big **RACE!** button (Enter also starts). Landscape: name block top centre, stats bottom left, kart picker and RACE! bottom right. Portrait: the animal in the top half, then name, stats, kart picker and RACE! stacked below. Nothing races behind the menu (the race simulation pauses in MENU). |
| **Track select** | Opens when RACE! is pressed (or Enter). One card per track with a map preview (with the river where there is one), the name and Chinese name, difficulty stars, lap length and laps, and a short description. Tap a card to choose it, then **GO!** (or Enter); **Back** returns to the character select. Portrait stacks the cards. |
| **Race HUD** | Top left: place ("1st") with "/8" and "Lap n/3 · m:ss.ss". Top right: minimap (river, track, racer dots, player in gold) and pause button. Bottom left: steering bar (touch only). Bottom right: Raft meter and item slot. Bottom centre: keyboard hints (non-touch only). Toasts appear top centre; countdown and finish text appear large in the centre, and New Year greetings pop up in the upper middle. On a touch device held in portrait, a "Turn your phone sideways" hint shows. |
| **Results** | Shown 1.4 s after the player finishes and refreshed every 0.4 s. Title: "Huat ah! You won!", "2nd place, on the podium!" or "You finished 5th". Then the time, best time and new-best flag, then the table of all racers (unfinished show "racing…"). Buttons: **Race again** and **Change racer**. |
| **Pause** | Resume, Quit to menu. |

Visual style: lacquer red #b3121f, deep red #5c0810, gold #f6c344, cream #fff7e6. Fonts: **Lilita One** for display text (falls back to the CJK font for Chinese), **Noto Sans SC subset** for body text, name tags and pinyin, and **Ma Shan Zheng subset** (brush calligraphy) for greetings and couplets.

Best time per character is saved in `user://best.cfg` (IndexedDB on the web).

---

## 8. Architecture

### 8.1 Scripts

| Script | Responsibility |
|---|---|
| `scripts/main.gd` | Root controller. Builds the world, loads characters and the track, runs states (MENU → COUNT → RACE → DONE, plus PAUSED), the per-frame race step, items, collisions, catch-up, camera, finish and best times. |
| `scripts/kart.gd` (`Kart`) | One racer. Physics on the ground plane (x, z), track locating and lap counting, AI steering, and instancing its model from assets. |
| `scripts/track.gd` (`Track`) | Builds a course from a `TrackData`: samples the spline, builds road, curb, river, start-line and pad meshes, places props (MultiMesh `scatter()` for repeated props, instancing for unique ones). Provides `locate()`, `ry()` and `min_dist()`. |
| `scripts/hud.gd` | All 2D UI built in code: HUD, touch input, menu, results, pause. Includes the custom-drawn `Minimap`, `SteerPad` and `ItemSlot` controls. |
| `scripts/data.gd` (`Data`) | Content registry: character list (menu order), featured character, track path, scene paths, text file paths, item names and descriptions. Also has `load_json_list()`. |
| `scripts/showroom.gd` (`Showroom`) | Character select showroom: podiums, display karts (`Kart.setup_display()`), scrolling and snapping (`drag()`, `release()`, `step_by()`, `select()`), the menu camera (`camera_transform()`), and the `selected(index)` signal the HUD listens to. |
| `scripts/kart_theme.gd` (`KartTheme`) | Resource type for a kart theme. |
| `scripts/couplet_gate.gd` | Script on `couplet_gate.tscn`. `set_couplet()` writes a couplet onto the archway, laying the side lines out vertically and shrinking the text to fit long lines. |
| `scripts/character_data.gd` (`CharacterData`) | Resource type for a character. |
| `scripts/track_data.gd` (`TrackData`) | Resource type for a track layout. |

The simulation is custom arcade physics, not Godot physics bodies. Positions are 2D on the ground plane, and height comes from the track (bridges) or a fixed offset (river, lantern).

### 8.2 Camera

Chase camera 9 m behind and 4.2 m above the player, looking at a point 5 m ahead and 1.4 m up. Position smoothing is `1 − e^(−10·dt)`. FOV is 70°, widening to 80° while boosting. The camera follows the heading, not the spin animation.

### 8.3 Asset conventions (required for consistency)

General rules:

- Units are metres. **Forward is −Z**, up is +Y. A model's origin sits on the ground at its centre.
- Materials are `StandardMaterial3D`, set as `material_override` on each `MeshInstance3D`. Keep to flat colours (no textures) unless an art pass changes this for everything.
- Keep node names. The code looks up the names listed below.

| Asset | Required structure |
|---|---|
| `assets/karts/<id>/kart_<id>.tscn` | One scene per kart theme. Root `Kart` holds: `Model` (the instanced `assets/karts/models/kart_<id>.glb`; tilts with steering) with children added in the scene: `RiderMount` (the rider is added here), `FlameL`, `FlameR` (shown while boosting). At the root: `ShieldMount`, `LanternMount`, `Tag` (Label3D name tag), `FxBoost`, `FxSplash`, `FxDust` (CPUParticles3D). Inside the model: `Body` (one mesh, the only kart part that casts a shadow) and `WheelFL`, `WheelFR`, `WheelRL`, `WheelRR` (any mesh named `Wheel*` spins around its local X axis at a rate set by its radius). Surfaces whose material is named `Paint` / `PaintDark` are recoloured with the character's kart colour / a darker shade. |
| `assets/karts/<id>/<id>.tres` | `KartTheme`: id, display_name, chinese, description, scene. Listed in `Data.KART_THEMES` (menu order). |
| `assets/characters/<id>/<id>_rider.tscn` | Root Node3D in kart space (same origin as the kart). The head sits at about (0, 1.85, 0.2), seated over the kart. |
| `assets/characters/<id>/<id>.tres` | `CharacterData`: id, display_name, chinese, personality, head_color, kart_color, speed, accel, handling, weight (1–5), raft_multiplier, special, rider_scene. |
| `assets/props/showroom_podium.tscn` | Character select podium. Keep the `Backdrop` MeshInstance3D (recoloured per animal). The kart sits at y = 0.36. |
| `assets/items/*.tscn` | Root Node3D. `nian_ring.tscn` must have a `Ring` MeshInstance3D (its material is duplicated and faded at runtime). |
| `assets/fx/burst.tscn` | A one-shot CPUParticles3D root whose mesh material uses vertex colour, so the code can tint it with `color`. |
| `assets/props/*.tscn` | Props drawn with `scatter()` (trees, bushes, lantern post, bridge post and rail, hill) must contain **only MeshInstance3D nodes** (any nesting, including inside an instanced `.glb`). No scripts, lights or particles, because `scatter()` turns each mesh into a MultiMesh. Materials can be per-surface (from a `.glb`) or `material_override`. `start_gate.tscn`, `pagoda.tscn` and `couplet_gate.tscn` are instanced, so they may contain anything. The start gate spans X with the road running along Z. |
| Tree and bush variants | One scene per variant: `<kind>_a.tscn`, `<kind>_b.tscn` (or just `<kind>.tscn` when there's only one), each wrapping `assets/props/models/<same name>.glb`. A kind listed in `TrackData.tree_mix` or `bush_mix` automatically uses all of its variants registered in `Data.SCENES`. |
| `assets/tracks/*.tres` | `TrackData`: name, chinese, difficulty (1–3), description, control points, road half-width, laps, river settings (`has_river`), item box rows/lanes, boost pads, couplet gates, scenery counts and mixes, pagoda spots, grandstands (x, z, facing in degrees). Sample 0 is the start line, and racers drive towards control point 1. The start gate and couplet gates adapt to the road width (the start gate stretches its frame but not its text; `couplet_gate.gd fit()` moves its posts). |
| `assets/props/grandstand.tscn` | Instanced. Front faces local +Z (towards the road); 46 m wide, about 10 m deep. |
| `assets/props/couplet_gate.tscn` | Instanced (not scattered). Must keep Label3D nodes `UpperText`, `LowerText`, `BannerText` and the `couplet_gate.gd` script. Built for a 10 m road half-width (posts at ±12.2 m). Text faces +Z, the side racers approach from. |
| `assets/text/greetings.json` | `{"greetings": [{"zh", "py", "en"}, …]}`: Chinese, pinyin with tone marks, English meaning. |
| `assets/text/couplets.json` | `{"couplets": [{"upper", "lower", "banner"}, …]}`. Upper and lower must be the same length (4–9 characters). The banner is 4 characters. By convention the upper line ends on a falling tone (仄) and the lower line on a level tone (平). |

### 8.4 How to add content

- **Character:** create `assets/characters/<id>/` with `<id>_rider.tscn` (copy an existing rider) and `<id>.tres` (a new CharacterData pointing at the rider). Add the `.tres` path to `Data.CHARACTERS`. The menu grid, minimap colour, results table and best times pick it up automatically.
- **Item:** add an id to `Data.ITEMS` and `Data.INFO`, a weight in `main.gd roll_item()`, the effect in `use_item()`, AI rules in `_ai_use()`, a HUD icon in `hud.gd ItemSlot._draw()`, and a scene in `assets/items/` registered in `Data.SCENES` if it appears in the world.
- **Prop:** create the scene under `assets/props/` following 8.3, register it in `Data.SCENES`, and place or scatter it from `track.gd`.
- **Kart theme:** model it in Blender as `art/karts/kart_<id>.blend` (an empty `Kart<Id>` with `Body` and four `Wheel*` children; copy an existing file), export it, then create `assets/karts/<id>/kart_<id>.tscn` (copy an existing theme scene and swap the model) and `assets/karts/<id>/<id>.tres`, and add the `.tres` to `Data.KART_THEMES`. Add its Chinese name's characters to the fonts.
- **Track:** create a `TrackData` `.tres` in `assets/tracks/` (copy `lantern_oval.tres`), set its control points and settings, and add it to `Data.TRACKS`. It appears on the track select screen automatically. Add the characters of its Chinese name to the fonts. Test it with `ZGR_TRACK=<index> ZGR_AUTOPILOT=1 godot --headless --fixed-fps 60 --quit-after 6000`.
- **Greetings and couplets:** edit `assets/text/greetings.json` or `assets/text/couplets.json`, then rebuild the fonts (next point). JSON files are exported because the Web preset's include filter is `assets/text/*.json`.
- **Chinese text:** both Chinese fonts are subsets. Any new Chinese character (in scripts, scenes, resources or the JSON text files) must be added to them, or it renders as a box on the web. Run `python3 tools/subset_fonts.py --noto <NotoSansCJK-Bold.ttc> --mashan <MaShanZheng-Regular.ttf>`. It scans the project for every Chinese character and rebuilds both subsets; its header says where to download the full fonts. About 340 characters are used today.

### 8.5 Art pipeline (Blender)

Models that need real shapes are made in **Blender 5.3** and exported to glTF binary (`.glb`) for Godot. Done so far: trees and bushes (v0.4), the chariot kart in three themes (v0.6), the Goat rider (v0.9) and the other 11 riders (v0.10). Next: items and the remaining props.

**Rider look.** Riders are cute and always smiling, in a chibi style: a big round head with chubby cheeks, big glossy dark eyes with two sparkles, rosy cheeks, a short muzzle with an open grin and a pink tongue, soft floppy ears, and a small chubby body under the outfit. They are sculpted as smooth organic shapes with fine detail and get textures in Godot: soft fur (strand texture plus colour markings) and silk brocade for the outfits. An earlier realistic Goat (long snout, horizontal pupils) was dropped as too scary. Dev flag `?closeup` (or `ZGR_CLOSEUP=1`) frames the selected rider's face in the showroom.

**Rider outfits.** 2027 is the Year of the Goat, so every rider wears a Lunar New Year outfit, and the Goat's is the grandest: an imperial red silk robe with a gold wave-pattern hem, a jade-and-gold belt, a gold cash-coin medallion, a three-layer cloud collar (云肩) with pearl drops, wide sleeves with gold cuffs, a flowing red cape, gold-ringed ram horns with red tassels, and a gold crown (金冠) with jewelled petals, a red pearl and pearl strings (步摇). The other 11 animals (v0.10) wear a simpler outfit so the Goat stands out: a satin jacket (red; black for the Tiger, gold for the Dragon) with gold hem, collar trim, placket and frog buttons, and mostly a little red cap with a gold band, knob and tassel. Each has its sign's features: Rat (round pink-lined ears, whiskers, buck teeth, long pink tail), Ox (horns with gold rings, a gold nose ring, a forehead tuft, a tufted tail), Tiger (王 on the forehead, stripes, a ringed tail), Rabbit (long ears, buck teeth, a puff tail), Dragon (gold antlers, whiskers and brows, a mane of spikes, claws, a spiked tail), Snake (scale spots, a forked tongue, no arms, a coiled tail), Horse (upright ears, a dark mane and tail, hooves), Monkey (a bare heart-shaped face, side ears, a curled tail), Rooster (a red comb and wattles, an open beak, wing tips, tail plumes), Dog (floppy dark ears, an eye patch, a lolling tongue, a curled tail) and Pig (a snout disc, forward-flopping ears, a curly tail). All are built by one function, `cute_animal()`, from the `ANIMALS` table in `art/tools/generate_riders.py`.

| Path | What it is |
|---|---|
| `art/` | Blender sources. `art/.gdignore` keeps Godot from trying to import `.blend` files. |
| `art/props/<kind>.blend` | One file per kind of plant. Its variants sit side by side as separate top-level objects, for example `TreeBlossomA` and `TreeBlossomB`. |
| `art/characters/<id>_rider.blend` | One file per rider, made by `art/tools/generate_riders.py -- <id>`: an empty `<Id>Rider` with two meshes, `Torso` (body and outfit) and `Skull` (head, face, horns, headwear). Both cast shadows. Exports to `assets/characters/models/<id>_rider.glb`; the rider scene `assets/characters/<id>/<id>_rider.tscn` instances it (the Goat at 1.15× scale). |
| `art/tools/sdfkit.py` | Sculpts organic shapes (heads, bodies, cloth) from signed distance fields and meshes them with marching cubes (numpy + scikit-image), decimated to a triangle budget. Fur markings are vertex colours (`paint`). The Goat is about 34k triangles for the head and 36k for the body; Godot adds LODs on import. |
| `art/tools/generate_textures.py` | Plain Python (numpy + Pillow): tileable `fur_*` and `silk_*` albedo and normal maps in `assets/characters/textures/`. |
| `scripts/rider_look.gd` | Script on each Blender rider's root. Replaces materials named `Fur` (fur texture × vertex colours, soft rim light), `Silk`, `SilkDark` and `Cape` (silk brocade) with shared triplanar materials, so the models need no UV unwrapping. |
| `art/karts/kart_<theme>.blend` | One file per kart theme: an empty `Kart<Theme>` with children `Body` and `WheelFL/FR/RL/RR`. Blender +Y is the kart's forward. |
| `assets/<folder>/models/<name>.glb` | Exports used by the game, one per top-level object, named in snake_case (`TreeBlossomA` becomes `tree_blossom_a.glb`, `KartDragon` becomes `kart_dragon.glb`). A `.blend` in `art/<folder>/` exports to `assets/<folder>/models/`. Don't edit these; re-export instead. |
| `art/tools/export_glb.py` | Exports every top-level object (with its children) of the open `.blend`, moving each to the origin for export. |
| `art/tools/meshkit.py` | Shared mesh helpers (boxes, cylinders, tubes, spheres, panels) for the generator scripts. |
| `art/tools/generate_karts.py` | The script that first generated the three kart themes (same warning as below). |
| `art/tools/export_all.sh` | Re-exports every `.blend` under `art/` (macOS default Blender path; override with `BLENDER=`). |
| `art/tools/generate_vegetation.py` | The script that first generated the plant models. Re-running it overwrites the `.blend` files and any hand edits, so normally edit the `.blend` files instead. |

Modelling rules:

- Units are metres, Z-up in Blender (the exporter converts to Godot's Y-up). The origin is on the ground at the base of the model.
- Style: stylised, faceted (flat-shaded) with a fine facet size, plain colour materials (Principled BSDF base colour and roughness). No textures for now.
- Triangle budgets, because hundreds are drawn at once on phones: trees up to about 5,000, bushes up to about 2,800, karts up to about 9,000 (8 on track). Current karts: Imperial 5,280, Dragon 6,842, Lion Dance 8,634 (each wheel 820).
- Kart materials: `Paint`, `PaintDark` (recoloured per character), `Gold`, `Bronze`, `Wood`, `WoodDark`, `White`, `Black`, plus theme extras (`Flag`, `FlagTrim`, `Fur`, `LionMouth`, `Mirror`). Double-sided parts (flags) use a material with backface culling off.
- Current tree and bush counts: blossom 4,816, mandarin 4,074, shade tree 2,816, green bush 1,280, flowering bush 2,720. (v0.4 used about 1/5 of this; detail was raised 5× in v0.4.1.) Godot generates LODs on import for distant copies.
- Every material is a separate draw call per scattered area, so keep each model to about 3–5 materials.
- Colours follow the palette: blossom pinks #e2669a, #f08fb6, #f8c2d7; leaf greens #2a6f34 to #62ad4c; mandarin #f58a1f; flowers #d6246e and #e0281f.

To change a model: open the `.blend` in Blender, edit, save, run `art/tools/export_all.sh` (or File ▸ Export ▸ glTF 2.0 with the same name into `assets/props/models/`), then open or run the project in Godot so it re-imports. To add a variant, add a new top-level object (for example `TreeGreenC`), export it, create `assets/props/tree_green_c.tscn` wrapping the `.glb` (copy an existing one), and register it in `Data.SCENES`.

### 8.6 Build, test and deploy

- **Run:** open `project.godot` in Godot 4.7.2 and press F5.
- **Automated race:** `ZGR_AUTOPILOT=1 godot --headless --fixed-fps 60 --quit-after 6000` lets the AI drive the player's kart and prints `FINISH place=… time=…`. Use it after any change to physics, track or items. On the web, adding `?autopilot` to the URL does the same, which helps when checking visuals in a browser.
- **Performance monitor:** add `?perf` to the web URL (or set `ZGR_PERF=1`) to show FPS, frame time, draw calls, triangles and a frame-time graph. Every frame slower than 34 ms is logged to the browser console with the game events in it (`burst`, `greeting`, `item:<type>`, `hit`, `lap`, `go`, `finish`), which points at the cause. Combine both: `?perf&autopilot`. Add `track=<index>` (web) or `ZGR_TRACK=<index>` to force a track, for example `?autopilot&track=1`. Measure with the browser tab visible, because browsers slow down hidden tabs.
- **Web export:** Project ▸ Export ▸ Web (preset already points at `build/web/index.html`, single-threaded, release, custom HTML shell `res://web/shell.html`, include filter `assets/text/*.json`). `build/.gdignore` keeps the build out of the Godot import.
- **Deploy:** commit `build/web/` and push to `main` with git or GitHub Desktop (the browser uploader can't take the 40 MB `index.wasm`). Pages **Source** is set to **GitHub Actions**: the workflow uploads `build/web/` with `actions/upload-pages-artifact` and publishes it with `actions/deploy-pages`. It runs only when `build/web/` or the workflow changes; it can also be run by hand from the Actions tab.

---

## 9. Cultural and content guidelines

- **The number 4** sounds like "death" in Chinese. Avoid it in designed numbers: lap counts, prize tiers, timers, level numbers. Prefer 3, 8, 88 and 2/7 (lucky for the Goat year). Race placings still show "4th"; see open questions.
- **The Goat is always positive:** gentle, lucky, creative. No "unlucky goat year" jokes.
- **Colours:** red and gold lead, with purple or green accents. Avoid white- or black-dominant festive art (funeral colours). No black or white ang pow.
- **No gambling mechanics:** no paid random rewards, loot boxes or real-money stakes. Items picked up in a race are free and fine. Any future prizes must be skill-based or guaranteed (Malaysian Lotteries Act and Common Gaming Houses Act).
- **Multicultural audience:** English UI, with Chinese as decoration. Keep food imagery neutral: no pork dishes or alcohol. The Pig appears only as a zodiac animal. No religious iconography (deities, joss offerings) as props.
- **Failure is gentle:** spin-outs, slips and losses have upbeat text, and the results screen never shames the player.

---

## 10. Known issues and limitations

1. No audio yet (music or sound effects).
2. Touch controls are tested only in browser emulation. They need checking on real iOS and Android devices, including multi-touch (steering and item use at the same time).
3. Performance: the player reported smooth play on a phone with occasional stutters (v0.4.1). Fixes in v0.5:
   - **Warm-up at load** (`main._warm_up()`): every effect (firecracker, orange, shield, lantern, Nian ring, burst, kart flames and particles), one small copy of every scattered prop with shadows (`Track.warm_up_props()`), and every greeting, HUD and results-screen character is drawn once under the loading screen. Otherwise the browser stalls to prepare shaders, shadow drawing or font glyphs the first time each appears mid-race. A Mac measurement with `?perf` showed untagged 130–150 ms hitches mid-race (tree types first entering shadow range) before the prop warm-up was added.
   - **Fresh game data after each deploy:** GitHub Pages lets browsers reuse files for 10 minutes, and returning players kept the old `index.pck` after a deploy. The loading page (`web/shell.html`, `freshPack()`) sends a tiny uncached HEAD request for the pack's version and loads it as `index.pck?v=<version>`, so a changed pack always downloads and an unchanged one still comes from the cache.
   - **Scenery areas cut to 60 m** (`TrackData.scatter_cell`), so more of it is culled and distant areas use LOD meshes. Shadows use 2 slices over 60 m instead of 4 over 80 m. Only the kart's chassis and the rider's torso and head cast shadows.
   - Measured in the desktop test browser during a race: about 630 draw calls and 430k triangles per frame, down from about 790 and 1.17 million.
   - Remaining levers: `tree_count` and `bush_count`, merging each model's materials (one draw call per model), and the Blender kart and riders, which will replace about 30 separate parts per racer with one model. A graphics quality setting is in the backlog.
4. Placings show "4th" (number-4 guideline).
5. During the countdown the HUD shows "1st" until positions are first computed.
6. Firecrackers follow the track centre line at a fixed lateral offset rather than flying freely.
7. AI racers don't aim for item boxes or boost pads, and don't brake.
8. Trees, bushes, karts and all 12 riders are Blender models. Items and the other props are still simple placeholder shapes from Godot primitive meshes.
9. Portrait play is supported but cramped. Landscape is recommended.
10. First load downloads about 10 MB compressed (the Godot engine), behind the branded loading screen.
11. The loading screen's title font comes from Google Fonts. Where that's blocked, it falls back to a system font.

---

## 11. Backlog (prioritised)

**P0: before soft launch (target 18 Jan 2027)**
- Real-device playtest and tuning: steering feel, AI difficulty, catch-up strength, item balance.
- Performance pass on mid-range Android and iPhone (target 60 fps, minimum 30).
- Audio: festive drum-and-gong music loop, engine hum, item sounds (firecracker pop, lion-dance cymbal, orange slip, Nian roar), countdown, "Huat!".
- Art pass: proper low-poly models for the 12 riders, the kart, items and props, keeping the node conventions in 8.3.
- Favicon, plus Open Graph image and tags for share previews on WhatsApp and Facebook (the loading screen is done).
- Modelling pass in Blender, one asset at a time: ~~roadside trees and bushes~~ (done, v0.4), ~~the kart~~ (chariot with three themes, done, v0.6), ~~the Goat rider~~ (done, v0.9), ~~the other 11 riders~~ (done, v0.10), then the items and the remaining props.
- More kart themes (ideas: Lantern Float carriage, Golden Ingot, Phoenix), possibly unlocked by finishing places.
- Fullscreen button, and an orientation prompt on phones.
- Graphics quality setting (High/Low): Low would use fewer trees and bushes, shorter shadows and no MSAA.

**P1: launch (6 Feb 2027)**
- ~~Oval track and track select~~ (Lantern Festival Oval, done in v0.8). More tracks: Petaling Street night market, Penang waterfront on Chap Goh Mei. Possible oval upgrades: banked turns, a crowd in the grandstands.
- Grand Prix cup of 3 races with points, and an end-of-cup podium.
- Difficulty levels (Easy, Normal, Hard), set through `rb` and AI skill.
- Start boost: press at "Huat!" for a launch boost.
- Time Trial with a saved ghost.
- Shareable result card (place, time, character) for WhatsApp Status and TikTok.
- Language options for the UI: English, Bahasa Malaysia and 中文.

**P2: post-launch (to Chap Goh Mei, 20 Feb 2027)**
- Daily challenge: a seeded race with the same rivals for everyone.
- Chap Goh Mei finale event track or mode.
- Local multiplayer party mode with phones as controllers.
- Optional sponsor branding slots on karts, item boxes and the start gate.

---

## 12. Open questions

1. Placings: keep "4th", replace it with zodiac-style labels, or show a different format? (Number-4 guideline.)
2. Should the AI-filled roster be fixed (story order) or random (current)?
3. Do we keep the Pig in brand or sponsor deployments for halal-sensitive partners, or offer a swap?
4. Monetisation: none, sponsorship, or white-label licensing to brands?
5. Analytics: what to measure (race completions, character picks, session length), and which privacy-compliant tool to use (PDPA)?
