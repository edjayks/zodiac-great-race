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
const TRACK := "res://assets/tracks/river_crossing.tres"

const KART_SCENE := "res://assets/karts/kart.tscn"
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
	"tree_blossom": "res://assets/props/tree_blossom.tscn",
	"tree_green": "res://assets/props/tree_green.tscn",
	"tree_mandarin": "res://assets/props/tree_mandarin.tscn",
	"bridge_post": "res://assets/props/bridge_post.tscn",
	"bridge_rail": "res://assets/props/bridge_rail.tscn",
	"hill": "res://assets/props/hill.tscn",
}
const ENVIRONMENT := "res://assets/environment/festival_day.tres"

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


static func load_characters() -> Array:
	var out: Array = []
	for p in CHARACTERS:
		out.append(load(p))
	return out
