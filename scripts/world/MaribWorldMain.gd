extends Node3D

const DayNightScript := preload("res://scripts/world/DayNightManager.gd")
const ChunkStreamerScript := preload("res://scripts/world/ChunkStreamer.gd")
const DesertPropsScript := preload("res://scripts/world/DesertProps.gd")
const PlayerScript := preload("res://scripts/player/PlayerController.gd")
const ExplorerHudScript := preload("res://scripts/ui/ExplorerHUD.gd")

var _manifest: Dictionary = {}
var _landmarks: Array = []
var _landmark_idx: int = 0
var _current_lm_name: String = "وسط مدينة مأرب"
var _safe_spawn: Vector3 = Vector3(0.0, 0.5, 0.0)

var _player: CharacterBody3D = null
var _day_night: Node = null
var _streamer: Node3D = null
var _hud: CanvasLayer = null

func _ready() -> void:
	_load_map_metadata()
	var ar_font: Font = _load_arabic_font()
	var city_mat: StandardMaterial3D = _create_shared_city_material()

	var sun: DirectionalLight3D = DirectionalLight3D.new()
	add_child(sun)

	var env: Environment = Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky: Sky = Sky.new()
	var sky_mat: ProceduralSkyMaterial = ProceduralSkyMaterial.new()
	sky.sky_material = sky_mat
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_DEPTH
	env.fog_depth_begin = 210.0
	env.fog_depth_end = 520.0

	var world_env: WorldEnvironment = WorldEnvironment.new()
	world_env.environment = env
	add_child(world_env)

	_day_night = DayNightScript.new()
	add_child(_day_night)
	_day_night.setup(sun, sky_mat, env, city_mat)

	_streamer = ChunkStreamerScript.new()
	add_child(_streamer)
	_streamer.setup(_manifest, _landmarks, city_mat, ar_font)

	var props: Node3D = DesertPropsScript.new()
	add_child(props)
	props.setup_props(_manifest, ar_font)

	_player = PlayerScript.new()
	_player.position = _safe_spawn
	add_child(_player)

	_hud = ExplorerHudScript.new()
	add_child(_hud)
	_hud.setup_hud(ar_font)
	_hud.move_changed.connect(func(v: Vector2) -> void: _player.set_move_input(v))
	_hud.look_dragged.connect(func(d: Vector2) -> void: _player.add_look_delta(d))
	_hud.toggle_sprint_pressed.connect(_on_toggle_sprint)
	_hud.cycle_outfit_pressed.connect(func() -> void: _player.cycle_outfit())
	_hud.toggle_time_pressed.connect(func() -> void: _day_night.cycle_preset())
	_hud.next_landmark_pressed.connect(_on_next_landmark)
	_hud.jump_pressed.connect(func() -> void: _player.request_jump_or_ascend())

	_streamer.update_player_position(_player.global_position)
	print("MaribWorld Phase 5 initialized: spawn=%s landmarks=%d" % [str(_safe_spawn), _landmarks.size()])

func _load_map_metadata() -> void:
	if FileAccess.file_exists("res://maps/processed/marib_manifest.json"):
		var f: FileAccess = FileAccess.open("res://maps/processed/marib_manifest.json", FileAccess.READ)
		var parsed: Variant = JSON.parse_string(f.get_as_text())
		if parsed is Dictionary:
			_manifest = parsed
	if FileAccess.file_exists("res://maps/processed/marib_landmarks.json"):
		var lf: FileAccess = FileAccess.open("res://maps/processed/marib_landmarks.json", FileAccess.READ)
		var lparsed: Variant = JSON.parse_string(lf.get_as_text())
		if lparsed is Array:
			for item in lparsed:
				var d: Dictionary = item
				var nm: String = str(d.get("name", ""))
				if not nm.is_empty() and not nm.begins_with("Unnamed"):
					_landmarks.append(d)
	if FileAccess.file_exists("res://maps/processed/marib_props.json"):
		var pf: FileAccess = FileAccess.open("res://maps/processed/marib_props.json", FileAccess.READ)
		var pparsed: Variant = JSON.parse_string(pf.get_as_text())
		if pparsed is Dictionary:
			var sp: Array = pparsed.get("safe_spawn", [0.0, 0.5, 0.0])
			if sp.size() >= 3:
				_safe_spawn = Vector3(float(sp[0]), float(sp[1]) + 0.5, float(sp[2]))

func _load_arabic_font() -> Font:
	if ResourceLoader.exists("res://assets/fonts/ArabicFont.ttf"):
		return load("res://assets/fonts/ArabicFont.ttf") as Font
	return null

func _create_shared_city_material() -> StandardMaterial3D:
	var mat: StandardMaterial3D = StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.roughness = 0.88
	mat.cull_mode = BaseMaterial3D.CULL_BACK
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	if ResourceLoader.exists("res://assets/textures/marib_city_atlas.png"):
		mat.albedo_texture = load("res://assets/textures/marib_city_atlas.png") as Texture2D
	if ResourceLoader.exists("res://assets/textures/marib_city_emission.png"):
		mat.emission_enabled = true
		mat.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
		mat.emission_texture = load("res://assets/textures/marib_city_emission.png") as Texture2D
		mat.emission = Color(1.0, 0.90, 0.68)
		mat.emission_energy_multiplier = 0.0
	return mat

func _on_toggle_sprint() -> void:
	var locked: bool = _player.toggle_sprint_lock()
	_hud.set_sprint_label(locked)

func _on_next_landmark() -> void:
	if _landmarks.is_empty():
		return
	var lm: Dictionary = _landmarks[_landmark_idx % _landmarks.size()]
	_landmark_idx += 1
	_player.velocity = Vector3.ZERO
	_player.global_position = Vector3(float(lm.get("x", 0.0)), 6.0, float(lm.get("z", 0.0)))
	_current_lm_name = str(lm.get("name", "معلم"))
	_streamer.update_player_position(_player.global_position)

func _physics_process(_delta: float) -> void:
	if _player != null and _streamer != null:
		_streamer.update_player_position(_player.global_position)

func _process(_delta: float) -> void:
	if _hud != null and _streamer != null and _day_night != null and _player != null:
		var fps: int = int(Engine.get_frames_per_second())
		var mem_mb: float = float(OS.get_static_memory_usage()) / (1024.0 * 1024.0)
		var cinfo: Dictionary = _streamer.get_current_chunk_info()
		_hud.update_status(
			fps,
			mem_mb,
			cinfo,
			_day_night.get_time_label_ar(),
			_player.get_anim_state_ar(),
			_player.get_outfit_name(),
			_current_lm_name
		)
