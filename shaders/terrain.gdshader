shader_type spatial;
render_mode specular_toon, cull_back;
// Ground blocks, Minecraft-style but a little more realistic: every block
// shows its own textured faces, a soft line where blocks meet, and grass
// blocks get a ragged grass edge down their sides.
// The mesh gives: UV.x = block id, UV.y = moisture, COLOR.r = corner shade.

uniform sampler2D grass_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D dirt_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D dirt_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D sand_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D sand_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_n : hint_normal, filter_linear_mipmap, repeat_enable;
// Speckle mask for ore; each ore tints it its own colour.
uniform sampler2D ore_mask : filter_linear_mipmap, repeat_enable;
// Blocks per texture repeat (2 = each texture covers 2 x 2 blocks).
uniform float tile_size = 1.0;
// Dry meadows lean golden, wet ones lean deep green.
uniform vec3 dry_tint : source_color = vec3(1.08, 1.03, 0.78);
uniform vec3 lush_tint : source_color = vec3(0.8, 0.96, 0.86);
uniform vec3 coal_color : source_color = vec3(0.1, 0.1, 0.11);
uniform vec3 copper_color : source_color = vec3(0.86, 0.5, 0.3);
uniform vec3 iron_color : source_color = vec3(0.88, 0.7, 0.58);
uniform vec3 gold_color : source_color = vec3(1.0, 0.82, 0.28);
// Deep stone turns cooler and darker.
uniform vec3 deep_tint : source_color = vec3(0.6, 0.63, 0.72);

varying vec3 world_pos;
varying vec3 local_normal;

// Block ids (TerrainGenerator.Block).
const int GRASS = 1;
const int DIRT = 2;
const int STONE = 3;
const int SAND = 4;
const int BEDROCK = 5;
const int COAL = 6;
const int COPPER = 7;
const int IRON = 8;
const int GOLD = 9;
const int SNOW = 10;
const int GRASS_GRAZED = 11; // nibbled by animals: bald patches
const int GRASS_BALD = 12;   // mostly bare, a few tufts left

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	local_normal = NORMAL;
}

void fragment() {
	int id = int(UV.x + 0.5);
	vec3 an = abs(local_normal);
	bool top = local_normal.y > 0.5;
	bool bottom = local_normal.y < -0.5;
	vec2 face = an.y > 0.5 ? world_pos.xz : (an.x > 0.5 ? world_pos.zy : world_pos.xy);
	vec2 uv = face / tile_size;
	vec2 inside = fract(face); // where in this block's face we are, 0..1
	// Step a hair inward so the cell is this block, not the one in front.
	vec3 cell = floor(world_pos - local_normal * 0.01);
	float wobble = fract(sin(dot(cell.xz, vec2(12.9898, 78.233)) + cell.y * 3.1) * 43758.5);

	// On top, grass spreads over 3 x 3 blocks so the pattern doesn't repeat per block.
	vec2 grass_uv = top ? world_pos.xz / 3.0 : uv;
	vec3 grass = texture(grass_tex, grass_uv).rgb * mix(dry_tint, lush_tint, UV.y);
	grass *= 0.88 + texture(grass_tex, world_pos.xz * 0.035).g * 0.25;
	vec3 col;
	vec3 nrm;
	float rough = 0.95;
	float spec = 0.25;

	bool grassy = id == GRASS || id == GRASS_GRAZED || id == GRASS_BALD;
	if (grassy || id == SNOW) {
		vec3 cover = grassy ? grass : vec3(0.94, 0.96, 1.0) * (0.92 + 0.08 * texture(sand_tex, uv).r);
		vec3 cover_n = grassy ? texture(grass_n, grass_uv).rgb : vec3(0.5, 0.5, 1.0);
		// Nibbled grass: soft-edged bare patches where the soil shows through.
		float bare = 0.0;
		if (id == GRASS_GRAZED || id == GRASS_BALD) {
			float n = texture(ore_mask, world_pos.xz * 0.45 + wobble).r * 0.7 + texture(ore_mask, world_pos.xz * 1.3).r * 0.3;
			float cut = id == GRASS_GRAZED ? 0.56 : 0.3;
			bare = smoothstep(cut - 0.06, cut + 0.06, n);
		}
		if (top) {
			col = mix(cover, texture(dirt_tex, uv).rgb * 0.95, bare);
			nrm = mix(cover_n, texture(dirt_n, uv).rgb, bare);
		} else {
			col = texture(dirt_tex, uv).rgb;
			nrm = texture(dirt_n, uv).rgb;
			if (!bottom) {
				// A ragged lip of grass (or snow) hanging over the side.
				float x = face.x;
				float edge = 0.8 - 0.07 * sin(x * 21.0 + cell.y) - 0.05 * sin(x * 47.0 + 1.3) - 0.04 * wobble;
				float lip = smoothstep(edge - 0.02, edge + 0.02, inside.y);
				col = mix(col, cover * 0.92, lip * (1.0 - bare * 0.8));
				nrm = mix(nrm, cover_n, lip);
			}
		}
	} else if (id == DIRT) {
		col = texture(dirt_tex, uv).rgb;
		nrm = texture(dirt_n, uv).rgb;
	} else if (id == SAND) {
		vec2 sand_uv = top ? world_pos.xz / 3.0 : uv;
		col = texture(sand_tex, sand_uv).rgb;
		nrm = texture(sand_n, sand_uv).rgb;
	} else {
		vec3 rock = texture(rock_tex, uv).rgb;
		rock *= mix(vec3(1.0), deep_tint, smoothstep(-30.0, -160.0, world_pos.y));
		nrm = texture(rock_n, uv).rgb;
		if (id == BEDROCK) {
			float mottle = texture(ore_mask, uv * 1.7).r;
			rock = rock * 0.35 + vec3(0.06) * mottle;
		} else if (id >= COAL && id <= GOLD) {
			// Chunky ore specks.
			float speck = smoothstep(0.35, 0.6, texture(ore_mask, uv * 1.6 + wobble).r);
			vec3 ore = id == COAL ? coal_color : (id == COPPER ? copper_color : (id == IRON ? iron_color : gold_color));
			rock = mix(rock, ore, speck);
			if (id != COAL) {
				rough = mix(0.95, 0.4, speck);
				spec = mix(0.25, 0.75, speck);
			}
		}
		col = rock;
	}

	// No lines drawn between blocks, like Minecraft: blocks read as blocks from
	// their edges and the soft corner shade where they meet. Stone and dirt
	// still vary a touch block to block; grass, snow and sand tops stay even.
	bool smooth_top = top && (grassy || id == SNOW || id == SAND);
	if (!smooth_top) {
		col *= 0.97 + wobble * 0.06;
	}

	ALBEDO = col * COLOR.r;
	ROUGHNESS = rough;
	SPECULAR = spec;
	NORMAL_MAP = nrm;
	NORMAL_MAP_DEPTH = 0.7;
}
