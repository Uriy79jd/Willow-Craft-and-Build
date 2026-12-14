// Skin that is under clothes: collapsed to nothing so it never pokes through and costs no fill.
shader_type spatial;
render_mode unshaded, cull_back, skip_vertex_transform;

void vertex() {
	VERTEX = vec3(0.0);
	POSITION = vec4(2.0, 2.0, 2.0, 1.0);
}

void fragment() {
	discard;
}
