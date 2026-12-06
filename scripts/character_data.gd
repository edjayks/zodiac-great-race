class_name CharacterData
extends Resource
## One playable racer. Each character has a folder in assets/characters/<id>/ holding this
## resource (<id>.tres) and its rider model (<id>_rider.tscn).

@export var id := ""
@export var display_name := ""
@export var chinese := ""
## Zodiac personality shown on the character select screen, e.g. "Kind, calm and creative".
@export var personality := ""
## Fur/feather colour of the head. Used by the UI and kept in sync with the rider scene.
@export var head_color := Color.WHITE
## Paint colour applied to the kart's "Paint" materials at runtime (any kart theme).
@export var kart_color := Color.RED
@export_range(1, 5) var speed := 3
@export_range(1, 5) var accel := 3
@export_range(1, 5) var handling := 3
@export_range(1, 5) var weight := 3
## How fast the Raft (drafting) meter fills. 1 = normal, the Goat has 2.
@export var raft_multiplier := 1.0
@export_multiline var special := ""
@export var rider_scene: PackedScene


func stats() -> Array:
	return [speed, accel, handling, weight]


func has_special() -> bool:
	return raft_multiplier > 1.0
