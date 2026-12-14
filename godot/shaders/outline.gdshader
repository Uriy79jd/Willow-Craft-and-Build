// Inverted-hull ink line, drawn as a second pass behind the painted surface.
shader_type spatial;
render_mode unshaded, cull_front, depth_draw_opaque, skip_vertex_transform;

uniform vec4 ink_color : source_color = vec4(0.16, 0.09, 0.07, 1.0);
uniform float width = 0.0035;      // metres at arm's length
uniform float max_width = 0.012;   // so far-away lines don't get chunky
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap;
uniform float alpha_cut = 0.0;     // > 0: follow the cut-out edge of clothes

void vertex() {
	vec4 view_pos = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	vec3 view_n = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float w = min(width * max(1.0, -view_pos.z * 0.35), max_width);
	view_pos.xyz += view_n * w;
	VERTEX = view_pos.xyz;
	NORMAL = view_n;
}

void fragment() {
	ALBEDO = ink_color.rgb;
	if (alpha_cut > 0.0) {
		ALPHA = texture(albedo_tex, UV).a;
		ALPHA_SCISSOR_THRESHOLD = alpha_cut;
	}
}
