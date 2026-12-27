extends Node3D

const DayNightScript := preload("res://scripts/world/DayNightManager.gd")
const ChunkStreamerScript := preload("res://scripts/world/ChunkStreamer.gd")
const DesertPropsScript := preload("res://scripts/world/DesertProps.gd")
const ExplorerHudScript := preload("res://scripts/ui/ExplorerHUD.gd")

var _manifest: Dictionary = {}
var _landmarks: Array = []
var _landmark_idx: int = 0
var _current_lm_name: String = "وسط مدينة مأرب"

var _explorer: CharacterBody3D = null
var _cam_pivot: Node3D = null
var _camera: Camera3D = null
var _yaw: float = 0.0
var _pitch: float = -0.35

var _fly_mode: bool = true
var _move_vec: Vector2 = Vector2.ZERO
var _jump_queued: bool = false
var _gravity: float = 9.8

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

	_setup_explorer()

	_hud = ExplorerHudScript.new()
	add_child(_hud)
	_hud.setup_hud(ar_font)
	_hud.move_changed.connect(func(v: Vector2) -> void: _move_vec = v)
	_hud.look_dragged.connect(_on_look_dragged)
	_hud.toggle_fly_pressed.connect(_on_toggle_fly)
	_hud.toggle_time_pressed.connect(func() -> void: _day_night.cycle_preset())
	_hud.next_landmark_pressed.connect(_on_next_landmark)
	_hud.jump_pressed.connect(_on_jump_or_ascend)

	_streamer.update_player_position(_explorer.global_position)
	print("MaribWorld initialized: chunks=%d landmarks=%d" % [
		(_manifest.get("chunks", []) as Array).size(),
		_landmarks.size()
	])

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

func _setup_explorer() -> void:
	_explorer = CharacterBody3D.new()
	_explorer.position = Vector3(0.0, 18.0, 0.0)
	add_child(_explorer)

	var col: CollisionShape3D = CollisionShape3D.new()
	var cap: CapsuleShape3D = CapsuleShape3D.new()
	cap.radius = 0.4
	cap.height = 1.8
	col.shape = cap
	_explorer.add_child(col)

	_cam_pivot = Node3D.new()
	_cam_pivot.position = Vector3(0.0, 1.5, 0.0)
	_explorer.add_child(_cam_pivot)

	_camera = Camera3D.new()
	_camera.current = true
	_camera.far = 650.0
	_cam_pivot.add_child(_camera)

func _on_look_dragged(rel: Vector2) -> void:
	_yaw -= rel.x * 0.0055
	_pitch = clampf(_pitch - rel.y * 0.0045, -1.25, 1.15)
	_explorer.rotation.y = _yaw
	_cam_pivot.rotation.x = _pitch

func _on_toggle_fly() -> void:
	_fly_mode = not _fly_mode
	_explorer.velocity = Vector3.ZERO
	if not _fly_mode and _explorer.global_position.y > 40.0:
		_explorer.global_position.y = 12.0
	_hud.set_fly_label(_fly_mode)

func _on_jump_or_ascend() -> void:
	if _fly_mode:
		_explorer.global_position.y = minf(140.0, _explorer.global_position.y + 8.0)
	else:
		_jump_queued = true

func _on_next_landmark() -> void:
	if _landmarks.is_empty():
		return
	var lm: Dictionary = _landmarks[_landmark_idx % _landmarks.size()]
	_landmark_idx += 1
	var target_y: float = 22.0 if _fly_mode else 4.0
	_explorer.velocity = Vector3.ZERO
	_explorer.global_position = Vector3(float(lm.get("x", 0.0)), target_y, float(lm.get("z", 0.0)))
	_current_lm_name = str(lm.get("name", "معلم"))
	_streamer.update_player_position(_explorer.global_position)

func _physics_process(delta: float) -> void:
	var basis: Basis = _explorer.global_transform.basis
	var forward: Vector3 = -basis.z
	var right: Vector3 = basis.x
	var move_2d: Vector2 = _move_vec

	if _fly_mode:
		var fly_dir: Vector3 = (right * move_2d.x + _cam_pivot.global_transform.basis.z * move_2d.y)
		if fly_dir.length() > 1.0:
			fly_dir = fly_dir.normalized()
		_explorer.global_position += fly_dir * 34.0 * delta
		_explorer.global_position.y = clampf(_explorer.global_position.y, 1.8, 160.0)
	else:
		if not _explorer.is_on_floor():
			_explorer.velocity.y -= _gravity * delta
		if _jump_queued and _explorer.is_on_floor():
			_explorer.velocity.y = 6.2
		_jump_queued = false

		var walk_dir: Vector3 = (right * move_2d.x + forward * (-move_2d.y))
		walk_dir.y = 0.0
		if walk_dir.length() > 0.05:
			walk_dir = walk_dir.normalized()
			_explorer.velocity.x = walk_dir.x * 8.0
			_explorer.velocity.z = walk_dir.z * 8.0
		else:
			_explorer.velocity.x = move_toward(_explorer.velocity.x, 0.0, 48.0 * delta)
			_explorer.velocity.z = move_toward(_explorer.velocity.z, 0.0, 48.0 * delta)
		_explorer.move_and_slide()

	_streamer.update_player_position(_explorer.global_position)

func _process(_delta: float) -> void:
	if _hud != null and _streamer != null and _day_night != null:
		var fps: int = int(Engine.get_frames_per_second())
		var mem_mb: float = float(OS.get_static_memory_usage()) / (1024.0 * 1024.0)
		var cinfo: Dictionary = _streamer.get_current_chunk_info()
		_hud.update_status(fps, mem_mb, cinfo, _day_night.get_time_label_ar(), _current_lm_name)
