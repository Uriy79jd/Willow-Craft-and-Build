shader_type spatial;
// A block of wood from a felled tree: our bark on the four sides and the cut
// end with its rings on the top and bottom, once per block.

uniform sampler2D bark_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D end_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 tint : source_color = vec4(1.0);

varying vec3 v_pos;

void vertex() {
	// The block's own space: a cell from y 0 to 1 and -0.5 to 0.5 across.
	v_pos = VERTEX;
}

void fragment() {
	// The flat face this pixel sits on (vertex normals are rounded at the
	// edges, so take it from the surface itself).
	vec3 a = abs(normalize(cross(dFdx(v_pos), dFdy(v_pos))));
	vec3 col;
	if (a.y >= a.x && a.y >= a.z) {
		col = texture(end_tex, v_pos.xz + 0.5).rgb;
	} else if (a.x >= a.z) {
		col = texture(bark_tex, vec2(v_pos.z + 0.5, 1.0 - v_pos.y)).rgb;
	} else {
		col = texture(bark_tex, vec2(v_pos.x + 0.5, 1.0 - v_pos.y)).rgb;
	}
	ALBEDO = col * tint.rgb * COLOR.rgb;
	ROUGHNESS = 0.9;
}
