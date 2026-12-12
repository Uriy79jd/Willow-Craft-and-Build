shader_type spatial;
// Building blocks with real depth: brick grout, plank gaps, tile joints and
// the cracks between cobbles sit *into* the surface. Parallax occlusion
// mapping walks the height map along the view ray, so the joints stay sunken
// and bricks hide the grout behind them at low angles, like real masonry.
// The texture is laid on each face from world space (same look as before),
// and the effect fades out with distance to keep phones fast.

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D height_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec4 tint : source_color = vec4(1.0);
uniform float uv_scale = 1.0;
// How deep the deepest joint goes, in metres.
uniform float depth = 0.03;
uniform float normal_strength = 0.8;
uniform float roughness_value = 0.85;
// How much the bottom of a joint darkens (it gets less light).
uniform float cavity = 0.35;
uniform float fade_start = 7.0;
uniform float fade_end = 16.0;

varying vec3 v_wpos;
varying vec3 v_wnrm;

void vertex() {
	v_wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

float sink(vec2 uv) {
	return 1.0 - texture(height_tex, uv).r;
}

void fragment() {
	vec3 n = normalize(v_wnrm);
	vec3 a = abs(n);
	vec3 face; vec3 t; vec3 b; vec2 uv;
	// Pick the face the surface points along; v runs down walls so rows of
	// bricks lie flat.
	if (a.y >= a.x && a.y >= a.z) {
		float s = sign(n.y);
		face = vec3(0.0, s, 0.0);
		uv = vec2(v_wpos.x, v_wpos.z * s);
		t = vec3(1.0, 0.0, 0.0);
		b = vec3(0.0, 0.0, s);
	} else if (a.x >= a.z) {
		float s = sign(n.x);
		face = vec3(s, 0.0, 0.0);
		uv = vec2(-v_wpos.z * s, -v_wpos.y);
		t = vec3(0.0, 0.0, -s);
		b = vec3(0.0, -1.0, 0.0);
	} else {
		float s = sign(n.z);
		face = vec3(0.0, 0.0, s);
		uv = vec2(v_wpos.x * s, -v_wpos.y);
		t = vec3(s, 0.0, 0.0);
		b = vec3(0.0, -1.0, 0.0);
	}
	uv *= uv_scale;

	vec3 to_eye = CAMERA_POSITION_WORLD - v_wpos;
	float dist = length(to_eye);
	vec3 v = to_eye / dist;
	float fade = 1.0 - smoothstep(fade_start, fade_end, dist);
	if (fade > 0.001) {
		vec3 vt = vec3(dot(v, t), dot(v, b), max(dot(v, face), 0.08));
		// More steps when looking along the surface, where depth shows most.
		float steps = mix(16.0, 6.0, vt.z);
		vec2 shift = vt.xy / vt.z * depth * uv_scale * fade;
		vec2 step_uv = shift / steps;
		float step_d = 1.0 / steps;
		float layer = 0.0;
		vec2 cur = uv;
		float d = sink(cur);
		for (int i = 0; i < 16; i++) {
			if (layer >= d || float(i) >= steps) {
				break;
			}
			cur -= step_uv;
			layer += step_d;
			d = sink(cur);
		}
		// Settle between the last two steps for a smooth edge.
		vec2 prev = cur + step_uv;
		float after = d - layer;
		float before = sink(prev) - layer + step_d;
		float w = after / (after - before + 1e-5);
		uv = mix(cur, prev, clamp(w, 0.0, 1.0));
	}

	vec3 col = texture(albedo_tex, uv).rgb * tint.rgb * COLOR.rgb;
	float hole = sink(uv);
	col *= 1.0 - cavity * smoothstep(0.35, 1.0, hole);
	ALBEDO = col;
	ROUGHNESS = roughness_value;
	AO = 1.0 - 0.6 * smoothstep(0.3, 1.0, hole);
	AO_LIGHT_AFFECT = 0.25;

	vec3 nm = texture(normal_tex, uv).xyz * 2.0 - 1.0;
	nm.xy *= normal_strength;
	vec3 wn = normalize(t * nm.x - b * nm.y + face * nm.z);
	// Keep curved edges of the soft boxes shaded by their real shape.
	wn = normalize(wn + (n - face));
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
}
