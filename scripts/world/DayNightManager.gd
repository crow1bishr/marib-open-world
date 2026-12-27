extends Node

@export var cycle_enabled: bool = true
@export var day_duration_seconds: float = 360.0  # 6 real minutes per full 24h cycle

# Normalized time [0.0 .. 1.0): 0.25 = 06:00, 0.50 = 12:00, 0.75 = 18:00, 0.0 = 00:00
var time_of_day: float = 0.40  # Start at sunny 09:36 AM

var _sun: DirectionalLight3D = null
var _sky_mat: ProceduralSkyMaterial = null
var _env: Environment = null
var _city_mat: StandardMaterial3D = null

func setup(sun: DirectionalLight3D, sky_mat: ProceduralSkyMaterial, env: Environment, city_mat: StandardMaterial3D) -> void:
	_sun = sun
	_sky_mat = sky_mat
	_env = env
	_city_mat = city_mat
	_apply_lighting()

func cycle_preset() -> String:
	# Quick cycle for testing: Morning -> Sunset -> Night -> Dawn
	if time_of_day < 0.55:
		time_of_day = 0.74  # 17:45 Golden Sunset
	elif time_of_day < 0.85:
		time_of_day = 0.92  # 22:00 Lit Night
	elif time_of_day < 0.98:
		time_of_day = 0.26  # 06:15 Dawn
	else:
		time_of_day = 0.40  # 09:36 Morning
	_apply_lighting()
	return get_time_label_ar()

func get_time_label_ar() -> String:
	var total_mins: int = int(round(time_of_day * 1440.0)) % 1440
	var hh: int = total_mins / 60
	var mm: int = total_mins % 60
	var phase: String = "ليل"
	if hh >= 5 and hh < 7:
		phase = "فجر"
	elif hh >= 7 and hh < 16:
		phase = "نهار"
	elif hh >= 16 and hh < 19:
		phase = "غروب"
	return "%02d:%02d (%s)" % [hh, mm, phase]

func _process(delta: float) -> void:
	if not cycle_enabled or _sun == null:
		return
	time_of_day = fmod(time_of_day + delta / maxf(10.0, day_duration_seconds), 1.0)
	_apply_lighting()

func _apply_lighting() -> void:
	if _sun == null or _env == null or _sky_mat == null:
		return
	var sun_angle_deg: float = (time_of_day - 0.25) * 360.0
	var sun_rad: float = deg_to_rad(sun_angle_deg)
	var elevation: float = sin(sun_rad)  # >0 day, <0 night

	if elevation >= -0.05:
		# Sun lighting
		_sun.rotation_degrees = Vector3(-clampf(sun_angle_deg, 8.0, 172.0), 32.0, 0.0)
		var day_factor: float = clampf((elevation + 0.05) / 0.45, 0.0, 1.0)
		var noon_factor: float = clampf(elevation, 0.0, 1.0)
		_sun.light_energy = lerpf(0.25, 1.35, day_factor)
		_sun.light_color = Color(1.0, 0.62, 0.38).lerp(Color(1.0, 0.96, 0.88), noon_factor)
		_sun.shadow_enabled = day_factor > 0.12

		var sky_top: Color = Color(0.18, 0.22, 0.36).lerp(Color(0.25, 0.54, 0.86), noon_factor)
		var sky_hor: Color = Color(0.92, 0.56, 0.36).lerp(Color(0.88, 0.79, 0.64), noon_factor)
		_sky_mat.sky_top_color = sky_top
		_sky_mat.sky_horizon_color = sky_hor
		_sky_mat.ground_horizon_color = sky_hor * 0.92
		_env.fog_light_color = sky_hor * 0.96
		_env.ambient_light_energy = lerpf(0.45, 1.0, day_factor)
	else:
		# Night moonlight
		_sun.rotation_degrees = Vector3(-48.0, -40.0, 0.0)
		_sun.light_energy = 0.28
		_sun.light_color = Color(0.55, 0.68, 0.92)
		_sun.shadow_enabled = false
		_sky_mat.sky_top_color = Color(0.03, 0.05, 0.11)
		_sky_mat.sky_horizon_color = Color(0.09, 0.11, 0.18)
		_sky_mat.ground_horizon_color = Color(0.07, 0.07, 0.10)
		_env.fog_light_color = Color(0.08, 0.09, 0.14)
		_env.ambient_light_energy = 0.38

	if _city_mat != null:
		var night_glow: float = clampf((-elevation + 0.08) / 0.25, 0.0, 1.0)
		_city_mat.emission_energy_multiplier = night_glow * 1.45
