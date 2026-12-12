shader_type spatial;
// Only for tools/bake_plant_sprites.gd: draws a plant model in its own colours,
// gently shaded, so its picture can be baked for the crossed plant sprites.
render_mode unshaded, cull_disabled;

varying vec3 v_col;
varying float v_shade;

void vertex() {
	v_col = vec3(UV2.x, UV2.y, UV.x);
	// Petals and blades facing the light a bit brighter; roots darker.
	v_shade = mix(0.82, 1.0, clamp(UV.y * 1.6, 0.0, 1.0)) * mix(0.9, 1.05, clamp(NORMAL.y * 0.5 + 0.5, 0.0, 1.0));
}

void fragment() {
	// The bake viewport stores colours as picked (sRGB), so no conversion.
	ALBEDO = v_col * v_shade;
}
