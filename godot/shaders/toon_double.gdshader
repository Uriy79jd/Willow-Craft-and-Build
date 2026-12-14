// Same as toon.gdshader, drawn on both sides (clothes, the hat brim).
// Drawn shading for characters: the texture colour, and one hard-edged shadow tone where the
// surface turns away from the light. Matches the Blender preview (blender_kit.toonify).
shader_type spatial;
render_mode diffuse_toon, specular_disabled, cull_disabled;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic;
uniform vec4 tint : source_color = vec4(1.0);
uniform bool use_tex = true;
uniform vec3 shadow_tone : source_color = vec3(0.76, 0.62, 0.64);
uniform float cut = 0.12;          // where the shadow edge falls
uniform float edge = 0.035;        // how soft the edge is (small = inked look)
uniform float alpha_cut = 0.0;     // > 0 for hair cards
uniform float lit_level = 0.62;    // brightness of the lit side (an average N.L)

void fragment() {
	vec4 c = use_tex ? texture(albedo_tex, UV) * tint : tint;
	ALBEDO = c.rgb;
	if (alpha_cut > 0.0) {
		ALPHA = c.a;
		ALPHA_SCISSOR_THRESHOLD = alpha_cut;
	}
}

void light() {
	float nl = dot(NORMAL, LIGHT);
	float band = smoothstep(cut - edge, cut + edge, nl) * smoothstep(0.35, 0.55, ATTENUATION);
	vec3 shade = mix(shadow_tone, vec3(1.0), band);
	DIFFUSE_LIGHT += LIGHT_COLOR * shade * lit_level / PI * (LIGHT_IS_DIRECTIONAL ? 1.0 : ATTENUATION);
}
