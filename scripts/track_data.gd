class_name TrackData
extends Resource
## Layout of one course. The road, curbs, river and pads are generated from this at runtime;
## props (trees, lanterns, pagodas, gate, bridge parts, hills) come from assets/props/.

@export var display_name := "River Crossing"
@export var chinese := ""
## 1 = Easy, 2 = Medium, 3 = Hard (shown on the track select screen).
@export_range(1, 3) var difficulty := 2
@export_multiline var description := ""
## Closed Catmull-Rom loop in metres (x, z). Sample 0 is the start line; racers drive towards point 1.
@export var control_points := PackedVector2Array()
@export var road_half_width := 10.0
@export var world_size := Vector2(280, 195)
@export var laps := 3

@export_group("River")
@export var has_river := true
@export var river_z := 92.0
@export var river_amplitude := 7.0
@export var river_wavelength := 36.0
@export var river_half_width := 6.0

@export_group("Gameplay objects")
## Positions along the lap (0-1) of each row of item boxes, and the sideways offsets of boxes in a row.
@export var item_box_rows := PackedFloat32Array([0.14, 0.46, 0.78])
@export var item_box_lanes := PackedFloat32Array([-4.6, 0.0, 4.6])
## Positions along the lap (0-1) of boost pads.
@export var boost_pads := PackedFloat32Array([0.25, 0.62])
## Positions along the lap (0-1) of the couplet archways. Moved forward automatically if they land on a bridge.
@export var couplet_gates := PackedFloat32Array([0.05, 0.31, 0.53, 0.69, 0.9])

@export_group("Scenery")
@export var tree_count := 300
@export var bush_count := 260
## Relative mix of trees and bushes (scene keys from Data.SCENES). Variants of a kind share its weight.
@export var tree_mix := {"tree_blossom": 0.34, "tree_mandarin": 0.21, "tree_green": 0.45}
@export var bush_mix := {"bush_green": 0.62, "bush_flowering": 0.38}
@export var scenery_seed := 2027
@export var lantern_spacing := 22
@export var pagoda_spots := PackedVector2Array()
@export var hill_count := 26
## Grandstands beside the road: x, z and facing (degrees; 0 faces +Z). Scenery keeps clear of them.
@export var grandstands := PackedVector3Array()
## Scattered scenery is split into square areas this many metres wide, so Godot can skip areas
## outside the camera view and use simpler LOD meshes for distant ones.
@export var scatter_cell := 60.0
## Bushes further than this from the camera are not drawn (0 = no limit).
@export var bush_view_distance := 150.0
