// Daytime sky for Zodiac Great Race: blue gradient, soft fair-weather clouds and a sun disc.
// The sun is drawn where the scene's DirectionalLight3D shines from (LIGHT0_DIRECTION), so the
// visible sun and the shadows always agree. Clouds are static (no TIME), so Godot renders the
// sky's lighting once instead of every frame.
shader_type sky;

group_uniforms Sky;
uniform vec3 zenith_color : source_color = vec3(0.13, 0.36, 0.78);
uniform vec3 horizon_color : source_color = vec3(0.62, 0.79, 0.96);
uniform vec3 ground_color : source_color = vec3(0.40, 0.36, 0.31);
uniform float gradient_curve : hint_range(0.2, 2.0) = 0.55;

group_uniforms Clouds;
uniform float cloud_cover : hint_range(0.0, 1.0) = 0.52;  // higher = fewer clouds
uniform float cloud_softness : hint_range(0.05, 0.6) = 0.22;
uniform float cloud_scale : hint_range(0.2, 6.0) = 1.7;
uniform float cloud_opacity : hint_range(0.0, 1.0) = 0.92;
uniform vec3 cloud_light : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 cloud_shade : source_color = vec3(0.74, 0.80, 0.90);

group_uniforms Sun;
uniform vec3 sun_color : source_color = vec3(1.0, 0.96, 0.84);
uniform float sun_disc_size : hint_range(0.99, 0.99999) = 0.9993; // cosine of the disc's radius
uniform float sun_disc_strength = 6.0;
uniform float sun_glow_strength = 0.45;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
			mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 5; i++) {
		v += a * noise(p);
		p = p * 2.03 + vec2(1.7, 9.2);
		a *= 0.5;
	}
	return v;
}

void sky() {
	vec3 d = normalize(EYEDIR);
	float h = d.y;
	vec3 col;
	if (h >= 0.0) {
		col = mix(horizon_color, zenith_color, pow(h, gradient_curve));
	} else {
		col = mix(horizon_color, ground_color, clamp(-h * 5.0, 0.0, 1.0));
	}
	// clouds: noise projected onto a flat layer overhead, fading out towards the horizon
	if (h > 0.01) {
		vec2 uv = d.xz / (h + 0.1) * cloud_scale;
		float n = fbm(uv);
		float cov = smoothstep(cloud_cover, cloud_cover + cloud_softness, n);
		float fade = smoothstep(0.01, 0.22, h);
		vec3 c = mix(cloud_shade, cloud_light, smoothstep(cloud_cover, cloud_cover + 0.35, fbm(uv + vec2(0.35, 0.2))));
		col = mix(col, c, cov * fade * cloud_opacity);
	}
	// sun: a bright disc plus a soft glow, exactly where the light comes from
	if (LIGHT0_ENABLED) {
		float s = dot(d, LIGHT0_DIRECTION);
		col += sun_color * smoothstep(sun_disc_size, sun_disc_size + 0.0002, s) * sun_disc_strength;
		col += sun_color * pow(max(s, 0.0), 48.0) * sun_glow_strength;
	}
	COLOR = col;
}
