extends CanvasLayer
## All 2D UI: race HUD, touch controls, menu, results and pause screens.

const GOLD := Color("f6c344")
const RED := Color("b3121f")
const DEEP := Color("5c0810")
const INK := Color("fff7e6")

var main
var touch := false
var steer_touch := 0.0
var pad_index := -1
var pad_origin := 0.0     # where the steering thumb first landed (relative steering, like a trackpad)
const PAD_RANGE := 110.0  # how far (UI pixels) to slide from the landing point for full lock

var race_ui: Control
var place_l: Label
var of_l: Label
var lap_l: Label
var mini
var pause_b: Button
var pad
var slot
var raft_bar: ProgressBar
var raft_l: Label
var keys_l: Label
var toast_l: Label
var big_l: Label
var portrait_l: Label
var toast_tw: Tween
var greet_box: VBoxContainer
var greet_zh: Label
var greet_py: Label
var greet_en: Label
var greet_tw: Tween
var prewarm_nodes: Array = []
var big_tw: Tween

var menu: Control              # character select overlay (over the 3D showroom)
var logo_box: VBoxContainer
var info_box: VBoxContainer
var name_l: Label
var zh_l: Label
var trait_l: Label
var years_l: Label
var dots: HBoxContainer
var stats_card: PanelContainer
var stat_bars: Array = []
var special_l: Label
var arrow_l: Button
var arrow_r: Button
var theme_box: VBoxContainer
var theme_buttons: Array = []
var race_b: Button
var help_b: Button
var help: Control
var tracks_ui: Control
var track_cards: Array = []
var track_box: BoxContainer
var drag_on := false
var drag_moved := 0.0
var drag_vel := 0.0
var drag_t := 0
var result: Control
var res_title: Label
var res_sub: Label
var res_rows: VBoxContainer
var pausep: Control


# ---------- custom-drawn controls ----------

class Minimap extends Control:
	var main
	func _draw() -> void:
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(0.36, 0.03, 0.06, 0.62)
		sb.border_color = Color("f6c344")
		sb.set_border_width_all(2)
		sb.set_corner_radius_all(12)
		draw_style_box(sb, Rect2(Vector2.ZERO, size))
		var T = main.track
		var s := minf(size.x / T.WW, size.y / T.WH) * 0.9
		var o := (size - Vector2(T.WW, T.WH) * s) / 2
		var river := PackedVector2Array()
		var x := 0.0
		while x <= T.WW:
			river.append(o + Vector2(x, T.ry(x)) * s)
			x += 10.0
		draw_polyline(river, Color(0.29, 0.59, 0.84, 0.7), 4.0, true)
		var poly := PackedVector2Array()
		for i in range(0, T.N, 4):
			poly.append(o + T.pts[i] * s)
		poly.append(poly[0])
		draw_polyline(poly, Color("fff7e6"), 4.0, true)
		for r in main.racers:
			if r != main.P:
				draw_circle(o + r.pos * s, 4.5, r.C.kart_color)
				draw_arc(o + r.pos * s, 4.5, 0, TAU, 12, Color.BLACK, 1.2, true)
		if main.P:
			draw_circle(o + main.P.pos * s, 7.0, Color("f6c344"))
			draw_arc(o + main.P.pos * s, 7.0, 0, TAU, 16, Color("7a0a12"), 2.5, true)


class SteerPad extends Control:
	var knob := 0.0
	var font: Font
	var bg_alpha := 0.72
	func _draw() -> void:
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(0.70, 0.07, 0.12, bg_alpha)
		sb.border_color = Color("f6c344")
		sb.set_border_width_all(3)
		sb.set_corner_radius_all(int(size.y / 2))
		draw_style_box(sb, Rect2(Vector2.ZERO, size))
		var c := size / 2
		var rng := size.x / 2 - size.y / 2
		draw_line(Vector2(size.y / 2, c.y), Vector2(size.x - size.y / 2, c.y), Color(1, 1, 1, 0.25), 4.0)
		draw_string(font, Vector2(16, c.y + 13), "◀", HORIZONTAL_ALIGNMENT_LEFT, -1, 36, Color("f6c344"))
		draw_string(font, Vector2(size.x - 50, c.y + 13), "▶", HORIZONTAL_ALIGNMENT_LEFT, -1, 36, Color("f6c344"))
		var kp := Vector2(c.x + knob * rng, c.y)
		draw_circle(kp, size.y * 0.36, Color("f6c344"))
		draw_circle(kp, size.y * 0.25, Color("b3121f"))


## Small map of a track for the track select cards.
class TrackPreview extends Control:
	var pts := PackedVector2Array()
	var river := PackedVector2Array()
	func _draw() -> void:
		if pts.is_empty():
			return
		var lo := pts[0]
		var hi := pts[0]
		for p in pts:
			lo = lo.min(p)
			hi = hi.max(p)
		var s := minf((size.x - 20) / maxf(hi.x - lo.x, 1), (size.y - 20) / maxf(hi.y - lo.y, 1))
		var o := (size - (hi - lo) * s) / 2 - lo * s
		if river.size() > 1:
			var rv := PackedVector2Array()
			for p in river:
				rv.append(o + p * s)
			draw_polyline(rv, Color(0.29, 0.59, 0.84, 0.8), 5.0, true)
		var poly := PackedVector2Array()
		for p in pts:
			poly.append(o + p * s)
		poly.append(poly[0])
		draw_polyline(poly, Color("5c0810"), 9.0, true)
		draw_polyline(poly, Color("fff7e6"), 5.0, true)
		draw_circle(poly[0], 6.0, Color("f6c344"))


class ItemSlot extends Control:
	var it := ""
	var font: Font
	var framed := true
	func _poly(pts: Array, col: Color) -> void:
		draw_colored_polygon(PackedVector2Array(pts), col)
	func _draw() -> void:
		if framed:
			var sb := StyleBoxFlat.new()
			sb.bg_color = Color(0.36, 0.03, 0.06, 0.85)
			sb.border_color = Color("f6c344")
			sb.set_border_width_all(3)
			sb.set_corner_radius_all(20)
			draw_style_box(sb, Rect2(Vector2.ZERO, size))
		var s := size.x / 34.0
		draw_set_transform(size / 2, 0.0, Vector2(s, s))
		var red := Color("d4141e")
		var gold := Color("f6c344")
		match it:
			"boost":
				draw_rect(Rect2(-9, -12, 18, 24), red)
				_poly([Vector2(-9, -12), Vector2(0, -3), Vector2(9, -12)], Color(0, 0, 0, 0.2))
				draw_circle(Vector2(0, -2), 5.5, gold)
			"fire":
				for k in 3:
					var ox := -5.0 + k * 5.0
					var oy := -2.0 if k == 1 else 0.0
					draw_rect(Rect2(ox - 2.6, oy - 8, 5.2, 17), red)
					draw_rect(Rect2(ox - 2.6, oy - 2, 5.2, 2.2), gold)
				draw_line(Vector2(0, -10), Vector2(3, -15), Color("6b4420"), 1.5)
				draw_circle(Vector2(3, -16), 3.0, Color("ffd34a"))
				draw_circle(Vector2(3, -16), 1.3, Color.WHITE)
			"orange":
				draw_circle(Vector2(0, 1), 10.0, Color("f58a1f"))
				draw_circle(Vector2(-3.5, -2), 3.0, Color(1, 1, 1, 0.35))
				_poly([Vector2(0, -9), Vector2(5, -12), Vector2(9, -9), Vector2(4, -8)], Color("3d8b37"))
			"shield":
				draw_circle(Vector2.ZERO, 11.5, gold)
				draw_circle(Vector2(0, 1), 8.5, red)
				for ex in [-3.6, 3.6]:
					draw_circle(Vector2(ex, -1.5), 2.8, Color.WHITE)
					draw_circle(Vector2(ex, -1.5), 1.3, Color("111111"))
				draw_rect(Rect2(-4, 4, 8, 2.2), Color.WHITE)
				_poly([Vector2(0, -14), Vector2(-2.5, -8), Vector2(2.5, -8)], gold)
			"lantern":
				draw_rect(Rect2(-5, -13, 10, 3), gold)
				draw_rect(Rect2(-5, 8, 10, 3), gold)
				draw_circle(Vector2(0, -1.5), 9.5, Color("e0161f"))
				draw_line(Vector2(0, -11), Vector2(0, 8), Color(0.96, 0.76, 0.27, 0.6), 1.0)
				draw_line(Vector2(0, 11), Vector2(0, 16), gold, 1.5)
			"nian":
				_poly([Vector2(-8, -6), Vector2(-11, -14), Vector2(-4, -9)], gold)
				_poly([Vector2(8, -6), Vector2(11, -14), Vector2(4, -9)], gold)
				draw_circle(Vector2(0, 1), 10.5, Color("53307a"))
				draw_circle(Vector2(-4, -2), 2.6, Color("ffd34a"))
				draw_circle(Vector2(4, -2), 2.6, Color("ffd34a"))
				for i in range(-2, 3):
					_poly([Vector2(i * 2.6 - 1.3, 4), Vector2(i * 2.6 + 1.3, 4), Vector2(i * 2.6, 7.5)], Color.WHITE)
			_:
				if framed:
					draw_arc(Vector2.ZERO, 9.0, 0, TAU, 24, Color(0.96, 0.76, 0.27, 0.35), 1.0, true)
		draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
		if it == "boost":
			var fs := int(7.5 * s)
			draw_string(font, size / 2 + Vector2(-fs * 0.5, -2.0 * s + fs * 0.36), "福", HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color("b3121f"))


# ---------- helpers ----------

func ordinal(n: int) -> String:
	var suf := "th"
	if n % 10 == 1 and n != 11:
		suf = "st"
	elif n % 10 == 2 and n != 12:
		suf = "nd"
	elif n % 10 == 3 and n != 13:
		suf = "rd"
	return str(n) + suf


func fmt(t: float) -> String:
	var m := int(t / 60.0)
	var s := t - m * 60
	return "%d:%05.2f" % [m, s]


func _ls(size: int, title := false, col := INK, outline := 0) -> LabelSettings:
	var l := LabelSettings.new()
	l.font = main.font_title if title else main.font_cjk
	l.font_size = size
	l.font_color = col
	if outline > 0:
		l.outline_size = outline
		l.outline_color = DEEP
	return l


func _label(text: String, size: int, title := false, col := INK, outline := 0) -> Label:
	var l := Label.new()
	l.text = text
	l.label_settings = _ls(size, title, col, outline)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _sb(bg: Color, border := Color(0, 0, 0, 0), bw := 0, r := 16) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = border
	s.set_border_width_all(bw)
	s.set_corner_radius_all(r)
	s.content_margin_left = 12
	s.content_margin_right = 12
	s.content_margin_top = 8
	s.content_margin_bottom = 8
	return s


func _button(text: String, primary := true, fs := 30) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(0, 64 if primary else 54)
	b.add_theme_font_override("font", main.font_title)
	b.add_theme_font_size_override("font_size", fs)
	if primary:
		b.add_theme_stylebox_override("normal", _sb(GOLD, Color("a87a12"), 0, 16))
		b.add_theme_stylebox_override("hover", _sb(GOLD.lightened(0.12), Color.WHITE, 0, 16))
		b.add_theme_stylebox_override("pressed", _sb(GOLD.darkened(0.12), Color.WHITE, 0, 16))
		b.add_theme_stylebox_override("focus", _sb(Color(0, 0, 0, 0), Color.WHITE, 3, 16))
		for k in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
			b.add_theme_color_override(k, RED)
	else:
		b.add_theme_stylebox_override("normal", _sb(Color(0, 0, 0, 0), GOLD, 2, 16))
		b.add_theme_stylebox_override("hover", _sb(Color(1, 1, 1, 0.08), GOLD, 2, 16))
		b.add_theme_stylebox_override("pressed", _sb(Color(1, 1, 1, 0.15), GOLD, 2, 16))
		b.add_theme_stylebox_override("focus", _sb(Color(0, 0, 0, 0), Color.WHITE, 2, 16))
		for k in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
			b.add_theme_color_override(k, GOLD)
	return b


func _anchor(c: Control, al: float, at: float, ar: float, ab: float, ol: float, ot: float, orr: float, ob: float) -> void:
	c.anchor_left = al
	c.anchor_top = at
	c.anchor_right = ar
	c.anchor_bottom = ab
	c.offset_left = ol
	c.offset_top = ot
	c.offset_right = orr
	c.offset_bottom = ob


# ---------- build ----------

func _ready() -> void:
	touch = DisplayServer.is_touchscreen_available()
	_build_race()
	_build_menu()
	_build_result()
	_build_pause()
	get_viewport().size_changed.connect(_resize)
	_resize()


func _build_race() -> void:
	race_ui = Control.new()
	race_ui.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(race_ui)
	_anchor(race_ui, 0, 0, 1, 1, 0, 0, 0, 0)
	var top := HBoxContainer.new()
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top.add_theme_constant_override("separation", 4)
	race_ui.add_child(top)
	_anchor(top, 0, 0, 0, 0, 22, 10, 300, 90)
	place_l = _label("1st", 66, true, GOLD, 12)
	top.add_child(place_l)
	of_l = _label("/8", 28, true, INK, 8)
	of_l.size_flags_vertical = Control.SIZE_SHRINK_END
	top.add_child(of_l)
	lap_l = _label("Lap 1/3", 24, false, INK, 8)
	race_ui.add_child(lap_l)
	_anchor(lap_l, 0, 0, 0, 0, 24, 92, 420, 126)
	mini = Minimap.new()
	mini.main = main
	mini.mouse_filter = Control.MOUSE_FILTER_IGNORE
	race_ui.add_child(mini)
	_anchor(mini, 1, 0, 1, 0, -296, 14, -76, 164)
	pause_b = _button("II", true, 24)
	pause_b.custom_minimum_size = Vector2(52, 52)
	race_ui.add_child(pause_b)
	_anchor(pause_b, 1, 0, 1, 0, -66, 14, -14, 66)
	pause_b.pressed.connect(func(): main.pause())
	pad = SteerPad.new()
	pad.font = main.font_cjk
	pad.mouse_filter = Control.MOUSE_FILTER_IGNORE
	race_ui.add_child(pad)
	_anchor(pad, 0, 1, 0, 1, 26, -146, 356, -30)
	slot = ItemSlot.new()
	slot.font = main.font_cjk
	slot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	race_ui.add_child(slot)
	_anchor(slot, 1, 1, 1, 1, -170, -170, -30, -30)
	raft_bar = ProgressBar.new()
	raft_bar.show_percentage = false
	raft_bar.max_value = 100
	raft_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	raft_bar.add_theme_stylebox_override("background", _sb(Color(0, 0, 0, 0.5), GOLD, 2, 8))
	var fill := _sb(GOLD, Color(0, 0, 0, 0), 0, 8)
	raft_bar.add_theme_stylebox_override("fill", fill)
	race_ui.add_child(raft_bar)
	_anchor(raft_bar, 1, 1, 1, 1, -190, -200, -10, -184)
	raft_l = _label("Raft", 18, false, INK, 6)
	raft_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	race_ui.add_child(raft_l)
	_anchor(raft_l, 1, 1, 1, 1, -230, -232, 30, -204)
	keys_l = _label("← → or A/D steer  ·  Space item  ·  ↓ brake  ·  P pause", 18, false, INK, 6)
	keys_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	race_ui.add_child(keys_l)
	_anchor(keys_l, 0, 1, 1, 1, 0, -40, 0, -12)
	toast_l = _label("", 26, false, INK, 10)
	toast_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	toast_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	race_ui.add_child(toast_l)
	_anchor(toast_l, 0, 0, 1, 0, 40, 132, -40, 200)
	greet_box = VBoxContainer.new()
	greet_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	greet_box.alignment = BoxContainer.ALIGNMENT_CENTER
	greet_box.add_theme_constant_override("separation", 0)
	race_ui.add_child(greet_box)
	_anchor(greet_box, 0, 0.16, 1, 0.6, 20, 0, -20, 0)
	greet_zh = Label.new()
	var gs := LabelSettings.new()
	gs.font = main.font_brush
	gs.font_size = 104
	gs.font_color = GOLD
	gs.outline_size = 18
	gs.outline_color = DEEP
	gs.shadow_size = 10
	gs.shadow_color = Color(0, 0, 0, 0.35)
	gs.shadow_offset = Vector2(0, 5)
	greet_zh.label_settings = gs
	greet_zh.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	greet_zh.mouse_filter = Control.MOUSE_FILTER_IGNORE
	greet_box.add_child(greet_zh)
	greet_py = _label("", 22, false, INK, 7)
	greet_py.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	greet_box.add_child(greet_py)
	greet_en = _label("", 26, true, GOLD, 9)
	greet_en.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	greet_en.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	greet_box.add_child(greet_en)
	greet_box.modulate.a = 0.0
	portrait_l = _label("Tip: turn your phone sideways for a wider view", 20, false, GOLD, 8)
	portrait_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	portrait_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	race_ui.add_child(portrait_l)
	_anchor(portrait_l, 0, 0, 1, 0, 20, 200, -20, 260)
	big_l = _label("", 150, true, GOLD, 18)
	big_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	big_l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	race_ui.add_child(big_l)
	_anchor(big_l, 0, 0, 1, 1, 0, 0, 0, 0)


func _round_button(text: String, fs: int, d: float) -> Button:
	var b := _button(text, true, fs)
	b.custom_minimum_size = Vector2(d, d)
	for st in ["normal", "hover", "pressed"]:
		var sb: StyleBoxFlat = b.get_theme_stylebox(st).duplicate()
		sb.set_corner_radius_all(int(d / 2))
		b.add_theme_stylebox_override(st, sb)
	b.focus_mode = Control.FOCUS_NONE
	return b


## Character select: a game-style overlay on top of the 3D showroom (scripts/showroom.gd).
## Drag or swipe sideways, use the arrows or the arrow keys to browse; RACE! starts.
func _build_menu() -> void:
	menu = Control.new()
	menu.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(menu)
	_anchor(menu, 0, 0, 1, 1, 0, 0, 0, 0)
	# logo
	logo_box = VBoxContainer.new()
	logo_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	logo_box.add_theme_constant_override("separation", 0)
	menu.add_child(logo_box)
	logo_box.add_child(_label("Zodiac Great Race", 34, true, GOLD, 9))
	logo_box.add_child(_label("Goat Edition · 羊年大吉 2027", 17, false, INK, 6))
	# how to play
	help_b = _button("How to play", false, 18)
	help_b.custom_minimum_size = Vector2(150, 46)
	help_b.focus_mode = Control.FOCUS_NONE
	help_b.add_theme_stylebox_override("normal", _sb(Color(0.36, 0.03, 0.06, 0.75), GOLD, 2, 16))
	help_b.pressed.connect(func(): help.visible = true)
	menu.add_child(help_b)
	# name, personality, zodiac years, dots
	info_box = VBoxContainer.new()
	info_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	info_box.add_theme_constant_override("separation", 2)
	menu.add_child(info_box)
	var name_row := HBoxContainer.new()
	name_row.alignment = BoxContainer.ALIGNMENT_CENTER
	name_row.add_theme_constant_override("separation", 14)
	name_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	info_box.add_child(name_row)
	name_l = _label("Goat", 64, true, GOLD, 14)
	name_row.add_child(name_l)
	zh_l = Label.new()
	var zs := LabelSettings.new()
	zs.font = main.font_brush
	zs.font_size = 66
	zs.font_color = Color.WHITE
	zs.outline_size = 14
	zs.outline_color = DEEP
	zh_l.label_settings = zs
	name_row.add_child(zh_l)
	trait_l = _label("", 22, false, INK, 8)
	trait_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	info_box.add_child(trait_l)
	years_l = _label("", 16, false, Color(1, 0.97, 0.9, 0.85), 6)
	years_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	info_box.add_child(years_l)
	dots = HBoxContainer.new()
	dots.alignment = BoxContainer.ALIGNMENT_CENTER
	dots.add_theme_constant_override("separation", 6)
	dots.mouse_filter = Control.MOUSE_FILTER_IGNORE
	info_box.add_child(dots)
	for i in main.characters.size():
		var d := Panel.new()
		d.custom_minimum_size = Vector2(10, 10)
		d.mouse_filter = Control.MOUSE_FILTER_IGNORE
		d.add_theme_stylebox_override("panel", _sb(Color(1, 1, 1, 0.35), Color(0, 0, 0, 0), 0, 5))
		dots.add_child(d)
	# stats card
	stats_card = PanelContainer.new()
	stats_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stats_card.add_theme_stylebox_override("panel", _sb(Color(0.36, 0.03, 0.06, 0.78), Color(0.96, 0.76, 0.27, 0.55), 2, 16))
	menu.add_child(stats_card)
	var sv := VBoxContainer.new()
	sv.add_theme_constant_override("separation", 5)
	sv.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stats_card.add_child(sv)
	for lbl in ["Speed", "Accel", "Handling", "Weight"]:
		var row := HBoxContainer.new()
		row.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var l := _label(lbl, 18)
		l.custom_minimum_size = Vector2(96, 0)
		row.add_child(l)
		var pb := ProgressBar.new()
		pb.max_value = 5
		pb.show_percentage = false
		pb.mouse_filter = Control.MOUSE_FILTER_IGNORE
		pb.custom_minimum_size = Vector2(0, 14)
		pb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		pb.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		pb.add_theme_stylebox_override("background", _sb(Color(0, 0, 0, 0.45), Color(0, 0, 0, 0), 0, 7))
		pb.add_theme_stylebox_override("fill", _sb(GOLD, Color(0, 0, 0, 0), 0, 7))
		row.add_child(pb)
		sv.add_child(row)
		stat_bars.append(pb)
	special_l = _label("", 16, false, GOLD)
	special_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	sv.add_child(special_l)
	# arrows
	arrow_l = _round_button("◀", 30, 70)
	arrow_l.add_theme_font_override("font", main.font_cjk)
	arrow_l.pressed.connect(func(): main.showroom.step_by(-1))
	menu.add_child(arrow_l)
	arrow_r = _round_button("▶", 30, 70)
	arrow_r.add_theme_font_override("font", main.font_cjk)
	arrow_r.pressed.connect(func(): main.showroom.step_by(1))
	menu.add_child(arrow_r)
	# kart theme pills + race button
	theme_box = VBoxContainer.new()
	theme_box.add_theme_constant_override("separation", 8)
	menu.add_child(theme_box)
	var tl := _label("Kart · looks only", 16, false, INK, 6)
	theme_box.add_child(tl)
	var trow := HBoxContainer.new()
	trow.add_theme_constant_override("separation", 6)
	theme_box.add_child(trow)
	var tgroup := ButtonGroup.new()
	for i in main.kart_themes.size():
		var kt: KartTheme = main.kart_themes[i]
		var b := Button.new()
		b.toggle_mode = true
		b.button_group = tgroup
		b.focus_mode = Control.FOCUS_NONE
		b.text = "%s\n%s" % [kt.display_name.replace(" Chariot", ""), kt.chinese]
		b.tooltip_text = kt.description
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.custom_minimum_size = Vector2(0, 58)
		b.add_theme_font_override("font", main.font_title)
		b.add_theme_font_size_override("font_size", 17)
		b.add_theme_stylebox_override("normal", _sb(Color(0.2, 0.02, 0.04, 0.75), Color(0.96, 0.76, 0.27, 0.4), 2, 14))
		b.add_theme_stylebox_override("hover", _sb(Color(0.3, 0.03, 0.06, 0.85), GOLD, 2, 14))
		b.add_theme_stylebox_override("pressed", _sb(RED, GOLD, 3, 14))
		b.add_theme_stylebox_override("hover_pressed", _sb(RED, GOLD, 3, 14))
		for k in ["font_color", "font_hover_color", "font_pressed_color", "font_hover_pressed_color"]:
			b.add_theme_color_override(k, INK)
		b.pressed.connect(_pick_theme.bind(i))
		trow.add_child(b)
		theme_buttons.append(b)
	theme_buttons[main.sel_theme].button_pressed = true
	race_b = _button("RACE!", true, 40)
	race_b.custom_minimum_size = Vector2(0, 76)
	race_b.focus_mode = Control.FOCUS_NONE
	race_b.pressed.connect(show_tracks)
	theme_box.add_child(race_b)
	_build_help()
	_build_tracks()


## Track select: shown after RACE! on the character select. One card per track (map, name,
## difficulty, length, description); tap a card to choose it, then GO!
func _build_tracks() -> void:
	tracks_ui = ColorRect.new()
	(tracks_ui as ColorRect).color = Color(0.2, 0.01, 0.03, 0.82)
	tracks_ui.visible = false
	add_child(tracks_ui)
	_anchor(tracks_ui, 0, 0, 1, 1, 0, 0, 0, 0)
	var outer := VBoxContainer.new()
	outer.add_theme_constant_override("separation", 14)
	tracks_ui.add_child(outer)
	_anchor(outer, 0, 0, 1, 1, 20, 16, -20, -16)
	var title := _label("Choose a track", 44, true, GOLD, 10)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	outer.add_child(title)
	var sc := ScrollContainer.new()
	sc.size_flags_vertical = Control.SIZE_EXPAND_FILL
	outer.add_child(sc)
	track_box = BoxContainer.new()
	track_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	track_box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	track_box.alignment = BoxContainer.ALIGNMENT_CENTER
	track_box.add_theme_constant_override("separation", 16)
	sc.add_child(track_box)
	var group := ButtonGroup.new()
	for i in main.tracks.size():
		var td: TrackData = main.tracks[i]
		var card := Button.new()
		card.toggle_mode = true
		card.button_group = group
		card.focus_mode = Control.FOCUS_NONE
		card.custom_minimum_size = Vector2(320, 0)
		card.size_flags_vertical = Control.SIZE_EXPAND_FILL
		card.add_theme_stylebox_override("normal", _sb(Color(0.36, 0.03, 0.06, 0.92), Color(0.96, 0.76, 0.27, 0.4), 2, 20))
		card.add_theme_stylebox_override("hover", _sb(Color(0.45, 0.04, 0.08, 0.95), GOLD, 2, 20))
		card.add_theme_stylebox_override("pressed", _sb(Color(0.55, 0.05, 0.09, 0.97), GOLD, 5, 20))
		card.add_theme_stylebox_override("hover_pressed", _sb(Color(0.55, 0.05, 0.09, 0.97), GOLD, 5, 20))
		card.pressed.connect(_pick_track.bind(i))
		track_box.add_child(card)
		track_cards.append(card)
		var vb := VBoxContainer.new()
		vb.mouse_filter = Control.MOUSE_FILTER_IGNORE
		vb.add_theme_constant_override("separation", 6)
		card.add_child(vb)
		_anchor(vb, 0, 0, 1, 1, 16, 14, -16, -14)
		var prev := TrackPreview.new()
		prev.mouse_filter = Control.MOUSE_FILTER_IGNORE
		prev.custom_minimum_size = Vector2(0, 130)
		var t := Track.new()
		t.data = td
		t.HW = td.road_half_width
		t.RW = td.river_half_width
		t.build_path()
		for k in range(0, t.N, 6):
			prev.pts.append(t.pts[k])
		if td.has_river:
			var x := -20.0
			while x <= td.world_size.x + 20:
				prev.river.append(Vector2(x, t.ry(x)))
				x += 10.0
		var length := t.LEN
		t.free()
		vb.add_child(prev)
		var nm := HBoxContainer.new()
		nm.mouse_filter = Control.MOUSE_FILTER_IGNORE
		nm.add_theme_constant_override("separation", 10)
		vb.add_child(nm)
		nm.add_child(_label(td.display_name, 26, true, GOLD, 6))
		var zh := _label(td.chinese, 26, false, INK, 6)
		zh.label_settings.font = main.font_brush
		nm.add_child(zh)
		var diff: String = ["Easy", "Medium", "Hard"][td.difficulty - 1]
		var stars := "★".repeat(td.difficulty) + "☆".repeat(3 - td.difficulty)
		vb.add_child(_label("%s  %s   ·   %d m a lap · %d laps" % [stars, diff, int(round(length)), td.laps], 18, false, INK, 4))
		var d := _label(td.description, 17, false, Color(1, 0.97, 0.9, 0.9))
		d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		vb.add_child(d)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	outer.add_child(row)
	var back := _button("Back", false, 24)
	back.custom_minimum_size = Vector2(160, 64)
	back.focus_mode = Control.FOCUS_NONE
	back.pressed.connect(func(): tracks_ui.visible = false)
	row.add_child(back)
	var go := _button("GO!", true, 40)
	go.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	go.custom_minimum_size = Vector2(0, 72)
	go.focus_mode = Control.FOCUS_NONE
	go.pressed.connect(func(): main.start_race())
	row.add_child(go)
	track_cards[main.sel_track].button_pressed = true


func show_tracks() -> void:
	tracks_ui.visible = true
	track_cards[main.sel_track].button_pressed = true


func _pick_track(i: int) -> void:
	main.set_track(i)


## The old menu text (controls, 福 boxes, Goat Raft, items), now behind the "How to play" button.
func _build_help() -> void:
	help = ColorRect.new()
	(help as ColorRect).color = Color(0, 0, 0, 0.55)
	help.visible = false
	add_child(help)
	_anchor(help, 0, 0, 1, 1, 0, 0, 0, 0)
	var pc := PanelContainer.new()
	pc.add_theme_stylebox_override("panel", _sb(Color(0.36, 0.03, 0.06, 0.97), GOLD, 3, 20))
	help.add_child(pc)
	_anchor(pc, 0.5, 0.5, 0.5, 0.5, -300, -300, 300, 300)
	help.set_meta("panel", pc)
	var outer := VBoxContainer.new()
	outer.add_theme_constant_override("separation", 10)
	pc.add_child(outer)
	var sc := ScrollContainer.new()
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sc.size_flags_vertical = Control.SIZE_EXPAND_FILL
	outer.add_child(sc)
	var mg := MarginContainer.new()
	mg.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for k in ["margin_left", "margin_right", "margin_top"]:
		mg.add_theme_constant_override(k, 18)
	sc.add_child(mg)
	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 12)
	mg.add_child(vb)
	vb.add_child(_label("How to play", 34, true, GOLD))
	var how := ""
	if touch:
		how += "• Your kart speeds up on its own. Put your thumb on the steering bar and slide left or right from where it landed; small slides turn gently. Tap the item box on the right to use an item.\n"
	else:
		how += "• Your kart speeds up on its own. ← → or A/D to steer, ↓ to brake, Space to use an item, P to pause.\n"
	how += "• Drive through the gold 福 boxes (hung upside down, so luck \"arrives\") to pick up an item and a New Year greeting. Gold arrows give a speed boost.\n"
	how += "• Goat Raft: tuck in right behind another racer to fill the raft meter for a free boost. The Goat fills it twice as fast.\n"
	how += "• Grass slows you down and the river slows you even more. Stay on the road and the bridges.\n"
	how += "• On this screen: swipe or use ◀ ▶ (or the arrow keys) to pick your animal, choose a kart, then RACE!"
	var hl := _label(how, 18)
	hl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	vb.add_child(hl)
	vb.add_child(_label("Items", 30, true, GOLD))
	for it in Data.ITEMS:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 12)
		var ic := ItemSlot.new()
		ic.font = main.font_cjk
		ic.framed = false
		ic.it = it
		ic.custom_minimum_size = Vector2(50, 50)
		ic.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_child(ic)
		var l := _label("%s. %s" % Data.INFO[it], 17)
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		row.add_child(l)
		vb.add_child(row)
	var close := _button("Close", true, 24)
	close.custom_minimum_size = Vector2(0, 54)
	close.pressed.connect(func(): help.visible = false)
	outer.add_child(close)


func _build_result() -> void:
	result = CenterContainer.new()
	add_child(result)
	_anchor(result, 0, 0, 1, 1, 0, 0, 0, 0)
	var pc := PanelContainer.new()
	pc.custom_minimum_size = Vector2(520, 0)
	pc.add_theme_stylebox_override("panel", _sb(Color(0.36, 0.03, 0.06, 0.94), GOLD, 3, 20))
	result.add_child(pc)
	var mg := MarginContainer.new()
	for k in ["margin_left", "margin_right", "margin_top", "margin_bottom"]:
		mg.add_theme_constant_override(k, 22)
	pc.add_child(mg)
	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 8)
	mg.add_child(vb)
	res_title = _label("Huat ah!", 44, true, GOLD, 8)
	res_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	res_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	vb.add_child(res_title)
	res_sub = _label("", 20)
	res_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vb.add_child(res_sub)
	res_rows = VBoxContainer.new()
	res_rows.add_theme_constant_override("separation", 2)
	vb.add_child(res_rows)
	var again := _button("Race again")
	again.pressed.connect(func(): main.start_race())
	vb.add_child(again)
	var change := _button("Change racer", false, 24)
	change.pressed.connect(func(): main.to_menu())
	vb.add_child(change)


func _build_pause() -> void:
	pausep = CenterContainer.new()
	add_child(pausep)
	_anchor(pausep, 0, 0, 1, 1, 0, 0, 0, 0)
	var pc := PanelContainer.new()
	pc.custom_minimum_size = Vector2(360, 0)
	pc.add_theme_stylebox_override("panel", _sb(Color(0.36, 0.03, 0.06, 0.94), GOLD, 3, 20))
	pausep.add_child(pc)
	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 12)
	pc.add_child(vb)
	var t := _label("Paused", 48, true, GOLD, 8)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vb.add_child(t)
	var r := _button("Resume")
	r.pressed.connect(func(): main.resume())
	vb.add_child(r)
	var q := _button("Quit to menu", false, 24)
	q.pressed.connect(func(): main.to_menu())
	vb.add_child(q)


func _pick_theme(i: int) -> void:
	main.set_theme(i)
	main.showroom.rebuild_karts()


## Shows the animal the showroom has scrolled to (connected to Showroom.selected).
func show_character(i: int) -> void:
	main.sel = i
	var a: CharacterData = main.characters[i]
	name_l.text = a.display_name
	zh_l.text = a.chinese
	trait_l.text = a.personality
	var y0 := 2008 + i                     # 2008 was a Year of the Rat
	years_l.text = "Year of the %s: %d · %d · %d" % [a.display_name, y0 - 12, y0, y0 + 12]
	var st := a.stats()
	for k in 4:
		stat_bars[k].value = st[k]
	special_l.text = ("Special: " + a.special) if a.special != "" else ""
	special_l.visible = special_l.text != ""
	for k in dots.get_child_count():
		var on := k == i
		dots.get_child(k).add_theme_stylebox_override("panel", _sb(GOLD if on else Color(1, 1, 1, 0.35), Color(0, 0, 0, 0), 0, 5))
		dots.get_child(k).custom_minimum_size = Vector2(22 if on else 10, 10)
	race_b.text = "RACE!"
	arrow_l.disabled = i == 0
	arrow_r.disabled = i == main.characters.size() - 1


func _resize() -> void:
	var vs := get_viewport().get_visible_rect().size
	_layout_menu(vs)
	pad.visible = touch
	keys_l.visible = not touch
	# Portrait: steering bar centred, a little below the middle of the screen, where a thumb rests.
	# Landscape: bottom-left corner.
	# The steering bar is half see-through in both orientations.
	pad.modulate.a = 0.55
	if vs.y > vs.x:
		# Portrait: nearly full width, a little below the middle, with the Raft meter centred under it.
		_anchor(pad, 0, 0.7, 1, 0.7, 14, -58, -14, 58)
		_anchor(raft_l, 0.5, 0.7, 0.5, 0.7, -130, 64, 130, 90)
		_anchor(raft_bar, 0.5, 0.7, 0.5, 0.7, -95, 94, 95, 110)
	else:
		_anchor(pad, 0, 1, 0, 1, 26, -146, 356, -30)
		_anchor(raft_l, 1, 1, 1, 1, -230, -232, 30, -204)
		_anchor(raft_bar, 1, 1, 1, 1, -190, -200, -10, -184)
	pad.queue_redraw()


# ---------- state views ----------

func _layout_menu(vs: Vector2) -> void:
	var portrait := vs.y > vs.x
	track_box.vertical = portrait
	for c in track_cards:
		c.custom_minimum_size = Vector2(0, 330) if portrait else Vector2(minf(420.0, (vs.x - 70) / maxf(track_cards.size(), 1)), 0)
	_anchor(logo_box, 0, 0, 0, 0, 18, 12, 380, 80)
	_anchor(help_b, 1, 0, 1, 0, -166, 14, -16, 60)
	var hp: Control = help.get_meta("panel")
	var hw := minf(300.0, vs.x / 2 - 16)
	var hh := minf(300.0, vs.y / 2 - 16)
	_anchor(hp, 0.5, 0.5, 0.5, 0.5, -hw, -hh, hw, hh)
	if portrait:
		_anchor(arrow_l, 0, 0.33, 0, 0.33, 10, -35, 80, 35)
		_anchor(arrow_r, 1, 0.33, 1, 0.33, -80, -35, -10, 35)
		_anchor(info_box, 0, 0.53, 1, 0.53, 16, 0, -16, 150)
		_anchor(stats_card, 0.5, 0.53, 0.5, 0.53, -170, 178, 170, 358)
		_anchor(theme_box, 0, 1, 1, 1, 16, -210, -16, -20)
	else:
		_anchor(arrow_l, 0, 0.47, 0, 0.47, 14, -35, 84, 35)
		_anchor(arrow_r, 1, 0.47, 1, 0.47, -84, -35, -14, 35)
		_anchor(info_box, 0.5, 0, 0.5, 0, -260, 10, 260, 160)
		_anchor(stats_card, 0, 1, 0, 1, 20, -232, 330, -20)
		_anchor(theme_box, 1, 1, 1, 1, -410, -200, -20, -20)


func show_menu() -> void:
	menu.visible = true
	help.visible = false
	tracks_ui.visible = false
	race_ui.visible = false
	result.visible = false
	pausep.visible = false
	big_l.text = ""
	hide_greet()
	steer_touch = 0.0
	pad_index = -1


func show_race() -> void:
	menu.visible = false
	tracks_ui.visible = false
	race_ui.visible = true
	result.visible = false
	pausep.visible = false
	toast_l.text = ""
	hide_greet()
	var vs := get_viewport().get_visible_rect().size
	portrait_l.visible = touch and vs.y > vs.x
	if portrait_l.visible:
		portrait_l.modulate.a = 1.0
		var tw := create_tween()
		tw.tween_interval(3.5)
		tw.tween_property(portrait_l, "modulate:a", 0.0, 0.5)


func show_pause(on: bool) -> void:
	pausep.visible = on


func show_results(order: Array, P) -> void:
	result.visible = true
	var pl: int = P.place + 1
	if pl == 1:
		res_title.text = "Huat ah! You won!"
	elif pl <= 3:
		res_title.text = "%s place, on the podium!" % ordinal(pl)
	else:
		res_title.text = "You finished %s" % ordinal(pl)
	var s := "%s %s · %s" % [P.C.display_name, P.C.chinese, fmt(P.time)]
	if P.best > 0:
		s += " · best %s" % fmt(P.best)
	if P.new_best:
		s += " · new best!"
	res_sub.text = s
	for c in res_rows.get_children():
		c.queue_free()
	for i in order.size():
		var r = order[i]
		var row := HBoxContainer.new()
		var me: bool = r == P
		var c := GOLD if me else INK
		var n := _label(str(i + 1), 22, true, GOLD)
		n.custom_minimum_size = Vector2(40, 0)
		row.add_child(n)
		var nm := _label("%s %s%s" % [r.C.display_name, r.C.chinese, "  (you)" if me else ""], 20, false, c)
		nm.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(nm)
		row.add_child(_label(fmt(r.time) if r.fin else "racing…", 20, false, c))
		res_rows.add_child(row)


func toast(m: String) -> void:
	toast_l.text = m
	toast_l.modulate.a = 1.0
	if toast_tw:
		toast_tw.kill()
	toast_tw = create_tween()
	toast_tw.tween_interval(1.7)
	toast_tw.tween_property(toast_l, "modulate:a", 0.0, 0.3)


## Draws every greeting's characters (and the HUD's big text) once at the exact sizes used in
## play, so the font's glyphs are rendered during loading instead of mid-race. See main._warm_up().
func prewarm_text(greetings: Array) -> void:
	var zh := ""
	var py := ""
	var en := ""
	for g in greetings:
		zh += g.get("zh", "")
		py += g.get("py", "") + " "
		en += g.get("en", "") + " "
	var latin := "0123456789 stndrdthLap/·:.racing… Huat!ah You won Final lap Raft boost Goat ×2"
	var names := ""
	for c in main.characters:
		names += c.display_name + " " + c.chinese + " "
	var jobs := [[greet_zh.label_settings, zh], [greet_py.label_settings, py], [greet_en.label_settings, en],
		[big_l.label_settings, latin], [place_l.label_settings, latin], [toast_l.label_settings, en + latin],
		[res_title.label_settings, latin + "place, on the podium! You finished won"],
		[_ls(20), names + latin + " (you) best new"], [_ls(22, true, GOLD), "12345678"],
		[name_l.label_settings, names], [zh_l.label_settings, names]]
	for j in jobs:
		var l := Label.new()
		l.label_settings = j[0]
		l.text = j[1]
		l.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
		l.size = Vector2(4000, 4000)
		l.position = Vector2(0, 0)
		l.modulate = Color(1, 1, 1, 0.01)
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(l)
		prewarm_nodes.append(l)


func end_prewarm() -> void:
	for n in prewarm_nodes:
		n.queue_free()
	prewarm_nodes.clear()


## Pops a New Year greeting up in the middle of the screen for a few seconds.
func greet(g: Dictionary) -> void:
	greet_zh.text = g.get("zh", "")
	greet_py.text = g.get("py", "")
	greet_en.text = g.get("en", "")
	if greet_tw:
		greet_tw.kill()
	greet_box.pivot_offset = greet_box.size / 2
	greet_box.scale = Vector2(0.7, 0.7)
	greet_box.modulate.a = 0.0
	greet_tw = create_tween()
	greet_tw.set_parallel(true)
	greet_tw.tween_property(greet_box, "modulate:a", 1.0, 0.18)
	greet_tw.tween_property(greet_box, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	greet_tw.chain().tween_interval(2.3)
	greet_tw.chain().tween_property(greet_box, "modulate:a", 0.0, 0.45)


func hide_greet() -> void:
	if greet_tw:
		greet_tw.kill()
	greet_box.modulate.a = 0.0


func big(m: String, hide_after: float) -> void:
	big_l.text = m
	big_l.modulate.a = 1.0
	if big_tw:
		big_tw.kill()
	if hide_after > 0:
		big_tw = create_tween()
		big_tw.tween_interval(hide_after)
		big_tw.tween_property(big_l, "modulate:a", 0.0, 0.25)


func update_hud() -> void:
	if not race_ui.visible:
		return
	var P = main.P
	place_l.text = ordinal(P.place + 1)
	var laps: int = main.track.data.laps
	var lap := clampi(P.lap + 1, 1, laps)
	lap_l.text = "Lap %d/%d · %s" % [lap, laps, fmt(P.time if P.fin else main.race_t)]
	mini.queue_redraw()
	var it: String = P.item
	if P.roll > 0:
		it = Data.ITEMS[int(main.clock * 14) % 6]
	if slot.it != it:
		slot.it = it
		slot.queue_redraw()
	raft_bar.value = P.raft * 100.0
	raft_l.text = "Goat Raft ×2" if P.C.has_special() else "Raft"


# ---------- character select input ----------

## Drag or swipe anywhere outside the buttons to browse animals; a horizontal trackpad swipe or
## the mouse wheel also steps through them.
func _unhandled_input(e: InputEvent) -> void:
	if not menu.visible or help.visible or tracks_ui.visible:
		return
	var w := get_viewport().get_visible_rect().size.x
	var slot_px := maxf(w * 0.42, 160.0)
	if e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_LEFT:
			if e.pressed:
				drag_on = true
				drag_vel = 0.0
				drag_t = Time.get_ticks_msec()
			elif drag_on:
				drag_on = false
				main.showroom.release(drag_vel)
		elif e.pressed and Time.get_ticks_msec() - drag_t > 220:
			if e.button_index in [MOUSE_BUTTON_WHEEL_DOWN, MOUSE_BUTTON_WHEEL_RIGHT]:
				main.showroom.step_by(1)
				drag_t = Time.get_ticks_msec()
			elif e.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_LEFT]:
				main.showroom.step_by(-1)
				drag_t = Time.get_ticks_msec()
	elif e is InputEventMouseMotion and drag_on:
		var slots: float = -e.relative.x / slot_px
		main.showroom.drag(slots)
		var now := Time.get_ticks_msec()
		var secs := maxf(now - drag_t, 1) / 1000.0
		drag_vel = lerpf(drag_vel, slots / secs, 0.5)
		drag_t = now
	elif e is InputEventPanGesture:
		if absf(e.delta.x) > 0.6 and Time.get_ticks_msec() - drag_t > 300:
			main.showroom.step_by(1 if e.delta.x > 0 else -1)
			drag_t = Time.get_ticks_msec()


# ---------- touch input ----------

## Relative steering: wherever the thumb lands counts as straight ahead; sliding left or right from
## there steers. The slide is shaped by Kart.steer_curve, so small slides turn gently.
func _pad_set(p: Vector2) -> void:
	var v := clampf((p.x - pad_origin) / PAD_RANGE, -1.0, 1.0)
	if absf(v) < 0.04:
		v = 0.0
	pad.knob = v
	pad.queue_redraw()
	steer_touch = Kart.steer_curve(v)


func _input(e: InputEvent) -> void:
	if not race_ui.visible or pausep.visible or result.visible:
		return
	if e is InputEventScreenTouch:
		var p: Vector2 = e.position
		if e.pressed:
			if pad.visible and pad.get_global_rect().grow(40).has_point(p) and pad_index == -1:
				pad_index = e.index
				pad_origin = p.x
				_pad_set(p)
			elif slot.get_global_rect().grow(24).has_point(p):
				main.player_use()
		elif e.index == pad_index:
			pad_index = -1
			steer_touch = 0.0
			pad.knob = 0.0
			pad.queue_redraw()
	elif e is InputEventScreenDrag and e.index == pad_index:
		_pad_set(e.position)
	elif e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT and not touch:
		if slot.get_global_rect().has_point(e.position):
			main.player_use()
