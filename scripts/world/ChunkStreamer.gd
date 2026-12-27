extends Node3D

const CHUNK_SIZE: float = 200.0
const RING_FULL_RADIUS: int = 1   # 3x3 around player (collisions + landmarks)
const RING_LOD_RADIUS: int = 2    # 5x5 outer visual ring (no collisions/shadows)

var _chunk_meta: Dictionary = {}        # Vector2i -> Dictionary
var _chunk_landmarks: Dictionary = {}   # Vector2i -> Array
var _loaded_nodes: Dictionary = {}      # Vector2i -> Node3D
var _pending_loads: Dictionary = {}     # Vector2i -> String (resource path)
var _chunk_ring_state: Dictionary = {}  # Vector2i -> int (0 or 1)

var _shared_mat: StandardMaterial3D = null
var _ar_font: Font = null
var _current_center: Vector2i = Vector2i(999, 999)

func setup(manifest: Dictionary, landmarks: Array, shared_mat: StandardMaterial3D, ar_font: Font) -> void:
	_shared_mat = shared_mat
	_ar_font = ar_font
	var chunks: Array = manifest.get("chunks", [])
	for item in chunks:
		var ch: Dictionary = item
		var coords: Array = ch.get("chunk", [0, 0])
		var key: Vector2i = Vector2i(int(coords[0]), int(coords[1]))
		_chunk_meta[key] = ch

	for lm_item in landmarks:
		var lm: Dictionary = lm_item
		var coords: Array = lm.get("chunk", [0, 0])
		var key: Vector2i = Vector2i(int(coords[0]), int(coords[1]))
		if not _chunk_landmarks.has(key):
			_chunk_landmarks[key] = []
		var arr: Array = _chunk_landmarks[key]
		arr.append(lm)

func update_player_position(pos: Vector3) -> void:
	var cx: int = int(floor(pos.x / CHUNK_SIZE))
	var cz: int = int(floor(pos.z / CHUNK_SIZE))
	var center: Vector2i = Vector2i(cx, cz)
	if center != _current_center:
		_current_center = center
		_refresh_desired_chunks()

func get_current_chunk_info() -> Dictionary:
	var status: String = "خارج النطاق"
	if _chunk_meta.has(_current_center):
		var meta: Dictionary = _chunk_meta[_current_center]
		status = str(meta.get("status", "UNKNOWN"))
	return {
		"coords": _current_center,
		"status": status,
		"loaded_count": _loaded_nodes.size(),
		"pending_count": _pending_loads.size(),
	}

func _refresh_desired_chunks() -> void:
	var desired: Dictionary = {}
	for dx in range(-RING_LOD_RADIUS, RING_LOD_RADIUS + 1):
		for dz in range(-RING_LOD_RADIUS, RING_LOD_RADIUS + 1):
			var key: Vector2i = Vector2i(_current_center.x + dx, _current_center.y + dz)
			if not _chunk_meta.has(key):
				continue
			var ring: int = 0 if (abs(dx) <= RING_FULL_RADIUS and abs(dz) <= RING_FULL_RADIUS) else 1
			desired[key] = ring

	# Unload distant chunks
	var to_unload: Array[Vector2i] = []
	for key_var in _loaded_nodes.keys():
		var key: Vector2i = key_var
		if not desired.has(key):
			to_unload.append(key)
	for key in to_unload:
		var node: Node3D = _loaded_nodes[key]
		if is_instance_valid(node):
			node.queue_free()
		_loaded_nodes.erase(key)
		_chunk_ring_state.erase(key)

	# Cancel out-of-range pending loads
	var cancel_pending: Array[Vector2i] = []
	for key_var in _pending_loads.keys():
		var key: Vector2i = key_var
		if not desired.has(key):
			cancel_pending.append(key)
	for key in cancel_pending:
		_pending_loads.erase(key)

	# Request missing chunks (closest first)
	var keys_sorted: Array = desired.keys()
	keys_sorted.sort_custom(func(a: Vector2i, b: Vector2i) -> bool:
		return a.distance_squared_to(_current_center) < b.distance_squared_to(_current_center)
	)

	for key_var in keys_sorted:
		var key: Vector2i = key_var
		var target_ring: int = int(desired[key])
		if _loaded_nodes.has(key):
			if int(_chunk_ring_state.get(key, -1)) != target_ring:
				_apply_ring_detail(_loaded_nodes[key], key, target_ring)
				_chunk_ring_state[key] = target_ring
		elif not _pending_loads.has(key):
			var res_path: String = "res://maps/chunks_glb/chunk_%d_%d.glb" % [key.x, key.y]
			if ResourceLoader.exists(res_path):
				var err: Error = ResourceLoader.load_threaded_request(res_path)
				if err == OK:
					_pending_loads[key] = res_path

func _process(_delta: float) -> void:
	if _pending_loads.is_empty():
		return
	var done_keys: Array[Vector2i] = []
	for key_var in _pending_loads.keys():
		var key: Vector2i = key_var
		var res_path: String = str(_pending_loads[key])
		var st: ResourceLoader.ThreadLoadStatus = ResourceLoader.load_threaded_get_status(res_path)
		if st == ResourceLoader.THREAD_LOAD_LOADED:
			var packed: PackedScene = ResourceLoader.load_threaded_get(res_path) as PackedScene
			if packed != null:
				var inst: Node3D = packed.instantiate() as Node3D
				if inst != null:
					inst.name = "Chunk_%d_%d" % [key.x, key.y]
					_apply_shared_material(inst)
					_spawn_landmarks_for_chunk(inst, key)
					var ring: int = 0 if (abs(key.x - _current_center.x) <= RING_FULL_RADIUS and abs(key.y - _current_center.y) <= RING_FULL_RADIUS) else 1
					_apply_ring_detail(inst, key, ring)
					add_child(inst)
					_loaded_nodes[key] = inst
					_chunk_ring_state[key] = ring
			done_keys.append(key)
		elif st == ResourceLoader.THREAD_LOAD_FAILED or st == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
			done_keys.append(key)

	for k in done_keys:
		_pending_loads.erase(k)

func _apply_shared_material(root: Node) -> void:
	if _shared_mat == null:
		return
	for child in root.get_children():
		if child is MeshInstance3D:
			var mi: MeshInstance3D = child
			mi.material_override = _shared_mat
			mi.visibility_range_end = 560.0
		_apply_shared_material(child)

func _apply_ring_detail(chunk_node: Node3D, key: Vector2i, ring: int) -> void:
	var is_full: bool = (ring == 0)
	_set_collision_and_shadows(chunk_node, is_full)
	var lm_group: Node3D = chunk_node.get_node_or_null("LandmarksRoot") as Node3D
	if lm_group != null:
		lm_group.visible = is_full

func _set_collision_and_shadows(node: Node, enable_full: bool) -> void:
	for child in node.get_children():
		if child is CollisionShape3D:
			var cs: CollisionShape3D = child
			cs.disabled = not enable_full
		elif child is MeshInstance3D:
			var mi: MeshInstance3D = child
			if mi.name.begins_with("DesertGround"):
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			else:
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if enable_full else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_set_collision_and_shadows(child, enable_full)

func _spawn_landmarks_for_chunk(chunk_node: Node3D, key: Vector2i) -> void:
	if not _chunk_landmarks.has(key):
		return
	var lm_root: Node3D = Node3D.new()
	lm_root.name = "LandmarksRoot"
	chunk_node.add_child(lm_root)

	var lms: Array = _chunk_landmarks[key]
	var count: int = 0
	for item in lms:
		if count >= 6:
			break  # Keep street labels uncluttered
		var lm: Dictionary = item
		var nm: String = str(lm.get("name", ""))
		if nm.is_empty() or nm.begins_with("Unnamed"):
			continue
		var lbl: Label3D = Label3D.new()
		lbl.text = nm
		lbl.text_direction = TextServer.DIRECTION_RTL
		lbl.language = "ar"
		lbl.font_size = 42
		lbl.pixel_size = 0.045
		lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		lbl.modulate = Color(1.0, 0.94, 0.72)
		lbl.outline_modulate = Color(0.12, 0.08, 0.04)
		lbl.outline_size = 10
		lbl.no_depth_test = false
		if _ar_font != null:
			lbl.font = _ar_font
		lbl.position = Vector3(float(lm.get("x", 0.0)), 12.5, float(lm.get("z", 0.0)))
		lm_root.add_child(lbl)
		count += 1
