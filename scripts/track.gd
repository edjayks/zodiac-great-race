class_name Track
extends Node3D
## A course built at runtime from a TrackData resource (assets/tracks/). The road, curbs, river,
## start line and boost pads are generated meshes; scenery comes from the prop scenes in assets/props/.

var data: TrackData
var HW := 10.0      # road half-width (metres)
var RW := 6.0       # river half-width
var WW := 280.0     # world size
var WH := 195.0

var pts := PackedVector2Array()   # centre line, ~1 m apart (x, z)
var ang := PackedFloat32Array()   # heading at each sample
var nrm := PackedVector2Array()   # right-hand normal at each sample
var hgt := PackedFloat32Array()   # road height (bridges rise over the river)
var N := 0
var SP := 1.0
var LEN := 0.0
var pads: Array = []
var gates: Array = []   # couplet archways (couplet_gate.gd), filled with text by main.gd


## Centre line of the river (z) at a given x.
func ry(x: float) -> float:
	if not data.has_river:
		return -100000.0
	return data.river_z + data.river_amplitude * sin(x / data.river_wavelength)


static func mat(c: Color, e := 0.0, rough := 0.75) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rough
	if e > 0.0:
		m.emission_enabled = true
		m.emission = c
		m.emission_energy_multiplier = e
	return m


func _cr(p0: float, p1: float, p2: float, p3: float, t: float) -> float:
	var t2 := t * t
	var t3 := t2 * t
	return 0.5 * (2.0 * p1 + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3)


func build_path() -> void:
	var M := 3000
	var CP := data.control_points
	var L0: int = CP.size()
	var dense := PackedVector2Array()
	for i in M:
		var s := float(i) / M * L0
		var k := int(s)
		var t := s - k
		var a: Vector2 = CP[(k - 1 + L0) % L0]
		var b: Vector2 = CP[k]
		var c: Vector2 = CP[(k + 1) % L0]
		var d: Vector2 = CP[(k + 2) % L0]
		dense.append(Vector2(_cr(a.x, b.x, c.x, d.x, t), _cr(a.y, b.y, c.y, d.y, t)))
	var cum := PackedFloat32Array()
	cum.append(0.0)
	for i in range(1, M + 1):
		cum.append(cum[i - 1] + dense[i % M].distance_to(dense[i - 1]))
	LEN = cum[M]
	N = int(round(LEN))
	SP = LEN / N
	var j := 0
	for i in N:
		var s := i * SP
		while cum[j + 1] < s:
			j += 1
		var f := (s - cum[j]) / (cum[j + 1] - cum[j])
		pts.append(dense[j].lerp(dense[(j + 1) % M], f))
	for i in N:
		var a := pts[(i - 1 + N) % N]
		var b := pts[(i + 1) % N]
		var an := atan2(b.y - a.y, b.x - a.x)
		ang.append(an)
		nrm.append(Vector2(-sin(an), cos(an)))
	for i in N:
		var p := pts[i]
		var dr := absf(p.y - ry(p.x)) - RW
		hgt.append(0.06 + 0.9 * smoothstep(0.0, 1.0, clampf(1.0 - dr / 10.0, 0.0, 1.0)))


## Nearest centre-line sample to pos, searching around hint. Returns [index, squared distance].
func locate(pos: Vector2, hint: int, w: int) -> Array:
	var best := 1e12
	var bi := hint
	for k in range(-w, w + 1):
		var i := (hint + k + N) % N
		var d := pts[i].distance_squared_to(pos)
		if d < best:
			best = d
			bi = i
	return [bi, best]


func min_dist(x: float, z: float) -> float:
	var m := 1e12
	var q := Vector2(x, z)
	for i in range(0, N, 3):
		m = minf(m, pts[i].distance_squared_to(q))
	return sqrt(m)


func build(d: TrackData) -> void:
	data = d
	HW = d.road_half_width
	RW = d.river_half_width
	WW = d.world_size.x
	WH = d.world_size.y
	build_path()
	pads = []
	for f in d.boost_pads:
		pads.append(int(round(N * f)))
	_ground()
	if data.has_river:
		_river()
	_road()
	_start()
	_pads()
	_bridges()
	_lanterns()
	_trees()
	_bushes()
	_hills()
	_pagodas()
	_grandstands()
	_couplet_gates()


## Draws many copies of a prop scene cheaply: one MultiMesh per mesh part of the scene, per area.
## Copies are grouped into square areas (TrackData.scatter_cell) so whole areas behind the camera are
## culled and distant areas use the meshes' automatic LODs.
func scatter(ps: PackedScene, xf: Array, shadows := true, view_distance := 0.0) -> void:
	if xf.is_empty():
		return
	var proto := ps.instantiate()
	var parts: Array = []
	_collect(proto, Transform3D.IDENTITY, parts)
	var cell: float = data.scatter_cell if data and data.scatter_cell > 0 else 1e9
	var cells := {}
	for t in xf:
		var key := Vector2i(floori(t.origin.x / cell), floori(t.origin.z / cell))
		if not cells.has(key):
			cells[key] = []
		cells[key].append(t)
	for key in cells:
		var group: Array = cells[key]
		for part in parts:
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = part[0].mesh
			mm.instance_count = group.size()
			for i in group.size():
				mm.set_instance_transform(i, group[i] * part[1])
			var inst := MultiMeshInstance3D.new()
			inst.multimesh = mm
			inst.material_override = part[0].material_override
			if not shadows:
				inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			if view_distance > 0:
				inst.visibility_range_end = view_distance
				inst.visibility_range_end_margin = 15.0
				inst.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
			add_child(inst)
	proto.free()


func _collect(n: Node, acc: Transform3D, out: Array) -> void:
	for c in n.get_children():
		if c is Node3D:
			var t: Transform3D = acc * c.transform
			if c is MeshInstance3D:
				out.append([c, t])
			_collect(c, t, out)


func _place(ps: PackedScene, at: Vector3, yaw := 0.0) -> Node3D:
	var n: Node3D = ps.instantiate()
	n.position = at
	n.rotation.y = yaw
	add_child(n)
	return n


func _v3(p: Vector2, h: float) -> Vector3:
	return Vector3(p.x, h, p.y)


func _quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color) -> void:
	st.set_color(col)
	st.set_normal(Vector3.UP)
	for v in [a, b, c, a, c, d]:
		st.add_vertex(v)


func _vmat(rough := 0.9) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = rough
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m


func _commit(st: SurfaceTool, m: Material) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = m
	add_child(mi)


func _ground() -> void:
	var nz := FastNoiseLite.new()
	nz.seed = 7
	nz.frequency = 0.04
	var img := Image.create(128, 128, false, Image.FORMAT_RGB8)
	var base := Color("5aa646")
	for y in 128:
		for x in 128:
			var n := nz.get_noise_2d(x, y) * 0.5 + 0.5
			img.set_pixel(x, y, base * (0.82 + 0.3 * n))
	img.generate_mipmaps()
	var m := StandardMaterial3D.new()
	m.albedo_texture = ImageTexture.create_from_image(img)
	m.uv1_scale = Vector3(30, 30, 1)
	m.roughness = 1.0
	var pm := PlaneMesh.new()
	pm.size = Vector2(WW + 500, WH + 500)
	var mi := MeshInstance3D.new()
	mi.mesh = pm
	mi.material_override = m
	mi.position = Vector3(WW / 2, 0, WH / 2)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


func _river() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var x := -250.0
	while x < WW + 250:
		var x2 := x + 4.0
		var z1 := ry(x)
		var z2 := ry(x2)
		var sand := Color("d9c48a")
		_quad(st, Vector3(x, 0.012, z1 - RW - 2.2), Vector3(x2, 0.012, z2 - RW - 2.2), Vector3(x2, 0.012, z2 + RW + 2.2), Vector3(x, 0.012, z1 + RW + 2.2), sand)
		_quad(st, Vector3(x, 0.025, z1 - RW), Vector3(x2, 0.025, z2 - RW), Vector3(x2, 0.025, z2 + RW), Vector3(x, 0.025, z1 + RW), Color("2c78b8"))
		_quad(st, Vector3(x, 0.03, z1 - RW * 0.45), Vector3(x2, 0.03, z2 - RW * 0.45), Vector3(x2, 0.03, z2 + RW * 0.45), Vector3(x, 0.03, z1 + RW * 0.45), Color("3f93d3"))
		x = x2
	var m := _vmat(0.15)
	m.metallic = 0.25
	_commit(st, m)


func _road() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var asphalt := Color("76727c")
	for i in N:
		var i2 := (i + 1) % N
		var p := pts[i]
		var q := pts[i2]
		var n := nrm[i]
		var n2 := nrm[i2]
		var h := hgt[i]
		var h2 := hgt[i2]
		var bridge := h > 0.35
		var col := asphalt * (0.96 + 0.06 * float((i * 7919) % 5) / 4.0)
		if bridge:
			col = Color("9a6436") if i % 2 == 0 else Color("87552c")
		_quad(st, _v3(p - n * HW, h), _v3(p + n * HW, h), _v3(q + n2 * HW, h2), _v3(q - n2 * HW, h2), col)
		if not bridge:
			var cc := Color("c4161c") if (i / 2) % 2 == 0 else Color("f4efe6")
			_quad(st, _v3(p + n * HW, h + 0.005), _v3(p + n * (HW + 1.5), h + 0.005), _v3(q + n2 * (HW + 1.5), h2 + 0.005), _v3(q + n2 * HW, h2 + 0.005), cc)
			_quad(st, _v3(p - n * HW, h + 0.005), _v3(p - n * (HW + 1.5), h + 0.005), _v3(q - n2 * (HW + 1.5), h2 + 0.005), _v3(q - n2 * HW, h2 + 0.005), cc)
			if (i / 3) % 2 == 0:
				_quad(st, _v3(p - n * 0.16, h + 0.02), _v3(p + n * 0.16, h + 0.02), _v3(q + n2 * 0.16, h2 + 0.02), _v3(q - n2 * 0.16, h2 + 0.02), Color("e9c25a"))
	_commit(st, _vmat(0.85))


func _start() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var p := pts[0]
	var n := nrm[0]
	var t := Vector2(cos(ang[0]), sin(ang[0]))
	var h := hgt[0] + 0.025
	var sq := 1.25
	var k := 0
	var s := -HW
	while s < HW - 0.01:
		for c in 2:
			var col := Color.WHITE if (k + c) % 2 == 0 else Color("c4161c")
			var o := p + n * s + t * (c * sq - sq)
			_quad(st, _v3(o, h), _v3(o + n * sq, h), _v3(o + n * sq + t * sq, h), _v3(o + t * sq, h), col)
		s += sq
		k += 1
	_commit(st, _vmat())
	# The gate is built for a 10 m road half-width: stretch it to this road, but keep the sign's text in proportion.
	var gate := _place(Data.scene("start_gate"), _v3(p, 0), -ang[0] - PI / 2)
	gate.scale.x = HW / 10.0
	for lbl in gate.find_children("*", "Label3D"):
		lbl.scale.x = 10.0 / HW


func _pads() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for pi in pads:
		for k in range(-2, 3):
			var i: int = (pi + k * 2 + N) % N
			var p := pts[i]
			var n := nrm[i]
			var t := Vector2(cos(ang[i]), sin(ang[i]))
			var h := hgt[i] + 0.03
			var P := func(a: float, b: float) -> Vector3: return _v3(p + t * a + n * b, h)
			var col := Color("ffd96b") if k % 2 == 0 else Color("f6c344")
			_quad(st, P.call(-0.6, -3.8), P.call(0.6, 0.0), P.call(-0.1, 0.0), P.call(-1.3, -3.8), col)
			_quad(st, P.call(0.6, 0.0), P.call(-0.6, 3.8), P.call(-1.3, 3.8), P.call(-0.1, 0.0), col)
	var m := _vmat(0.4)
	m.emission_enabled = true
	m.emission = Color("f6c344")
	m.emission_energy_multiplier = 0.6
	_commit(st, m)


func _bridges() -> void:
	var posts := []
	var rails := []
	for i in N:
		if hgt[i] < 0.5:
			continue
		var p := pts[i]
		var n := nrm[i]
		var h := hgt[i]
		for s: float in [-1.0, 1.0]:
			if i % 2 == 0:
				posts.append(Transform3D(Basis(), _v3(p + n * s * (HW + 0.25), h)))
			var q := pts[(i + 1) % N]
			var mid := (p + q) / 2 + n * s * (HW + 0.25)
			var b := Basis(Vector3.UP, PI / 2 - ang[i]) * Basis.from_scale(Vector3(1, 1, SP * 1.05))
			rails.append(Transform3D(b, _v3(mid, h)))
	scatter(Data.scene("bridge_post"), posts)
	scatter(Data.scene("bridge_rail"), rails)


func _lanterns() -> void:
	var posts := []
	for i in range(10, N, data.lantern_spacing):
		if hgt[i] > 0.3:
			continue
		for s: float in [-1.0, 1.0]:
			posts.append(Transform3D(Basis(), _v3(pts[i] + nrm[i] * s * (HW + 3.4), 0.0)))
	scatter(Data.scene("lantern_post"), posts)


## Variant scene keys for a kind, e.g. "tree_blossom" -> tree_blossom_a, tree_blossom_b.
func _variants(kind: String) -> Array:
	var out: Array = []
	for key in Data.SCENES:
		if key == kind or (key.begins_with(kind + "_") and key.length() == kind.length() + 2):
			out.append(key)
	return out


func _pick(rng: RandomNumberGenerator, mix: Dictionary) -> String:
	var total := 0.0
	for k in mix:
		total += mix[k]
	var x := rng.randf() * total
	for k in mix:
		x -= mix[k]
		if x <= 0:
			var v := _variants(k)
			return v[rng.randi() % v.size()]
	return _variants(mix.keys()[0])[0]


func _scatter_mix(groups: Dictionary) -> void:
	for key in groups:
		var tree: bool = key.begins_with("tree")
		scatter(Data.scene(key), groups[key], tree, 0.0 if tree else data.bush_view_distance)


func _trees() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = data.scenery_seed
	var groups := {}
	var count := 0
	for _t in data.tree_count * 6:
		if count >= data.tree_count:
			break
		var x := rng.randf_range(-90, WW + 90)
		var z := rng.randf_range(-90, WH + 90)
		if absf(z - ry(x)) < RW + 5:
			continue
		if min_dist(x, z) < HW + 7 or _near_stand(x, z):
			continue
		count += 1
		var s := rng.randf_range(0.85, 1.3)
		var xf := Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, s, s)), Vector3(x, 0, z))
		var key := _pick(rng, data.tree_mix)
		if not groups.has(key):
			groups[key] = []
		groups[key].append(xf)
	_scatter_mix(groups)


## Bushes line the roadside, between the curb and the lantern posts and a little beyond.
func _bushes() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = data.scenery_seed + 1
	var groups := {}
	var count := 0
	for _t in data.bush_count * 6:
		if count >= data.bush_count:
			break
		var i := rng.randi() % N
		if hgt[i] > 0.12:
			continue
		var side := -1.0 if rng.randf() < 0.5 else 1.0
		var p := pts[i] + nrm[i] * side * rng.randf_range(HW + 4.4, HW + 16.0)
		if absf(p.y - ry(p.x)) < RW + 3:
			continue
		if min_dist(p.x, p.y) < HW + 3.6 or _near_stand(p.x, p.y):
			continue
		count += 1
		var s := rng.randf_range(0.8, 1.35)
		var xf := Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, s, s)), Vector3(p.x, 0, p.y))
		var key := _pick(rng, data.bush_mix)
		if not groups.has(key):
			groups[key] = []
		groups[key].append(xf)
	_scatter_mix(groups)


func _hills() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 88
	var xf := []
	for i in data.hill_count:
		var t := TAU * i / float(data.hill_count) + rng.randf_range(-0.08, 0.08)
		var r := rng.randf_range(38, 60)
		var h := rng.randf_range(22, 46)
		var c := Vector3(WW / 2 + cos(t) * 260, 0, WH / 2 + sin(t) * 215)
		xf.append(Transform3D(Basis.from_scale(Vector3(r, h, r)), c))
	scatter(Data.scene("hill"), xf, false)


func _pagodas() -> void:
	for c in data.pagoda_spots:
		if min_dist(c.x, c.y) < HW + 12 or absf(c.y - ry(c.x)) < RW + 8:
			continue
		_place(Data.scene("pagoda"), Vector3(c.x, 0, c.y))


func _couplet_gates() -> void:
	for f in data.couplet_gates:
		var i := int(round(N * f)) % N
		var guard := 0
		while hgt[(i + 8) % N] > 0.3 or hgt[(i - 8 + N) % N] > 0.3 or hgt[i] > 0.3:
			i = (i + 6) % N
			guard += 1
			if guard > 40:
				break
		var g := _place(Data.scene("couplet_gate"), _v3(pts[i], 0.0), -ang[i] - PI / 2)
		g.fit(HW)
		gates.append(g)


## Draws one small copy of every scattered prop (as a MultiMesh, with shadows) at `at`, for
## main._warm_up(). The browser prepares each material's normal and shadow drawing the first time
## it is needed; without this, a tree type first coming into shadow range mid-race causes a hitch.
func warm_up_props(at: Vector3, right: Vector3) -> Node3D:
	var root := Node3D.new()
	add_child(root)
	var k := 0
	for key in Data.SCENES:
		if not (key.begins_with("tree") or key.begins_with("bush") or key in ["hill", "lantern_post", "bridge_post", "bridge_rail"]):
			continue
		var proto := Data.scene(key).instantiate()
		var parts: Array = []
		_collect(proto, Transform3D.IDENTITY, parts)
		var xf := Transform3D(Basis.from_scale(Vector3.ONE * 0.25), at + right * (k % 7 - 3) * 0.9 + Vector3.UP * (k / 7) * 0.9)
		for part in parts:
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = part[0].mesh
			mm.instance_count = 1
			mm.set_instance_transform(0, xf * part[1])
			var inst := MultiMeshInstance3D.new()
			inst.multimesh = mm
			inst.material_override = part[0].material_override
			root.add_child(inst)
		proto.free()
		k += 1
	return root


func _grandstands() -> void:
	for g in data.grandstands:
		_place(Data.scene("grandstand"), Vector3(g.x, 0, g.y), deg_to_rad(g.z))


## True if (x, z) is on or right next to a grandstand (scenery keeps clear).
func _near_stand(x: float, z: float) -> bool:
	for g in data.grandstands:
		if absf(x - g.x) < 30.0 and absf(z - g.y) < 16.0:
			return true
	return false
