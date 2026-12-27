extends CharacterBody3D

const RigScript := preload("res://scripts/player/CharacterRig.gd")

const WALK_SPEED: float = 3.8
const RUN_SPEED: float = 7.6
const FLY_SPEED: float = 36.0
const JUMP_VELOCITY: float = 6.2
const TURN_SPEED: float = 11.0

var _gravity: float = float(ProjectSettings.get_setting("physics/3d/default_gravity", 9.8))
var _rig: Node3D = null
var _cam_yaw_pivot: Node3D = null
var _cam_pitch_pivot: Node3D = null
var _spring_arm: SpringArm3D = null
var _camera: Camera3D = null

var _yaw: float = 0.0
var _pitch: float = -0.28
var _move_input: Vector2 = Vector2.ZERO
var _jump_queued: bool = false
var _sprint_locked: bool = false
var _fly_mode: bool = false
var _anim_state: int = RigScript.AnimState.IDLE

func _ready() -> void:
	floor_max_angle = deg_to_rad(52.0)
	floor_snap_length = 0.35

	var col: CollisionShape3D = CollisionShape3D.new()
	var cap: CapsuleShape3D = CapsuleShape3D.new()
	cap.radius = 0.36
	cap.height = 1.75
	col.shape = cap
	col.position = Vector3(0.0, 0.88, 0.0)
	add_child(col)

	_rig = RigScript.new()
	add_child(_rig)

	_cam_yaw_pivot = Node3D.new()
	_cam_yaw_pivot.position = Vector3(0.0, 1.48, 0.0)
	add_child(_cam_yaw_pivot)

	_cam_pitch_pivot = Node3D.new()
	_cam_pitch_pivot.rotation.x = _pitch
	_cam_yaw_pivot.add_child(_cam_pitch_pivot)

	_spring_arm = SpringArm3D.new()
	_spring_arm.spring_length = 4.6
	_spring_arm.collision_mask = 1
	_spring_arm.margin = 0.25
	var arm_shape: SphereShape3D = SphereShape3D.new()
	arm_shape.radius = 0.22
	_spring_arm.shape = arm_shape
	_spring_arm.add_excluded_object(get_rid())
	_cam_pitch_pivot.add_child(_spring_arm)

	_camera = Camera3D.new()
	_camera.current = true
	_camera.far = 650.0
	_spring_arm.add_child(_camera)

func set_move_input(vec: Vector2) -> void:
	_move_input = vec

func add_look_delta(rel: Vector2) -> void:
	_yaw -= rel.x * 0.0055
	_pitch = clampf(_pitch - rel.y * 0.0045, -1.10, 0.45)
	_cam_yaw_pivot.rotation.y = _yaw
	_cam_pitch_pivot.rotation.x = _pitch

func request_jump_or_ascend() -> void:
	if _fly_mode:
		global_position.y = minf(160.0, global_position.y + 8.0)
	else:
		_jump_queued = true

func toggle_sprint_lock() -> bool:
	_sprint_locked = not _sprint_locked
	return _sprint_locked

func toggle_fly_mode() -> bool:
	_fly_mode = not _fly_mode
	velocity = Vector3.ZERO
	if not _fly_mode and global_position.y > 40.0:
		global_position.y = 8.0
	return _fly_mode

func cycle_outfit() -> String:
	return _rig.cycle_outfit()

func get_outfit_name() -> String:
	return _rig.get_outfit_name()

func get_anim_state_ar() -> String:
	if _fly_mode:
		return "طيران معاينة"
	if _anim_state == RigScript.AnimState.JUMP:
		return "قفز"
	if _anim_state == RigScript.AnimState.RUN:
		return "جري"
	if _anim_state == RigScript.AnimState.WALK:
		return "مشي"
	return "وقوف"

func _get_keyboard_move() -> Vector2:
	var x: float = 0.0
	var y: float = 0.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
		x += 1.0
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
		x -= 1.0
	if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN):
		y += 1.0
	if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP):
		y -= 1.0
	return Vector2(x, y)

func _physics_process(delta: float) -> void:
	var move_2d: Vector2 = _move_input
	if move_2d.length() < 0.05:
		move_2d = _get_keyboard_move()
	var mag: float = clampf(move_2d.length(), 0.0, 1.0)

	var cam_basis: Basis = _cam_yaw_pivot.global_transform.basis
	var cam_fwd: Vector3 = -cam_basis.z
	cam_fwd.y = 0.0
	cam_fwd = cam_fwd.normalized()
	var cam_right: Vector3 = cam_basis.x
	cam_right.y = 0.0
	cam_right = cam_right.normalized()

	if _fly_mode:
		var fly_dir: Vector3 = cam_right * move_2d.x + _cam_pitch_pivot.global_transform.basis.z * move_2d.y
		if fly_dir.length() > 1.0:
			fly_dir = fly_dir.normalized()
		global_position += fly_dir * FLY_SPEED * delta
		global_position.y = clampf(global_position.y, 0.5, 160.0)
		_rig.update_animation(delta, RigScript.AnimState.JUMP, 1.0)
		return

	if not is_on_floor():
		velocity.y -= _gravity * delta
	if (_jump_queued or Input.is_key_pressed(KEY_SPACE)) and is_on_floor():
		velocity.y = JUMP_VELOCITY
	_jump_queued = false

	var move_dir: Vector3 = cam_right * move_2d.x + cam_fwd * (-move_2d.y)
	if mag > 0.08 and move_dir.length() > 0.01:
		move_dir = move_dir.normalized()
		var is_running: bool = _sprint_locked or (mag > 0.68)
		var spd: float = RUN_SPEED if is_running else WALK_SPEED
		velocity.x = move_dir.x * spd
		velocity.z = move_dir.z * spd

		var target_yaw: float = atan2(-move_dir.x, -move_dir.z)
		_rig.rotation.y = lerp_angle(_rig.rotation.y, target_yaw, TURN_SPEED * delta)
		_anim_state = RigScript.AnimState.RUN if is_running else RigScript.AnimState.WALK
	else:
		velocity.x = move_toward(velocity.x, 0.0, 40.0 * delta)
		velocity.z = move_toward(velocity.z, 0.0, 40.0 * delta)
		_anim_state = RigScript.AnimState.IDLE

	move_and_slide()

	if not is_on_floor():
		_anim_state = RigScript.AnimState.JUMP
	_rig.update_animation(delta, _anim_state, mag)
