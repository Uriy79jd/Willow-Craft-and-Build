shader_type sky;
render_mode use_quarter_res_pass;
// Our own bright sky: deep blue overhead fading to a pale blue haze at the
// horizon, a round sun with a warm glow, and soft puffy clouds with real
// thickness: flat-bottomed, bright on top, shaded underneath, lit through
// their edges by the sun. The clouds are worked out at quarter resolution
// (they are soft, so it doesn't show) to keep the phone cool. No TIME here,
// so the sky lighting isn't redrawn every frame.

#include "res://shaders/sky_common.gdshaderinc"

void sky() {
	vec3 d = EYEDIR;
	vec3 sun_dir = LIGHT0_DIRECTION;
	vec3 sun_col = LIGHT0_COLOR * LIGHT0_ENERGY;
	if (AT_QUARTER_RES_PASS) {
		vec4 c = clouds(d, sun_dir, sun_col);
		COLOR = c.rgb;
		ALPHA = c.a;
	} else {
		vec3 col = sky_color(d, sun_dir, sun_col);
		if (!AT_CUBEMAP_PASS) {
			vec4 c = QUARTER_RES_COLOR;
			col = mix(col, c.rgb, c.a);
		}
		COLOR = col;
	}
}
