# Zodiac Great Race: Goat Edition

A 3D, third-person Lunar New Year kart racer for the Year of the Fire Goat (2027), made with Godot 4.7.2 and playable in the browser. Pick one of the 12 zodiac animals and a chariot, choose a track (the beginner-friendly Lantern Festival Oval or River Crossing) and race seven AI rivals over 3 laps.

- **Play:** `https://<your-github-username>.github.io/<repo-name>/` once GitHub Pages is on (see below).
- **Design doc:** [design/PRD.md](design/PRD.md). Read this first when continuing work.

## Repository layout

```
project.godot, main.tscn, export_presets.cfg   Godot project files (open project.godot)
scripts/        Game code (GDScript)
assets/
  characters/<id>/   One folder per racer: <id>.tres (stats, colours, names) + <id>_rider.tscn (model)
  karts/<theme>/     One folder per kart theme (Imperial, Dragon, Lion Dance): <theme>.tres + kart_<theme>.tscn
  karts/models/      Blender exports (.glb) of the kart themes
  items/             Item box, firecracker, mandarin orange, lion shield, lantern float, Nian ring
  props/             Trees, lantern post, pagoda, start gate, bridge post/rail, hill
  tracks/            Track layouts (lantern_oval.tres, river_crossing.tres)
  fx/                Particle effects
  environment/       Sky, light and fog settings
  text/              New Year greetings (greetings.json) and spring couplets (couplets.json)
  fonts/             Lilita One, Noto Sans SC subset, Ma Shan Zheng subset (with OFL licences)
  props/models/      Blender exports (.glb) used by the tree and bush scenes
art/            Blender sources (.blend) and export scripts (see "Edit the models")
web/shell.html  The branded loading page used by the web export
tools/          Helper scripts (subset_fonts.py rebuilds the Chinese font subsets)
build/web/      The exported web build. A GitHub Actions workflow publishes it to GitHub Pages.
.github/workflows/pages.yml   The Pages deploy workflow (uploads build/web/; does not run Godot).
design/PRD.md   Product requirements: the source of truth for the game's design.
```

## Edit the game

1. Install **Godot 4.7.2** (standard build, not .NET) from godotengine.org.
2. In Godot, click **Import**, pick this folder's `project.godot`, then **Import & Edit**.
3. Press **F5** to play.

Controls: ← → or A/D steer, ↓ brake, Space item, P pause. On touch screens, a steering bar sits at the bottom left and the item button at the bottom right.

## Edit the models

Trees, bushes and the three kart themes (and soon the riders) are modelled in **Blender 5.3** (free, blender.org).

1. Open the model's file: `art/props/` for plants (for example `tree_blossom.blend`, where each variant is a separate object), or `art/karts/` for karts (for example `kart_dragon.blend`). On a kart, keep the parts named `Body` and `WheelFL/FR/RL/RR`, and keep the materials named `Paint`/`PaintDark` for the parts that should take each animal's colour.
2. Edit and save.
3. Export: run `art/tools/export_all.sh` in Terminal. It writes `.glb` files into `assets/props/models/`.
4. Open or run the project in Godot so it picks up the new models.

The modelling rules (units, style, triangle budgets, naming) are in `design/PRD.md` under "Art pipeline".

## Rebuild the web version

1. In Godot: **Editor ▸ Manage Export Templates ▸ Download and Install** (once).
2. **Project ▸ Export ▸ Web ▸ Export Project**. The path is already set to `build/web/index.html`, so it overwrites the old build. Keep **Export With Debug** unticked.
3. Commit and push. The **Deploy web build to GitHub Pages** workflow runs automatically (see the repository's **Actions** tab) and the site updates within a minute or two.

The `build/.gdignore` file stops Godot from importing the build as game assets. The workflow only runs when something in `build/web/` (or the workflow itself) changes, so pushing code changes alone doesn't redeploy. To redeploy by hand, open **Actions ▸ Deploy web build to GitHub Pages ▸ Run workflow**.

## Publish on GitHub Pages

The engine file `build/web/index.wasm` is about 40 MB. GitHub's website upload only accepts files up to 25 MB, so push with **GitHub Desktop** or the `git` command line, not the browser's "Upload files" page. (Files up to 100 MB are fine over git.)

With GitHub Desktop:

1. Create a new repository on github.com (empty: no README, no .gitignore).
2. In GitHub Desktop: **File ▸ Add Local Repository**, choose this folder. When it asks, choose **create a repository**, then **Publish repository**.

With git:

```bash
cd zodiac-great-race
git init
git add .
git commit -m "Zodiac Great Race prototype"
git branch -M main
git remote add origin https://github.com/<your-username>/<repo-name>.git
git push -u origin main
```

Then turn on Pages: on github.com open the repository's **Settings ▸ Pages**. Under **Build and deployment**, set **Source** to **GitHub Actions**. The next push that changes `build/web/` deploys the game, or run the workflow by hand from the **Actions** tab. The game appears at `https://<your-username>.github.io/<repo-name>/` once the run finishes.

## Changing Chinese text

Greetings and couplets live in `assets/text/`. The fonts only contain the Chinese characters the game uses, so after adding new text, run `tools/subset_fonts.py` (instructions inside) or the new characters will show as boxes in the browser.

## Test without playing

Run the game with the environment variable `ZGR_AUTOPILOT=1`. The AI drives your kart, the race starts straight away, and the finish place and time print to the console:

```bash
ZGR_AUTOPILOT=1 godot --headless --fixed-fps 60 --quit-after 6000
```

In a browser, add `?autopilot` to the game's URL to watch the AI drive your kart.

## Credits and licences

- Fonts: Lilita One (Juan Montoreano), Noto Sans CJK SC (Adobe/Google, subset) and Ma Shan Zheng (The Ma Shan Zheng Project Authors, subset), all under the SIL Open Font License 1.1. See `assets/fonts/`.
- Engine: Godot Engine (MIT).
