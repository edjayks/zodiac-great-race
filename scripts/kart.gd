class_name Kart
extends Node3D
## One racer: arcade kart physics on the track plane and simple AI. Its model is a kart theme scene
## (assets/karts/<theme>/kart_<theme>.tscn) painted in the character's colour, with the rider on top.

const STEER_RATE := 9.0   # how fast steering moves toward the input (full lock in ~0.11 s)

var main
var C: CharacterData
var is_player := false
var pos := Vector2.ZERO   # x, z on the ground plane
var a := 0.0              # heading (radians)
var v := 0.0              # speed (m/s)
var idx := 0
var lap := -1
var last_lap := 0
var prog := 0
var lat := 0.0
var d := 0.0
var place := 0
var item := ""
var roll := 0.0
var item_t := 0.0
var boost := 0.0
var spin := 0.0
var rot := 0.0
var shield := 0.0
var lantern := 0.0
var inv := 0.0
var raft := 0.0
var draft := false
var fin := false
var time := 0.0
var lane := 0.0
var lane_goal := 0.0
var lane_t := 0.0
var rb := 1.0
var skill := 1.0
var steer_cur := 0.0
var st_max := 0.0
var st_acc := 0.0
var st_turn := 0.0
var st_wt := 1.0
var off := false
var wet := false
var y := 0.0
var best := 0.0
var new_best := false

var model: Node3D
var body: Node3D
var wheels: Array = []
var wheel_radii: Array = []
var flames: Array = []
var shield_m: Node3D
var lantern_m: Node3D
var tag: Label3D
var fx_boost: CPUParticles3D
var fx_splash: CPUParticles3D
var fx_dust: CPUParticles3D


## Response curve for the player's steering input, like a trackpad's acceleration: small inputs
## turn gently and the turn builds up faster towards full lock. 0.5 in gives 0.24 out; 1 gives 1.
static func steer_curve(x: float) -> float:
	var a := absf(x)
	return signf(x) * (0.3 * a + 0.7 * a * a * a)


func setup(m, ch: CharacterData, slot: int, player: bool, theme: KartTheme) -> void:
	main = m
	C = ch
	is_player = player
	st_max = 30.0 + C.speed * 1.5
	st_acc = 15.0 + C.accel * 3.5
	st_turn = 1.9 + C.handling * 0.22
	st_wt = float(C.weight)
	var T: Track = main.track
	var row := slot / 2
	var col := slot % 2
	idx = T.N - 3 - row * 11 - col * 4
	lat = 4.0 if col == 1 else -4.0
	pos = T.pts[idx] + T.nrm[idx] * lat
	a = T.ang[idx]
	lane = lat
	lane_goal = lat
	lane_t = 1.0 + randf() * 2.0
	skill = 0.93 + randf() * 0.06
	_build(theme)
	locate()
	sync(0.0)


## A non-racing kart for the character select showroom: just the model, painted, with its rider.
func setup_display(m, ch: CharacterData, theme: KartTheme) -> void:
	main = m
	C = ch
	_build(theme)
	tag.visible = false
	set_process(false)


# ---------- simulation ----------

func locate() -> void:
	var T: Track = main.track
	var w := 70 if d > T.HW * 2.5 else 25
	var r := T.locate(pos, idx, w)
	var bi: int = r[0]
	if idx > T.N * 0.8 and bi < T.N * 0.2:
		lap += 1
	elif idx < T.N * 0.2 and bi > T.N * 0.8:
		lap -= 1
	idx = bi
	lat = (pos - T.pts[bi]).dot(T.nrm[bi])
	d = sqrt(r[1])
	prog = lap * T.N + bi


func physics(steer: float, brake: bool, dt: float) -> void:
	var T: Track = main.track
	var mx := st_max * rb
	off = d > T.HW + 0.6
	wet = off and absf(pos.y - T.ry(pos.x)) < T.RW
	if off and lantern <= 0:
		mx *= 0.34 if wet else 0.52
	if boost > 0:
		mx *= 1.45
	if lantern > 0:
		mx *= 1.06
	steer_cur = move_toward(steer_cur, clampf(steer, -1.0, 1.0), STEER_RATE * dt)
	if spin > 0:
		spin -= dt
		rot += dt * 13.0
		v *= pow(0.2, dt)
		if spin <= 0:
			spin = 0
			rot = 0
			inv = 1.0
	else:
		if brake:
			v -= 52.0 * dt
		elif v < mx:
			v = minf(mx, v + (st_acc * 2.5 if boost > 0 else st_acc) * dt)
		else:
			v = maxf(mx, v - 38.0 * dt)
		v = maxf(0.0, v)
		# Turn rate is proportional to the steering value, so control is linear at race speed.
		a = wrapf(a + steer_cur * st_turn * dt * clampf(v / 16.0 + 0.2, 0.0, 1.0), -PI, PI)
	pos.x = clampf(pos.x + cos(a) * v * dt, -40.0, T.WW + 40.0)
	pos.y = clampf(pos.y + sin(a) * v * dt, -40.0, T.WH + 40.0)


func ai_input(dt: float) -> float:
	var T: Track = main.track
	var look := 12 + int(v / 4.5)
	var ti := (idx + look) % T.N
	lane_t -= dt
	if lane_t < 0:
		lane_t = 1.5 + randf() * 2.5
		lane_goal = (randf() * 2.0 - 1.0) * 4.8
	var fw := Vector2(cos(a), sin(a))
	for h in main.hazards:
		var dv: Vector2 = h["pos"] - pos
		if dv.length_squared() < 169.0 and dv.dot(fw) > 0:
			var side := dv.dot(Vector2(-fw.y, fw.x))
			lane_goal = clampf(lane + (-5.0 if side > 0 else 5.0), -7.0, 7.0)
	lane += (lane_goal - lane) * minf(1.0, dt * 1.6)
	var tp := T.pts[ti] + T.nrm[ti] * lane
	var da := wrapf(atan2(tp.y - pos.y, tp.x - pos.x) - a, -PI, PI)
	return clampf(da * 2.4, -1.0, 1.0)


# ---------- visuals ----------

func sync(dt: float) -> void:
	var T: Track = main.track
	var ty := 0.0
	if d < T.HW + 1.5:
		ty = T.hgt[idx]
	elif wet:
		ty = -0.25
	if lantern > 0:
		ty += 1.2 + 0.15 * sin(main.clock * 6.0)
	y = lerpf(y, ty, clampf(dt * 10.0, 0.0, 1.0)) if dt > 0 else ty
	position = Vector3(pos.x, y, pos.y)
	rotation.y = -a - PI / 2
	model.rotation.y = rot
	body.rotation.z = -steer_cur * 0.07
	for i in wheels.size():
		wheels[i].rotate_object_local(Vector3.RIGHT, -v * dt / wheel_radii[i])
	var fl := boost > 0
	for f in flames:
		f.visible = fl
		if fl:
			f.scale = Vector3.ONE * (0.8 + randf() * 0.5)
	shield_m.visible = shield > 0
	lantern_m.visible = lantern > 0
	model.visible = inv <= 0 or int(main.clock * 16) % 2 == 0
	fx_boost.emitting = fl
	fx_splash.emitting = wet and v > 5 and lantern <= 0
	fx_dust.emitting = off and not wet and v > 7 and lantern <= 0


func _build(theme: KartTheme) -> void:
	model = theme.scene.instantiate()
	add_child(model)
	body = model.get_node("Model")
	var paint := Track.mat(C.kart_color, 0.0, 0.35)
	var paint_dark := Track.mat(C.kart_color.darkened(0.35), 0.0, 0.45)
	wheels.clear()
	wheel_radii.clear()
	_paint(body, paint, paint_dark)
	body.get_node("RiderMount").add_child(C.rider_scene.instantiate())
	flames = [body.get_node("FlameL"), body.get_node("FlameR")]
	shield_m = Data.scene("shield").instantiate()
	shield_m.visible = false
	model.get_node("ShieldMount").add_child(shield_m)
	lantern_m = Data.scene("lantern").instantiate()
	lantern_m.visible = false
	model.get_node("LanternMount").add_child(lantern_m)
	tag = model.get_node("Tag")
	tag.text = "You" if is_player else "%s %s" % [C.chinese, C.display_name]
	if is_player:
		tag.modulate = Color("f6c344")
	fx_boost = model.get_node("FxBoost")
	fx_splash = model.get_node("FxSplash")
	fx_dust = model.get_node("FxDust")
	# Only the big shapes cast shadows: every shadow caster is drawn again for each shadow slice,
	# and the small parts (eyes, ears, wheels, trims) add many draws for no visible difference.
	_limit_shadows(model)


## Recolours the theme model's "Paint" / "PaintDark" materials with this character's kart colour,
## and collects the wheels (meshes named Wheel*), which spin around their local X axis.
func _paint(n: Node, paint: Material, dark: Material) -> void:
	for c in n.get_children():
		if c is MeshInstance3D and c.mesh:
			if c.name.begins_with("Wheel"):
				wheels.append(c)
				wheel_radii.append(maxf(c.mesh.get_aabb().size.y / 2.0, 0.1))
			for i in c.mesh.get_surface_count():
				var m: Material = c.mesh.surface_get_material(i)
				if m and m.resource_name == "Paint":
					c.set_surface_override_material(i, paint)
				elif m and m.resource_name == "PaintDark":
					c.set_surface_override_material(i, dark)
		_paint(c, paint, dark)


func _limit_shadows(n: Node) -> void:
	for c in n.get_children():
		if c is GeometryInstance3D and not (c.name in ["Body", "Torso", "Skull"]):
			c.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_limit_shadows(c)
