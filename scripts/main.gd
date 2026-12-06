extends Node3D
## Game controller: builds the world, runs the race loop, items, camera and state changes.

enum { MENU, COUNT, RACE, DONE, PAUSED }


var track: Track
var racers: Array = []
var order: Array = []
var P: Kart
var state := MENU
var prev_state := RACE
var race_t := 0.0
var cd := 0.0
var sel := 7
var done_t := 0.0
var res_tick := 0.0
var clock := 0.0
var boxes: Array = []
var hazards: Array = []
var rockets: Array = []
var rings: Array = []
var cam: Camera3D
var hud
var racer_root: Node3D
var showroom: Showroom     # character select showroom (menu)
var font_cjk: Font
var font_title: Font
var font_brush: Font   # Ma Shan Zheng brush calligraphy, for greetings and couplets
var characters: Array = []
var kart_themes: Array = []
var tracks: Array = []        # TrackData, in Data.TRACKS order
var sel_track := 0            # chosen track (saved in user://settings.cfg)
var track_idx := -1           # track currently built
var sel_theme := 0       # player's chosen kart theme (index into kart_themes), saved in user://settings.cfg
var greetings: Array = []
var couplets: Array = []
var greet_bag: Array = []
var key_steer := 0.0      # keyboard steering, eased in so a tap gives a small correction
var featured := 7
var perf = null          # perf_monitor.gd when ?perf / ZGR_PERF=1, else null
var autopilot := false   # dev: the AI drives your kart (ZGR_AUTOPILOT=1, or ?autopilot in the web URL)


func _ready() -> void:
	randomize()
	autopilot = OS.has_environment("ZGR_AUTOPILOT")
	if OS.has_feature("web"):
		autopilot = autopilot or str(JavaScriptBridge.eval("location.search")).contains("autopilot")
	font_cjk = load("res://assets/fonts/NotoSansSC-Sub.otf")
	var ft: FontFile = load("res://assets/fonts/LilitaOne.ttf")
	var fb: Array[Font] = [font_cjk]
	ft.fallbacks = fb
	font_title = ft
	var fbrush: FontFile = load("res://assets/fonts/MaShanZheng-Sub.ttf")
	var fb2: Array[Font] = [font_cjk]
	fbrush.fallbacks = fb2
	font_brush = fbrush
	characters = Data.load_characters()
	kart_themes = Data.load_kart_themes()
	tracks = Data.load_tracks()
	_load_settings()
	# dev: force a track for testing (ZGR_TRACK=1, or ?track=1 in the web URL)
	var force := OS.get_environment("ZGR_TRACK")
	if OS.has_feature("web"):
		var q := str(JavaScriptBridge.eval("location.search"))
		var at := q.find("track=")
		if at >= 0:
			force = q.substr(at + 6, 1)
	if force.is_valid_int() and int(force) < tracks.size():
		sel_track = int(force)
	greetings = Data.load_json_list(Data.GREETINGS, "greetings")
	couplets = Data.load_json_list(Data.COUPLETS, "couplets")
	for i in characters.size():
		if characters[i].id == Data.FEATURED:
			featured = i
	sel = featured
	_env()
	_build_track(sel_track)
	racer_root = Node3D.new()
	add_child(racer_root)
	cam = Camera3D.new()
	cam.fov = 70
	cam.far = 700
	add_child(cam)
	cam.current = true
	hud = preload("res://scripts/hud.gd").new()
	hud.main = self
	add_child(hud)
	var want_perf := OS.has_environment("ZGR_PERF")
	if OS.has_feature("web"):
		want_perf = want_perf or str(JavaScriptBridge.eval("location.search")).contains("perf")
	if want_perf:
		perf = preload("res://scripts/perf_monitor.gd").new()
		add_child(perf)
	showroom = Showroom.new()
	# dev: a close-up of the selected rider in the showroom (ZGR_CLOSEUP=1, or ?closeup in the web URL)
	showroom.closeup = OS.has_environment("ZGR_CLOSEUP") or (OS.has_feature("web") and str(JavaScriptBridge.eval("location.search")).contains("closeup"))
	add_child(showroom)
	showroom.build(self)
	showroom.selected.connect(hud.show_character)
	showroom.select(sel, true)
	new_race(-1)
	state = MENU
	hud.show_menu()
	_warm_up()
	if autopilot:
		start_race()


func _load_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.load("user://settings.cfg")
	var tid: String = cfg.get_value("player", "kart_theme", "imperial")
	for i in kart_themes.size():
		if kart_themes[i].id == tid:
			sel_theme = i
	var trk: String = cfg.get_value("player", "track", "")
	for i in tracks.size():
		if tracks[i].resource_path == trk:
			sel_track = i


func set_track(i: int) -> void:
	sel_track = i
	var cfg := ConfigFile.new()
	cfg.load("user://settings.cfg")
	cfg.set_value("player", "track", tracks[i].resource_path)
	cfg.save("user://settings.cfg")


func set_theme(i: int) -> void:
	sel_theme = i
	var cfg := ConfigFile.new()
	cfg.load("user://settings.cfg")
	cfg.set_value("player", "kart_theme", kart_themes[i].id)
	cfg.save("user://settings.cfg")


## Reports a game event to the performance monitor (no-op unless ?perf is on).
func mark(tag: String) -> void:
	if perf:
		perf.mark(tag)


## Shows every effect and the greeting text once, for a few frames, while the loading screen is
## still fading out. The browser prepares each material's shader and each large character the
## first time it is drawn; doing it now stops the game freezing mid-race when they first appear.
func _warm_up() -> void:
	var root := Node3D.new()
	add_child(root)
	var basis := cam.global_transform.basis
	var at := cam.global_position - basis.z * 7.0
	var keys := ["firecracker", "orange", "shield", "lantern", "nian_ring", "item_box"]
	for k in keys.size():
		var n: Node3D = Data.scene(keys[k]).instantiate()
		root.add_child(n)
		n.global_position = at + basis.x * (k - keys.size() / 2.0) * 1.2
		if n is CPUParticles3D:
			n.emitting = true
	var b: CPUParticles3D = Data.scene("burst").instantiate()
	root.add_child(b)
	b.global_position = at
	b.emitting = true
	for t in kart_themes.size():
		var kart: Node3D = kart_themes[t].scene.instantiate()
		root.add_child(kart)
		kart.global_position = at - basis.y * 1.5 + basis.x * (t - 1) * 3.0
		for nm in ["FlameL", "FlameR"]:
			kart.get_node("Model/" + nm).visible = true
		for nm in ["FxBoost", "FxSplash", "FxDust"]:
			kart.get_node(nm).emitting = true
	var props := track.warm_up_props(at + basis.z * 2.0, basis.x)
	hud.prewarm_text(greetings)
	for _i in 4:
		await get_tree().process_frame
	root.queue_free()
	props.queue_free()
	hud.end_prewarm()


func _env() -> void:
	var we := WorldEnvironment.new()
	we.environment = load(Data.ENVIRONMENT)
	add_child(we)
	var sun := DirectionalLight3D.new()
	# The sun stays fixed for the whole race. The sky shader draws its disc where this light comes
	# from, so the sun you see and the shadows always agree. 38 degrees up gives readable shadows.
	sun.rotation_degrees = Vector3(-38, -32, 0)
	sun.light_color = Color("fff3e0")
	sun.light_energy = 1.05
	sun.shadow_enabled = true
	# Two shadow slices over 60 m: each shadow-casting object is drawn once per slice, so this
	# roughly halves the shadow work compared with the default four slices over 80 m.
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 60.0
	add_child(sun)


func _make_boxes() -> void:
	var T := track
	for f in T.data.item_box_rows:
		var i := int(round(T.N * f))
		for l in T.data.item_box_lanes:
			var p: Vector2 = T.pts[i] + T.nrm[i] * l
			var n: Node3D = Data.scene("item_box").instantiate()
			add_child(n)
			n.position = Vector3(p.x, T.hgt[i] + 1.3, p.y)
			boxes.append({"pos": p, "t": 0.0, "node": n})


# ---------- race setup ----------

func new_race(pa: int) -> void:
	for r in racers:
		r.queue_free()
	racers.clear()
	for h in hazards:
		h["node"].queue_free()
	hazards.clear()
	for k in rockets:
		k["node"].queue_free()
	rockets.clear()
	for g in rings:
		g["node"].queue_free()
	rings.clear()
	for b in boxes:
		b["t"] = 0.0
		b["node"].visible = true
	race_t = 0.0
	var pool: Array = []
	for i in characters.size():
		if i != pa and i != featured:
			pool.append(i)
	pool.shuffle()
	var roster: Array
	if pa < 0:
		roster = [featured] + pool.slice(0, 7)
		roster.shuffle()
	else:
		roster = (pool if pa == featured else [featured] + pool).slice(0, 7)
		roster.shuffle()
		roster.insert(5, pa)
	for k in roster.size():
		var kt := Kart.new()
		racer_root.add_child(kt)
		var player: bool = roster[k] == pa
		# The player's kart, and the featured racer the menu's demo camera follows, use the chosen theme.
		var chosen: bool = player or (pa < 0 and roster[k] == featured)
		var theme: KartTheme = kart_themes[sel_theme] if chosen else kart_themes.pick_random()
		kt.setup(self, characters[roster[k]], k, player, theme)
		racers.append(kt)
	P = null
	for r in racers:
		if r.is_player:
			P = r
	if P == null:
		for r in racers:
			if r.C.id == Data.FEATURED:
				P = r
	order = racers.duplicate()
	_hang_couplets()
	_update_cam(0.0, true)


## Builds track i (only if it isn't the one already built), with its item boxes.
func _build_track(i: int) -> void:
	if track and track_idx == i:
		return
	var rebuilt := track != null
	if track:
		for b in boxes:
			b["node"].queue_free()
		boxes.clear()
		track.name = "OldTrack"
		track.queue_free()
	track = Track.new()
	add_child(track)
	track.build(tracks[i])
	track_idx = i
	_make_boxes()
	if rebuilt:
		_warm_track()


## After switching tracks, draws one copy of each scenery prop out of sight under the ground for a
## few frames, so their shaders are ready before the race (see _warm_up()).
func _warm_track() -> void:
	var p: Vector2 = track.pts[0]
	var props := track.warm_up_props(Vector3(p.x, -3.0, p.y), Vector3.RIGHT)
	for _i in 4:
		await get_tree().process_frame
	props.queue_free()


func start_race() -> void:
	showroom.visible = false
	cam.fov = 70.0
	_build_track(sel_track)
	new_race(sel)
	state = COUNT
	cd = 3.0
	hud.show_race()
	hud.big("3", 0.0)


func to_menu() -> void:
	new_race(-1)
	state = MENU
	showroom.visible = true
	showroom.select(sel, true)
	hud.show_menu()


func pause() -> void:
	if state != RACE and state != COUNT:
		return
	prev_state = state
	state = PAUSED
	hud.show_pause(true)


func resume() -> void:
	if state != PAUSED:
		return
	state = prev_state
	hud.show_pause(false)


func toast(m: String) -> void:
	if state != MENU:
		hud.toast(m)


# ---------- loop ----------

func _process(delta: float) -> void:
	var dt := minf(delta, 0.033)
	if state != PAUSED:
		clock += dt
		step(dt)
	for r in racers:
		r.sync(dt if state != PAUSED else 0.0)
	_update_cam(dt)
	hud.update_hud()


func _cmp(x, y) -> bool:
	if x.fin and y.fin:
		return x.time < y.time
	if x.fin:
		return true
	if y.fin:
		return false
	return x.prog > y.prog


func step(dt: float) -> void:
	if state == MENU:
		return   # the menu shows the showroom; nothing races behind it
	for g in rings:
		g["l"] -= dt
		var t: float = 1.0 - g["l"] / 0.9
		g["node"].scale = Vector3.ONE * (1.0 + t * 14.0)
		g["mat"].albedo_color.a = 1.0 - t
	for g in rings.filter(func(x): return x["l"] <= 0):
		g["node"].queue_free()
	rings = rings.filter(func(x): return x["l"] > 0)
	for b in boxes:
		b["node"].rotate_y(dt * 1.2)
		if b["t"] > 0:
			b["t"] -= dt
			b["node"].visible = b["t"] <= 0
	if state == COUNT:
		var prev := ceili(cd)
		cd -= dt
		var now := ceili(cd)
		if cd <= 0:
			state = RACE
			mark("go")
			hud.big("Huat!", 0.7)
		elif now != prev:
			hud.big(str(now), 0.0)
		return
	race_t += dt
	order = racers.duplicate()
	order.sort_custom(_cmp)
	for i in order.size():
		order[i].place = i
	for r in racers:
		_tick_racer(r, dt)
	_collide()
	_tick_rockets(dt)
	_tick_hazards(dt)
	if state == DONE:
		done_t += dt
		res_tick -= dt
		if done_t > 1.4 and res_tick <= 0:
			res_tick = 0.4
			hud.show_results(order, P)
	if state == MENU and (race_t > 140 or racers.all(func(x): return x.fin)):
		new_race(-1)


func _key(a: Key, b: Key) -> bool:
	return Input.is_physical_key_pressed(a) or Input.is_physical_key_pressed(b)


func _tick_racer(r: Kart, dt: float) -> void:
	r.boost = maxf(0.0, r.boost - dt)
	r.shield = maxf(0.0, r.shield - dt)
	r.lantern = maxf(0.0, r.lantern - dt)
	r.inv = maxf(0.0, r.inv - dt)
	var human := r.is_player and not r.fin and state == RACE and not autopilot
	var steer := 0.0
	var brake := false
	if human:
		var target := (-1.0 if _key(KEY_LEFT, KEY_A) else 0.0) + (1.0 if _key(KEY_RIGHT, KEY_D) else 0.0)
		# Ease in over ~0.35 s while a key is held, snap back faster when it's released.
		var rate := 2.8 if absf(target) > absf(key_steer) and signf(target) == signf(key_steer) or key_steer == 0.0 else 7.0
		key_steer = move_toward(key_steer, target, rate * dt)
		steer = clampf(hud.steer_touch + Kart.steer_curve(key_steer), -1.0, 1.0)
		brake = _key(KEY_DOWN, KEY_S)
	else:
		steer = r.ai_input(dt)
	if r.is_player:
		r.rb = 1.0 if human else 0.97
	elif state == MENU:
		r.rb = r.skill
	else:
		r.rb = r.skill * clampf(1.0 - (r.prog - P.prog) * 0.0006, 0.88, 1.1)
	r.physics(steer, brake, dt)
	r.locate()
	if r.is_player and r.lap > r.last_lap:
		r.last_lap = r.lap
		mark("lap")
		var laps: int = track.data.laps
		if r.lap == laps - 1:
			toast("Final lap!")
		elif r.lap >= 1 and r.lap < laps:
			toast("Lap %d of %d" % [r.lap + 1, laps])
	if r.lap >= track.data.laps and not r.fin:
		r.fin = true
		r.time = race_t
		if r == P and state == RACE:
			_finish()
			if autopilot:
				print("FINISH place=%d time=%.2f" % [P.place + 1, P.time])
	for pi in track.pads:
		if absi(r.idx - pi) <= 4 and absf(r.lat) < 4.2 and r.spin <= 0:
			r.boost = maxf(r.boost, 0.9)
	for b in boxes:
		if b["t"] > 0:
			continue
		if b["pos"].distance_squared_to(r.pos) < 2.6 * 2.6:
			b["t"] = 3.0
			b["node"].visible = false
			burst(b["node"].position, Color("f6c344"), 14)
			if human:
				_greet()
			if r.item == "" and r.roll <= 0:
				if human:
					r.roll = 1.0
				else:
					r.item = roll_item(r.place)
					r.item_t = 0.6 + randf() * 2.5
	if r.roll > 0:
		r.roll -= dt
		if r.roll <= 0:
			r.roll = 0
			r.item = roll_item(r.place)
	if not human and r.item != "":
		r.item_t -= dt
		if r.item_t <= 0:
			_ai_use(r)
	# Goat Raft: tuck in behind another racer to fill the meter
	r.draft = false
	if r.v > 12 and r.spin <= 0:
		var fw := Vector2(cos(r.a), sin(r.a))
		for o in racers:
			if o == r:
				continue
			var dv: Vector2 = o.pos - r.pos
			var dd := dv.length()
			if dd > 2.6 and dd < 12.5 and dv.dot(fw) / dd > 0.9:
				r.draft = true
				break
	if r.draft:
		r.raft += dt * 0.4 * r.C.raft_multiplier
		if r.raft >= 1.0:
			r.raft = 0.0
			r.boost = maxf(r.boost, 1.3)
			if r == P:
				toast("Goat Raft boost! 三羊开泰" if r.C.has_special() else "Raft boost!")
	else:
		r.raft = maxf(0.0, r.raft - dt * 0.12)


func _collide() -> void:
	for i in racers.size():
		for j in range(i + 1, racers.size()):
			var a: Kart = racers[i]
			var b: Kart = racers[j]
			var dv := b.pos - a.pos
			var dd := maxf(dv.length(), 0.01)
			if dd < 3.0:
				var o := 3.0 - dd
				var n := dv / dd
				var wa := b.st_wt / (a.st_wt + b.st_wt)
				a.pos -= n * o * wa
				b.pos += n * o * (1.0 - wa)
				a.v *= 1.0 - 0.04 * wa
				b.v *= 1.0 - 0.04 * (1.0 - wa)


# ---------- items ----------

func roll_item(place: int) -> String:
	var t := place / 7.0
	var w := {"boost": 0.1 + 0.35 * t, "fire": 0.3, "orange": 0.42 - 0.32 * t, "shield": 0.26 - 0.12 * t,
		"lantern": 0.05 + 0.2 * t, "nian": (0.1 + 0.1 * t) if place >= 5 else 0.0}
	var s := 0.0
	for k in w:
		s += w[k]
	var x := randf() * s
	for k in w:
		x -= w[k]
		if x <= 0:
			return k
	return "boost"


func player_use() -> void:
	if state == RACE and P and not P.fin:
		use_item(P)


func hit(r: Kart, dur: float) -> bool:
	if r.inv > 0 or r.spin > 0 or r.lantern > 0:
		return false
	if r.shield > 0:
		r.shield = 0
		burst(r.position + Vector3.UP, Color("f6c344"), 16)
		if r == P:
			toast("Your lion mask blocked it!")
		return false
	r.spin = dur
	r.boost = 0
	mark("hit")
	burst(r.position + Vector3.UP, Color("ff5a2a"), 20)
	return true


func use_item(r: Kart) -> void:
	var t := r.item
	if t == "" or r.roll > 0:
		return
	r.item = ""
	mark("item:" + t)
	match t:
		"boost":
			r.boost = 1.5
		"fire":
			_spawn_rocket(r)
		"orange":
			_spawn_orange(r.pos - Vector2(cos(r.a), sin(r.a)) * 3.4, r.y)
		"shield":
			r.shield = 8.0
		"lantern":
			r.lantern = 3.5
		"nian":
			var lead = null
			for o in order:
				if not o.fin:
					lead = o
					break
			if lead and lead != r:
				_spawn_ring(lead.position)
				if hit(lead, 1.9):
					if r == P:
						toast("Your Nian roar spun out the %s!" % lead.C.display_name)
					else:
						toast("The %s unleashed a Nian roar on %s!" % [r.C.display_name, "you" if lead == P else "the " + lead.C.display_name])


func _ai_use(r: Kart) -> void:
	var t := r.item
	if t == "fire" and not racers.any(func(o): return o != r and o.prog > r.prog and o.prog - r.prog < 40) and randf() > 0.04:
		r.item_t = 0.4
		return
	if t == "orange" and not racers.any(func(o): return o != r and r.prog > o.prog and r.prog - o.prog < 30) and randf() > 0.05:
		r.item_t = 0.4
		return
	if t == "boost" and r.d > track.HW * 0.7:
		r.item_t = 0.3
		return
	use_item(r)


func _spawn_rocket(r: Kart) -> void:
	var n: Node3D = Data.scene("firecracker").instantiate()
	add_child(n)
	rockets.append({"f": float(r.idx + 3), "lat": clampf(r.lat, -7.0, 7.0), "o": r, "life": 2.4, "node": n, "pos": r.pos})


func _spawn_orange(p: Vector2, h: float) -> void:
	var n: Node3D = Data.scene("orange").instantiate()
	add_child(n)
	n.position = Vector3(p.x, maxf(h, 0.0) + 0.6, p.y)
	hazards.append({"pos": p, "life": 25.0, "node": n})


func _spawn_ring(at: Vector3) -> void:
	var n: Node3D = Data.scene("nian_ring").instantiate()
	var ring: MeshInstance3D = n.get_node("Ring")
	ring.material_override = ring.material_override.duplicate()
	n.position = at + Vector3.UP * 0.5
	add_child(n)
	rings.append({"node": n, "mat": ring.material_override, "l": 0.9})


func _tick_rockets(dt: float) -> void:
	var T := track
	for k in rockets:
		k["f"] += 66.0 / T.SP * dt
		k["life"] -= dt
		var i := int(k["f"]) % T.N
		var p: Vector2 = T.pts[i] + T.nrm[i] * k["lat"]
		k["pos"] = p
		k["node"].position = Vector3(p.x, T.hgt[i] + 0.8, p.y)
		k["node"].rotation.y = -T.ang[i] - PI / 2
		for r in racers:
			if r == k["o"] or k["life"] <= 0:
				continue
			if r.pos.distance_squared_to(p) < 2.6 * 2.6:
				k["life"] = 0
				burst(k["node"].position, Color("ff3a1a"), 24)
				if hit(r, 1.2):
					if r == P:
						toast("The %s's firecracker got you!" % k["o"].C.display_name)
					elif k["o"] == P:
						toast("Your firecracker hit the %s!" % r.C.display_name)
	for k in rockets:
		if k["life"] <= 0:
			k["node"].queue_free()
	rockets = rockets.filter(func(x): return x["life"] > 0)


func _tick_hazards(dt: float) -> void:
	for h in hazards:
		h["life"] -= dt
		for r in racers:
			if h["life"] <= 0:
				break
			if r.pos.distance_squared_to(h["pos"]) < 2.4 * 2.4:
				h["life"] = 0
				if hit(r, 1.0) and r == P:
					toast("Slipped on a mandarin orange!")
	for h in hazards:
		if h["life"] <= 0:
			h["node"].queue_free()
	hazards = hazards.filter(func(x): return x["life"] > 0)


func burst(at: Vector3, col: Color, amount: int) -> void:
	mark("burst")
	var p: CPUParticles3D = Data.scene("burst").instantiate()
	p.amount = amount
	p.color = col
	p.position = at
	add_child(p)
	p.emitting = true
	get_tree().create_timer(1.5).timeout.connect(p.queue_free)


# ---------- New Year text ----------

## Puts a different random couplet on each archway (new set every race).
func _hang_couplets() -> void:
	if couplets.is_empty():
		return
	var pool := couplets.duplicate()
	pool.shuffle()
	for k in track.gates.size():
		track.gates[k].set_couplet(pool[k % pool.size()])


## Shows a random greeting; every greeting appears once before any repeats.
func _greet() -> void:
	if greetings.is_empty():
		return
	if greet_bag.is_empty():
		greet_bag = greetings.duplicate()
		greet_bag.shuffle()
	mark("greeting")
	hud.greet(greet_bag.pop_back())


# ---------- finish ----------

func _finish() -> void:
	state = DONE
	done_t = 0.0
	res_tick = 0.0
	for c in [Color("f6c344"), Color("e0161f"), Color.WHITE, Color("f58a1f")]:
		burst(P.position + Vector3.UP * 2, c, 30)
	mark("finish")
	var pl := P.place + 1
	hud.hide_greet()
	hud.big("Huat!" if pl == 1 else hud.ordinal(pl), 1.3)
	var cfg := ConfigFile.new()
	cfg.load("user://best.cfg")
	var prev: float = cfg.get_value("best", P.C.id, 0.0)
	if prev <= 0.0 or P.time < prev:
		cfg.set_value("best", P.C.id, P.time)
		cfg.save("user://best.cfg")
		P.new_best = prev > 0.0
		P.best = P.time
	else:
		P.best = prev


# ---------- camera & input ----------

func _update_cam(dt: float, snap := false) -> void:
	if state == MENU and showroom:
		var vs := get_viewport().get_visible_rect().size
		cam.global_transform = showroom.camera_transform(vs.y > vs.x)
		cam.fov = 50.0
		return
	if P == null:
		return
	var f := Vector3(cos(P.a), 0, sin(P.a))
	var tgt := P.position
	var want := tgt - f * 9.0 + Vector3.UP * 4.2
	if snap:
		cam.position = want
	else:
		cam.position = cam.position.lerp(want, 1.0 - exp(-dt * 10.0))
	cam.look_at(tgt + f * 5.0 + Vector3.UP * 1.4, Vector3.UP)
	if dt > 0:
		cam.fov = lerpf(cam.fov, 80.0 if P.boost > 0 else 70.0, 1.0 - exp(-dt * 4.0))


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo:
		match e.physical_keycode:
			KEY_SPACE, KEY_UP, KEY_W:
				player_use()
			KEY_ENTER:
				if state == MENU:
					if hud.tracks_ui.visible:
						start_race()
					else:
						hud.show_tracks()
			KEY_LEFT, KEY_A:
				if state == MENU:
					showroom.step_by(-1)
			KEY_RIGHT, KEY_D:
				if state == MENU:
					showroom.step_by(1)
			KEY_P, KEY_ESCAPE:
				if state == PAUSED:
					resume()
				else:
					pause()


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		pause()
