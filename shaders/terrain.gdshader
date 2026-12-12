shader_type spatial;
render_mode specular_toon, cull_back;

// Ground textures, tiled every `tile_size` metres in world space.
uniform sampler2D grass_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D dirt_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D dirt_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D sand_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D sand_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_n : hint_normal, filter_linear_mipmap, repeat_enable;
// Speckle mask for ore veins; each ore tints it its own colour.
uniform sampler2D ore_mask : filter_linear_mipmap, repeat_enable;
uniform float tile_size = 4.0;
// Dry meadows lean golden, wet ones lean deep green.
uniform vec3 dry_tint : source_color = vec3(1.08, 1.03, 0.78);
uniform vec3 lush_tint : source_color = vec3(0.8, 0.96, 0.86);
// Coal, copper, iron and gold.
uniform vec3 coal_color : source_color = vec3(0.1, 0.1, 0.11);
uniform vec3 copper_color : source_color = vec3(0.86, 0.5, 0.3);
uniform vec3 iron_color : source_color = vec3(0.88, 0.7, 0.58);
uniform vec3 gold_color : source_color = vec3(1.0, 0.82, 0.28);
// Deep stone turns cooler and darker.
uniform vec3 deep_tint : source_color = vec3(0.6, 0.63, 0.72);

varying vec3 world_pos;
varying vec3 world_normal;
varying vec4 ore;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	ore = CUSTOM0;
}

// Projects a texture from three sides so walls and tunnels don't look stretched.
// (One helper per sampler kind: shaders want matching sampler settings.)
vec4 tri(sampler2D tex, vec3 bw) {
	return texture(tex, world_pos.zy / tile_size) * bw.x
		+ texture(tex, world_pos.xz / tile_size) * bw.y
		+ texture(tex, world_pos.xy / tile_size) * bw.z;
}

vec3 tri_n(sampler2D tex, vec3 bw) {
	return texture(tex, world_pos.zy / tile_size).rgb * bw.x
		+ texture(tex, world_pos.xz / tile_size).rgb * bw.y
		+ texture(tex, world_pos.xy / tile_size).rgb * bw.z;
}

float tri_m(sampler2D tex, vec3 bw) {
	return texture(tex, world_pos.zy / tile_size).r * bw.x
		+ texture(tex, world_pos.xz / tile_size).r * bw.y
		+ texture(tex, world_pos.xy / tile_size).r * bw.z;
}

void fragment() {
	// Weights come from the mesh: UV.x = dirt, UV.y = moisture, UV2.x = sand,
	// UV2.y = rock, COLOR.r = snow, COLOR.g = deep stone, CUSTOM0 = ore.
	vec2 uv = world_pos.xz / tile_size;
	vec3 bw = pow(abs(world_normal), vec3(4.0));
	bw /= (bw.x + bw.y + bw.z);
	float macro = texture(grass_tex, uv * 0.07).g;

	vec3 grass = texture(grass_tex, uv).rgb * mix(dry_tint, lush_tint, UV.y);
	grass *= 0.86 + macro * 0.3;
	vec3 col = grass;
	vec3 nrm = texture(grass_n, uv).rgb;

	if (UV.x > 0.01) {
		col = mix(col, tri(dirt_tex, bw).rgb, UV.x);
		nrm = mix(nrm, tri_n(dirt_n, bw), UV.x);
	}
	if (UV2.x > 0.01) {
		col = mix(col, texture(sand_tex, uv).rgb, UV2.x);
		nrm = mix(nrm, texture(sand_n, uv).rgb, UV2.x);
	}
	if (UV2.y > 0.01) {
		vec3 rock = tri(rock_tex, bw).rgb * mix(vec3(1.0), deep_tint, COLOR.g);
		float speck = tri_m(ore_mask, bw);
		rock = mix(rock, coal_color, speck * ore.x);
		rock = mix(rock, copper_color, speck * ore.y);
		rock = mix(rock, iron_color, speck * ore.z);
		rock = mix(rock, gold_color, speck * ore.w);
		col = mix(col, rock, UV2.y);
		nrm = mix(nrm, tri_n(rock_n, bw), UV2.y);
	}

	// Snow (vertex colour red) settles on high peaks, with a little sparkle.
	vec3 snow = vec3(0.94, 0.96, 1.0) * (0.9 + 0.1 * texture(sand_tex, uv * 0.5).r);
	col = mix(col, snow, COLOR.r);
	nrm = mix(nrm, vec3(0.5, 0.5, 1.0), COLOR.r * 0.6);

	ALBEDO = col;
	float shine = max(max(ore.y, ore.z), ore.w) * UV2.y;
	ROUGHNESS = mix(0.95, 0.45, shine);
	SPECULAR = mix(0.25, 0.7, shine);
	NORMAL_MAP = nrm;
	NORMAL_MAP_DEPTH = 0.7;
}
