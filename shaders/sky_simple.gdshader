shader_type sky;
// The same sky as sky.gdshader for renderers without a quarter-resolution
// pass (the Compatibility renderer): clouds are worked out per pixel.

#include "res://shaders/sky_common.gdshaderinc"

void sky() {
	vec3 d = EYEDIR;
	vec3 sun_dir = LIGHT0_DIRECTION;
	vec3 sun_col = LIGHT0_COLOR * LIGHT0_ENERGY;
	{
		vec3 col = sky_color(d, sun_dir, sun_col);
		if (!AT_CUBEMAP_PASS) {
			vec4 c = clouds(d, sun_dir, sun_col);
			col = mix(col, c.rgb, c.a);
		}
		COLOR = col;
	}
}
