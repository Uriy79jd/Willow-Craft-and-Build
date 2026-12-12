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
		float h = d.y;
		vec3 col = mix(horizon_color, top_color, pow(clamp(h, 0.0, 1.0), 0.6));
		// A thin bright band right on the horizon, like haze lit by the sun.
		col = mix(col, horizon_color * 1.08, exp(-abs(h) * 28.0) * 0.6);
		if (h < 0.0) {
			col = mix(horizon_color, ground_color, clamp(-h * 3.0, 0.0, 1.0));
		}
		float sun = max(dot(d, sun_dir), 0.0);
		// Glow: a wide warm wash and a tighter halo (the bloom picks it up).
		col += sun_col * (pow(sun, 6.0) * 0.12 + pow(sun, 60.0) * 0.35 + pow(sun, 600.0) * 0.8);
		// The sun: a round disc with a soft rim.
		float ang = acos(clamp(dot(d, sun_dir), -1.0, 1.0));
		col = mix(col, vec3(1.0, 0.97, 0.88) * 6.0, 1.0 - smoothstep(sun_size * 0.8, sun_size, ang));
		if (!AT_CUBEMAP_PASS) {
			vec4 c = QUARTER_RES_COLOR;
			col = mix(col, c.rgb, c.a);
		}
		COLOR = col;
	}
}
