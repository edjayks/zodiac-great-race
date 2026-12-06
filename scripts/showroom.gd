class_name Showroom
extends Node3D
## The character select showroom: every animal poses on its chariot on a podium
## (assets/props/showroom_podium.tscn) in a row. The camera glides along the row; the selected
## animal turns slowly on its turntable. Built far from the track so the race world stays out of view.

signal selected(index: int)

const ORIGIN := Vector3(-700, 0, 0)
const SPACING := 7.5
const TURN_SPEED := 0.55       # rad/s for the selected kart's turntable
const REST_YAW := 0.6          # how the other karts are angled towards the camera

var main
var podiums: Array = []
var displays: Array = []
var pos := 0.0                 # fractional index the camera is at
var target := 0
var dragging := false
var current := -1
var spin := 0.0


func build(m) -> void:
	main = m
	position = ORIGIN
	var floor_mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(SPACING * 14 + 80, 80)
	floor_mi.mesh = pm
	floor_mi.material_override = Track.mat(Color("5c0810"), 0.0, 0.9)
	floor_mi.position = Vector3(SPACING * 5.5, 0, -10)
	add_child(floor_mi)
	var ps: PackedScene = load("res://assets/props/showroom_podium.tscn")
	for i in main.characters.size():
		var p: Node3D = ps.instantiate()
		p.position = Vector3(i * SPACING, 0, 0)
		add_child(p)
		var back: MeshInstance3D = p.get_node("Backdrop")
		back.material_override = Track.mat((main.characters[i].kart_color as Color).darkened(0.45), 0.0, 0.8)
		podiums.append(p)
	rebuild_karts()


## (Re)creates the display karts, e.g. after the player picks another kart theme.
func rebuild_karts() -> void:
	for d in displays:
		d.queue_free()
	displays.clear()
	var theme: KartTheme = main.kart_themes[main.sel_theme]
	for i in main.characters.size():
		var k := Kart.new()
		podiums[i].add_child(k)
		k.setup_display(main, main.characters[i], theme)
		k.position = Vector3(0, 0.36, 0)
		k.rotation.y = REST_YAW
		displays.append(k)


func select(i: int, instant := false) -> void:
	target = clampi(i, 0, displays.size() - 1)
	if instant:
		pos = target


func step_by(d: int) -> void:
	select(target + d)


## Drag by a number of slots (positive = move to later animals).
func drag(dslots: float) -> void:
	dragging = true
	pos = clampf(pos + dslots, -0.45, displays.size() - 0.55)


func release(vel_slots: float) -> void:
	dragging = false
	select(int(round(pos + clampf(vel_slots * 0.18, -1.5, 1.5))))


func _process(dt: float) -> void:
	if not visible:
		return
	if not dragging:
		pos = lerpf(pos, target, 1.0 - exp(-dt * 9.0))
	var idx := clampi(int(round(pos)), 0, displays.size() - 1)
	if idx != current:
		current = idx
		spin = REST_YAW
		selected.emit(idx)
	spin += dt * TURN_SPEED
	for i in displays.size():
		var k: Node3D = displays[i]
		if i == current:
			k.rotation.y = spin
			k.position.y = 0.36 + 0.06 * sin(spin * 3.0)
		else:
			k.rotation.y = lerp_angle(k.rotation.y, REST_YAW, 1.0 - exp(-dt * 4.0))
			k.position.y = 0.36


## Where the menu camera should be. Portrait screens get a wider shot with the kart higher up.
var closeup := false   # dev: frame the rider's head and shoulders


func camera_transform(portrait: bool) -> Transform3D:
	var x := ORIGIN.x + pos * SPACING
	if closeup and current >= 0:
		var mount: Node3D = displays[current].find_child("RiderMount", true, false)
		if mount:
			var g := mount.global_transform
			var head := g * Vector3(0, 2.1, 0.0)
			var e := head + (g.basis * Vector3(0.9, 0.15, -1.6)).normalized() * 1.9
			return Transform3D(Basis.looking_at(head - e, Vector3.UP), e)
	var eye := Vector3(x, 2.5, 7.4) if not portrait else Vector3(x, 4.0, 12.5)
	var look := Vector3(x, 1.2, 0) if not portrait else Vector3(x, -0.3, 0)
	return Transform3D(Basis.looking_at(look - eye, Vector3.UP), eye)
