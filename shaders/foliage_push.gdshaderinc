// Shared by grass and bushes: they lean away from the player as you walk
// through, then spring back and settle. player_pos is where you stand now;
// the three trail points are where you were a moment ago (w = when), and
// make the plants wobble back into place after you pass.
global uniform vec3 player_pos;
global uniform vec4 foliage_trail_1;
global uniform vec4 foliage_trail_2;
global uniform vec4 foliage_trail_3;
global uniform float foliage_clock;

vec2 foliage_push_from(vec3 p, vec3 at, float reach) {
	vec2 d = at.xz - p.xz;
	float dist = length(d);
	// Only plants around your legs and body, not a tree crown overhead.
	float band = step(p.y - 0.7, at.y) * step(at.y, p.y + 1.9);
	float f = (1.0 - smoothstep(0.2, reach, dist)) * band;
	return (dist > 0.001 ? d / dist : vec2(0.0, 1.0)) * f;
}

vec2 foliage_trail(vec4 t, vec3 at, float reach) {
	float age = foliage_clock - t.w;
	if (age < 0.0 || age > 2.5) {
		return vec2(0.0);
	}
	return foliage_push_from(t.xyz, at, reach) * exp(-age * 2.6) * cos(age * 9.0);
}

// How far (0..1, as a direction) the plant at `at` is pushed right now.
vec2 foliage_push(vec3 at, float reach) {
	vec2 p = foliage_push_from(player_pos, at, reach);
	p += foliage_trail(foliage_trail_1, at, reach) * 0.8;
	p += foliage_trail(foliage_trail_2, at, reach) * 0.55;
	p += foliage_trail(foliage_trail_3, at, reach) * 0.35;
	float l = length(p);
	return l > 1.0 ? p / l : p;
}
