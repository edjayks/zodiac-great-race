class_name KartTheme
extends Resource
## One kart look the player can choose in the menu. Each theme has a folder in
## assets/karts/<id>/ holding this resource (<id>.tres) and its scene (kart_<id>.tscn),
## which wraps the Blender model assets/karts/models/kart_<id>.glb. Themes are cosmetic only.

@export var id := ""
@export var display_name := ""
@export var chinese := ""
@export_multiline var description := ""
@export var scene: PackedScene
