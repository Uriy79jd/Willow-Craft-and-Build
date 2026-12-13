class_name DayCycle
extends Node
## Day and night, Minecraft's way: a whole day is 24000 ticks, 20 a second, so
## 20 minutes from one sunrise to the next (10 of day, a long golden evening,
## 7 of night, then dawn). Tick 0 is sunrise, 6000 noon, 12000 sunset and
## 18000 midnight. The sun and the moon cross the sky opposite each other,
## the light warms at dawn and dusk and turns a soft moonlit blue at night,
## stars come out, and the sky, haze and clouds follow along.

const DAY := 24000.0
const TICKS_PER_SECOND := 20.0
## When a bed lets you sleep (Minecraft's numbers), and when monsters burn.
const SLEEP_FROM := 12542.0
const SLEEP_TO := 23460.0

## Day sky: our own soft blues. Dusk: warm peach and rose. Night: deep navy.
const DAY_TOP := Color(0.22, 0.45, 0.86)
const DAY_HORIZON := Color(0.66, 0.82, 0.97)
const DUSK_TOP := Color(0.3, 0.36, 0.66)
const DUSK_HORIZON := Color(1.0, 0.66, 0.46)
const NIGHT_TOP := Color(0.025, 0.04, 0.11)
const NIGHT_HORIZON := Color(0.07, 0.1, 0.2)
const DAY_FOG := Color(0.68, 0.82, 0.97)
const NIGHT_FOG := Color(0.05, 0.07, 0.14)
const SUN_COLOR := Color(1, 0.93, 0.8)
const LOW_SUN_COLOR := Color(1.0, 0.72, 0.5)
const MOON_COLOR := Color(0.62, 0.72, 1.0)
const SUN_ENERGY := 1.35
const MOON_ENERGY := 0.22
const DAY_AMBIENT := 0.55
const NIGHT_AMBIENT := 0.14
## The sun's path leans this far from straight overhead, so noon shadows
## still fall a little to one side.
const TILT := 0.42

var time := 1000.0          # ticks into the day (0..24000)
var day := 0                # whole days gone by
var paused := false
var sun: DirectionalLight3D
var env: Environment
var sky: ShaderMaterial
## Returns true while the camera is under water (the water haze wins then).
var underwater: Callable = func() -> bool: return false

var _sky_wait := 0.0
var _last_sky_time := -99999.0


func setup(sun_light: DirectionalLight3D, environment: Environment) -> void:
	sun = sun_light
	env = environment
	if env != null and env.sky != null:
		sky = env.sky.sky_material as ShaderMaterial
	apply(true)


## Game time, like everything else that ticks (so a slow frame never makes
## the day run ahead of the world).
func _physics_process(delta: float) -> void:
	if paused:
		return
	advance(delta * TICKS_PER_SECOND)


func _process(_delta: float) -> void:
	apply()


func advance(ticks: float) -> void:
	time += ticks
	while time >= DAY:
		time -= DAY
		day += 1


## Skips ahead to a given time of day (the next morning after sleeping).
func set_time(ticks: float) -> void:
	if ticks < time:
		day += 1
	time = fposmod(ticks, DAY)
	apply(true)


func can_sleep() -> bool:
	return time >= SLEEP_FROM and time <= SLEEP_TO


## The sun's angle around the sky: 0 at sunrise, PI/2 at noon.
func sun_angle() -> float:
	return time / DAY * TAU


## Which way the sun is (pointing at it from the ground).
func sun_direction() -> Vector3:
	var a := sun_angle()
	return Vector3(cos(a), sin(a) * cos(TILT), sin(a) * sin(TILT)).normalized()


## 1 in full day, 0 in full night, in between at dawn and dusk.
func daylight() -> float:
	var h := sun_direction().y
	return smoothstep(-0.18, 0.22, h)


## Strong when the sun is low (dawn and dusk).
func dusk() -> float:
	var h := sun_direction().y
	return exp(-h * h * 28.0) * smoothstep(-0.35, -0.05, h)


## Daylight bright enough to burn monsters (Minecraft: the sun up, not dusk).
func is_bright_day() -> bool:
	return time < 12300.0 or time > 23700.0


func apply(force := false) -> void:
	var light := daylight()
	var glow := dusk()
	var sd := sun_direction()
	var sun_up := sd.y > -0.04
	if sun != null:
		# One light does both: the sun by day, the moon by night.
		var toward := sd if sun_up else -sd
		# Never quite flat along the ground, so shadows don't stretch forever.
		if toward.y < 0.12:
			toward.y = 0.12
			toward = toward.normalized()
		sun.global_basis = Basis.looking_at(-toward, Vector3.UP if absf(toward.y) < 0.99 else Vector3.BACK)
		if sun_up:
			sun.light_color = SUN_COLOR.lerp(LOW_SUN_COLOR, clampf(glow * 1.2, 0.0, 1.0))
			sun.light_energy = SUN_ENERGY * smoothstep(-0.04, 0.2, sd.y)
		else:
			sun.light_color = MOON_COLOR
			sun.light_energy = MOON_ENERGY * smoothstep(0.04, 0.25, -sd.y)
	if env == null:
		return
	env.ambient_light_energy = lerpf(NIGHT_AMBIENT, DAY_AMBIENT, light)
	env.ambient_light_color = Color(0.45, 0.52, 0.8).lerp(Color(0.72, 0.82, 1.0), light)
	var horizon := NIGHT_HORIZON.lerp(DAY_HORIZON, light).lerp(DUSK_HORIZON, glow * 0.85)
	if not underwater.call():
		env.fog_light_color = NIGHT_FOG.lerp(DAY_FOG, light).lerp(DUSK_HORIZON, glow * 0.5)
	env.glow_intensity = lerpf(0.06, 0.15, light)
	# The sky is only redrawn every second or so (and at once after a jump in
	# time), so the phone doesn't repaint it every frame.
	if sky == null:
		return
	if not force and absf(time - _last_sky_time) < TICKS_PER_SECOND * 1.0:
		return
	_last_sky_time = time
	var top := NIGHT_TOP.lerp(DAY_TOP, light).lerp(DUSK_TOP, glow * 0.5)
	sky.set_shader_parameter("top_color", top)
	sky.set_shader_parameter("horizon_color", horizon)
	sky.set_shader_parameter("ground_color", Color(0.04, 0.05, 0.09).lerp(Color(0.5, 0.6, 0.66), light))
	sky.set_shader_parameter("cloud_lit", Color(0.2, 0.23, 0.33).lerp(Color(1, 1, 1), light).lerp(Color(1.0, 0.8, 0.7), glow * 0.6))
	sky.set_shader_parameter("cloud_dark", Color(0.07, 0.08, 0.13).lerp(Color(0.56, 0.64, 0.78), light).lerp(Color(0.62, 0.48, 0.55), glow * 0.5))
	sky.set_shader_parameter("sun_vec", sd)
	sky.set_shader_parameter("night", 1.0 - light)


func save_state() -> Dictionary:
	return { "time": time, "day": day }


func restore_state(data: Dictionary) -> void:
	time = float(data.get("time", 1000.0))
	day = int(data.get("day", 0))
	apply(true)
