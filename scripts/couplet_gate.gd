extends Node3D
## Red archway over the track that shows one spring couplet (新年对联).
## The text is set at runtime by main.gd from assets/text/couplets.json.
## Built for a road half-width of 10 m (posts at ±12.2 m).

## Height (metres) that the vertical lines of text may fill on the side boards.
const TEXT_HEIGHT := 5.0

@onready var upper: Label3D = $UpperText     # 上联, on the right as you drive towards the gate
@onready var lower: Label3D = $LowerText     # 下联, on the left
@onready var banner: Label3D = $BannerText   # 横批, across the top


func set_couplet(c: Dictionary) -> void:
	_vertical(upper, c["upper"])
	_vertical(lower, c["lower"])
	banner.text = c["banner"]


func _vertical(l: Label3D, t: String) -> void:
	var chars := PackedStringArray()
	for ch in t:
		chars.append(ch)
	l.text = "\n".join(chars)
	l.pixel_size = minf(0.0062, TEXT_HEIGHT / (t.length() * l.font_size * 1.0))
