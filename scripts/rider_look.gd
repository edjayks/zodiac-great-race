class_name RiderLook
extends Node3D
## Gives a Blender rider its textures: on load, surfaces whose material is named "Fur" get a
## fur texture tinted by the model's vertex colours, and "Silk", "SilkDark" and "Cape" get the
## silk brocade. Both are mapped with triplanar UVs, so the models need no UV unwrapping.
## Textures are made by art/tools/generate_textures.py. Materials are shared by every rider.

const FUR_ALBEDO := preload("res://assets/characters/textures/fur_albedo.png")
const FUR_NORMAL := preload("res://assets/characters/textures/fur_normal.png")
const SILK_ALBEDO := preload("res://assets/characters/textures/silk_albedo.png")
const SILK_NORMAL := preload("res://assets/characters/textures/silk_normal.png")
const TILES_PER_METRE := 4.0

static var _cache := {}


func _ready() -> void:
	_apply(self)


func _apply(n: Node) -> void:
	for c in n.get_children():
		if c is MeshInstance3D and c.mesh:
			for i in c.mesh.get_surface_count():
				var m: Material = c.mesh.surface_get_material(i)
				if m:
					var look := look_for(m.resource_name, m)
					if look:
						c.set_surface_override_material(i, look)
		_apply(c)


static func look_for(material_name: String, base: Material = null) -> Material:
	var key := material_name
	if material_name in ["Satin", "Hat"] and base is BaseMaterial3D:
		key += (base as BaseMaterial3D).albedo_color.to_html()
	if _cache.has(key):
		return _cache[key]
	var m: StandardMaterial3D = null
	match material_name:
		"Satin", "Hat":   # the plain jackets and caps: their own colour with the silk weave's bumps
			m = _triplanar(null, SILK_NORMAL, 0.38, 0.35)
			if base is BaseMaterial3D:
				m.albedo_color = (base as BaseMaterial3D).albedo_color
		"Fur":
			m = _triplanar(FUR_ALBEDO, FUR_NORMAL, 0.9, 0.6)
			m.vertex_color_use_as_albedo = true
			m.rim_enabled = true
			m.rim = 0.2
			m.rim_tint = 0.8
		"Silk":
			m = _triplanar(SILK_ALBEDO, SILK_NORMAL, 0.4, 0.5)
		"SilkDark":
			m = _triplanar(SILK_ALBEDO, SILK_NORMAL, 0.45, 0.5)
			m.albedo_color = Color(0.62, 0.62, 0.62)
		"Cape":
			m = _triplanar(SILK_ALBEDO, SILK_NORMAL, 0.45, 0.5)
			m.albedo_color = Color(0.9, 0.9, 0.9)
			m.cull_mode = BaseMaterial3D.CULL_DISABLED
	if m:
		m.resource_name = material_name
	_cache[key] = m
	return m


static func _triplanar(albedo: Texture2D, normal: Texture2D, rough: float, normal_scale: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_texture = albedo
	m.normal_enabled = true
	m.normal_texture = normal
	m.normal_scale = normal_scale
	m.roughness = rough
	m.uv1_triplanar = true
	m.uv1_triplanar_sharpness = 4.0
	m.uv1_scale = Vector3.ONE * TILES_PER_METRE
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	return m
