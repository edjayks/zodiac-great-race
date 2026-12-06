class_name Data
extends RefCounted
## Registry of game content. Add a new character by creating its folder under
## assets/characters/ and listing its .tres here (the order is the menu order).

const CHARACTERS := [
	"res://assets/characters/rat/rat.tres",
	"res://assets/characters/ox/ox.tres",
	"res://assets/characters/tiger/tiger.tres",
	"res://assets/characters/rabbit/rabbit.tres",
	"res://assets/characters/dragon/dragon.tres",
	"res://assets/characters/snake/snake.tres",
	"res://assets/characters/horse/horse.tres",
	"res://assets/characters/goat/goat.tres",
	"res://assets/characters/monkey/monkey.tres",
	"res://assets/characters/rooster/rooster.tres",
	"res://assets/characters/dog/dog.tres",
	"res://assets/characters/pig/pig.tres",
]
## The featured character: always in the race, and the default pick.
const FEATURED := "goat"
## Tracks in the order shown on the track select screen. The first is the default for new players.
const TRACKS := [
	"res://assets/tracks/lantern_oval.tres",
	"res://assets/tracks/river_crossing.tres",
]

## Kart looks the player can pick (menu order). Add one by creating assets/karts/<id>/ with
## <id>.tres (KartTheme) and kart_<id>.tscn, and listing the .tres here.
const KART_THEMES := [
	"res://assets/karts/imperial/imperial.tres",
	"res://assets/karts/dragon/dragon.tres",
	"res://assets/karts/lion/lion.tres",
]
const SCENES := {
	"item_box": "res://assets/items/item_box.tscn",
	"firecracker": "res://assets/items/firecracker.tscn",
	"orange": "res://assets/items/mandarin_orange.tscn",
	"shield": "res://assets/items/lion_shield.tscn",
	"lantern": "res://assets/items/lantern_float.tscn",
	"nian_ring": "res://assets/items/nian_ring.tscn",
	"burst": "res://assets/fx/burst.tscn",
	"start_gate": "res://assets/props/start_gate.tscn",
	"pagoda": "res://assets/props/pagoda.tscn",
	"lantern_post": "res://assets/props/lantern_post.tscn",
	"tree_blossom_a": "res://assets/props/tree_blossom_a.tscn",
	"tree_blossom_b": "res://assets/props/tree_blossom_b.tscn",
	"tree_mandarin_a": "res://assets/props/tree_mandarin_a.tscn",
	"tree_mandarin_b": "res://assets/props/tree_mandarin_b.tscn",
	"tree_green_a": "res://assets/props/tree_green_a.tscn",
	"tree_green_b": "res://assets/props/tree_green_b.tscn",
	"bush_green_a": "res://assets/props/bush_green_a.tscn",
	"bush_green_b": "res://assets/props/bush_green_b.tscn",
	"bush_flowering": "res://assets/props/bush_flowering.tscn",
	"bridge_post": "res://assets/props/bridge_post.tscn",
	"bridge_rail": "res://assets/props/bridge_rail.tscn",
	"hill": "res://assets/props/hill.tscn",
	"couplet_gate": "res://assets/props/couplet_gate.tscn",
	"grandstand": "res://assets/props/grandstand.tscn",
}
const ENVIRONMENT := "res://assets/environment/festival_day.tres"
## Text content. Any Chinese character added here must also be in the font subsets (see tools/subset_fonts.py).
const GREETINGS := "res://assets/text/greetings.json"   # 新年祝贺: shown when the player hits a 福 box
const COUPLETS := "res://assets/text/couplets.json"     # 新年对联: shown on the archways over the track

static var ITEMS: Array = ["boost", "fire", "orange", "shield", "lantern", "nian"]

static var INFO: Dictionary = {
	"boost": ["Ang Pow Boost", "A burst of speed."],
	"fire": ["Firecracker", "Shoots up the track and spins out the first racer it hits."],
	"orange": ["Mandarin Orange", "Drop it behind you. Anyone who touches it slips."],
	"shield": ["Lion Mask", "Blocks the next hit."],
	"lantern": ["Lantern Float", "Float over grass, water and hazards for a few seconds."],
	"nian": ["Nian Roar", "Rare, and only near the back. Spins out the leader."],
}

static var _cache := {}


static func scene(key: String) -> PackedScene:
	if not _cache.has(key):
		_cache[key] = load(SCENES[key])
	return _cache[key]


static func load_json_list(path: String, key: String) -> Array:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		push_error("Cannot open " + path)
		return []
	var d = JSON.parse_string(f.get_as_text())
	if d is Dictionary and d.has(key):
		return d[key]
	push_error("Bad JSON in " + path)
	return []


static func load_tracks() -> Array:
	var out: Array = []
	for p in TRACKS:
		out.append(load(p))
	return out


static func load_kart_themes() -> Array:
	var out: Array = []
	for p in KART_THEMES:
		out.append(load(p))
	return out


static func load_characters() -> Array:
	var out: Array = []
	for p in CHARACTERS:
		out.append(load(p))
	return out
