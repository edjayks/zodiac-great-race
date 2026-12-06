extends CanvasLayer
## Performance monitor. Shown when the web URL has ?perf, or ZGR_PERF=1 is set.
## Draws FPS, frame time, draw calls and a frame-time graph in the top-left corner, and logs every
## slow frame to the browser console (or terminal) together with the game events that happened in
## the frames just before it. main.gd reports those events through mark().

const SLOW_MS := 34.0     # anything slower than ~30 fps counts as a hitch
const HISTORY := 240

var times := PackedFloat32Array()
var tags_now: Array = []
var tags_prev: Array = []
var slow := 0
var worst := 0.0
var clock := 0.0
var label: Label
var graph: Control


class Graph extends Control:
	var mon
	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, 0.55))
		var h := size.y
		var px_per_ms := h / 100.0                   # 100 ms = full height
		for ms: float in [16.7, 33.3]:
			var y := h - ms * px_per_ms
			draw_line(Vector2(0, y), Vector2(size.x, y), Color(1, 1, 1, 0.25), 1.0)
		var n: int = mon.times.size()
		var w := size.x / float(mon.HISTORY)
		for i in n:
			var ms: float = mon.times[i]
			var col := Color("62ad4c") if ms <= 20.0 else (Color("f6c344") if ms <= mon.SLOW_MS else Color("e0281f"))
			var bh := minf(ms * px_per_ms, h)
			draw_rect(Rect2(i * w, h - bh, maxf(w - 0.5, 0.5), bh), col)


func _ready() -> void:
	layer = 100
	process_priority = 1000          # run after the game so this frame's events are already marked
	label = Label.new()
	label.position = Vector2(8, 170)
	var ls := LabelSettings.new()
	ls.font_size = 14
	ls.outline_size = 4
	ls.outline_color = Color.BLACK
	label.label_settings = ls
	add_child(label)
	graph = Graph.new()
	graph.mon = self
	graph.position = Vector2(8, 194)
	graph.size = Vector2(240, 60)
	add_child(graph)
	print("[perf] monitor on. Slow frame = over %d ms." % int(SLOW_MS))


func mark(tag: String) -> void:
	tags_now.append(tag)


func _process(delta: float) -> void:
	var ms := delta * 1000.0
	clock += delta
	times.append(ms)
	if times.size() > HISTORY:
		times.remove_at(0)
	if ms > SLOW_MS and clock > 1.0:
		slow += 1
		worst = maxf(worst, ms)
		print("[perf] slow frame %.0f ms at %.1fs | events: %s | draws %d, prims %dk, objects %d" % [
			ms, clock, str(tags_prev + tags_now),
			Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
			Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1000,
			Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME)])
	tags_prev = tags_now
	tags_now = []
	label.text = "FPS %d  %.1f ms  slow %d (worst %.0f)  draws %d  prims %dk" % [
		Engine.get_frames_per_second(), ms, slow, worst,
		Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
		Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1000]
	graph.queue_redraw()


## Summary for scripted tests (read with JavaScript: the game prints it on request).
func summary() -> String:
	var s := times.duplicate()
	s.sort()
	var med: float = s[s.size() / 2] if s.size() > 0 else 0.0
	return "[perf] summary: fps %d, median %.1f ms, slow %d, worst %.0f ms" % [Engine.get_frames_per_second(), med, slow, worst]
