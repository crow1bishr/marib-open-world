extends Node3D

enum AnimState { IDLE, WALK, RUN, JUMP }

const AppearanceScript := preload("res://scripts/player/PlayerAppearanceData.gd")

var _hips: Node3D = null
var _torso: Node3D = null
var _head: Node3D = null
var _headwear: MeshInstance3D = null
var _arm_l: Node3D = null
var _arm_r: Node3D = null
var _leg_l: Node3D = null
var _leg_r: Node3D = null

var _mat_skin: StandardMaterial3D = StandardMaterial3D.new()
var _mat_torso: StandardMaterial3D = StandardMaterial3D.new()
var _mat_sleeve: StandardMaterial3D = StandardMaterial3D.new()
var _mat_trouser: StandardMaterial3D = StandardMaterial3D.new()
var _mat_shoe: StandardMaterial3D = StandardMaterial3D.new()
var _mat_headwear: StandardMaterial3D = StandardMaterial3D.new()
var _mat_hair: StandardMaterial3D = StandardMaterial3D.new()

var _anim_time: float = 0.0
var _preset_idx: int = 0
var _current_outfit_name: String = "زي يمني تقليدي"

func _ready() -> void:
	_build_rig()
	apply_outfit_preset(0)

func _make_part(parent: Node3D, mesh: Mesh, pos: Vector3, mat: Material) -> MeshInstance3D:
	var mi: MeshInstance3D = MeshInstance3D.new()
	mi.mesh = mesh
	mi.position = pos
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	parent.add_child(mi)
	return mi

func _build_rig() -> void:
	_hips = Node3D.new()
	_hips.position = Vector3(0.0, 0.90, 0.0)
	add_child(_hips)

	# Grounded contact shadow disc directly beneath character feet
	var shadow_disc: MeshInstance3D = MeshInstance3D.new()
	var disc_mesh: CylinderMesh = CylinderMesh.new()
	disc_mesh.top_radius = 0.36
	disc_mesh.bottom_radius = 0.36
	disc_mesh.height = 0.02
	disc_mesh.radial_segments = 12
	shadow_disc.mesh = disc_mesh
	shadow_disc.position = Vector3(0.0, 0.02, 0.0)
	shadow_disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var smat: StandardMaterial3D = StandardMaterial3D.new()
	smat.albedo_color = Color(0.05, 0.04, 0.03, 0.42)
	smat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	shadow_disc.material_override = smat
	add_child(shadow_disc)

	# Torso & Pelvis
	_torso = Node3D.new()
	_torso.position = Vector3(0.0, 0.0, 0.0)
	_hips.add_child(_torso)

	var pelvis_m: BoxMesh = BoxMesh.new()
	pelvis_m.size = Vector3(0.36, 0.18, 0.22)
	_make_part(_torso, pelvis_m, Vector3(0.0, 0.05, 0.0), _mat_trouser)

	var chest_m: BoxMesh = BoxMesh.new()
	chest_m.size = Vector3(0.42, 0.52, 0.24)
	_make_part(_torso, chest_m, Vector3(0.0, 0.36, 0.0), _mat_torso)

	# Head & Hair / Yemeni Headwear slot
	_head = Node3D.new()
	_head.position = Vector3(0.0, 0.68, 0.0)
	_torso.add_child(_head)

	var head_m: SphereMesh = SphereMesh.new()
	head_m.radius = 0.145
	head_m.height = 0.30
	_make_part(_head, head_m, Vector3(0.0, 0.12, 0.0), _mat_skin)

	var hair_m: SphereMesh = SphereMesh.new()
	hair_m.radius = 0.15
	hair_m.height = 0.16
	_make_part(_head, hair_m, Vector3(0.0, 0.19, 0.02), _mat_hair)

	var hw_m: CylinderMesh = CylinderMesh.new()
	hw_m.top_radius = 0.155
	hw_m.bottom_radius = 0.162
	hw_m.height = 0.11
	_headwear = _make_part(_head, hw_m, Vector3(0.0, 0.22, 0.0), _mat_headwear)

	# Arms
	_arm_l = Node3D.new()
	_arm_l.position = Vector3(-0.28, 0.56, 0.0)
	_torso.add_child(_arm_l)
	var sleeve_m: BoxMesh = BoxMesh.new()
	sleeve_m.size = Vector3(0.13, 0.32, 0.13)
	_make_part(_arm_l, sleeve_m, Vector3(0.0, -0.14, 0.0), _mat_sleeve)
	var forearm_m: BoxMesh = BoxMesh.new()
	forearm_m.size = Vector3(0.11, 0.28, 0.11)
	_make_part(_arm_l, forearm_m, Vector3(0.0, -0.42, 0.0), _mat_skin)

	_arm_r = Node3D.new()
	_arm_r.position = Vector3(0.28, 0.56, 0.0)
	_torso.add_child(_arm_r)
	_make_part(_arm_r, sleeve_m, Vector3(0.0, -0.14, 0.0), _mat_sleeve)
	_make_part(_arm_r, forearm_m, Vector3(0.0, -0.42, 0.0), _mat_skin)

	# Legs & Shoes
	var leg_m: BoxMesh = BoxMesh.new()
	leg_m.size = Vector3(0.16, 0.78, 0.17)
	var shoe_m: BoxMesh = BoxMesh.new()
	shoe_m.size = Vector3(0.17, 0.10, 0.26)

	_leg_l = Node3D.new()
	_leg_l.position = Vector3(-0.11, 0.0, 0.0)
	_hips.add_child(_leg_l)
	_make_part(_leg_l, leg_m, Vector3(0.0, -0.40, 0.0), _mat_trouser)
	_make_part(_leg_l, shoe_m, Vector3(0.0, -0.83, -0.04), _mat_shoe)

	_leg_r = Node3D.new()
	_leg_r.position = Vector3(0.11, 0.0, 0.0)
	_hips.add_child(_leg_r)
	_make_part(_leg_r, leg_m, Vector3(0.0, -0.40, 0.0), _mat_trouser)
	_make_part(_leg_r, shoe_m, Vector3(0.0, -0.83, -0.04), _mat_shoe)

func cycle_outfit() -> String:
	var presets: Array[Dictionary] = AppearanceScript.get_presets()
	_preset_idx = (_preset_idx + 1) % presets.size()
	apply_outfit_preset(_preset_idx)
	return _current_outfit_name

func get_outfit_name() -> String:
	return _current_outfit_name

func apply_outfit_preset(idx: int) -> void:
	var presets: Array[Dictionary] = AppearanceScript.get_presets()
	var p: Dictionary = presets[idx % presets.size()]
	_current_outfit_name = str(p["name"])
	_mat_skin.albedo_color = Color(0.78, 0.58, 0.44)
	_mat_hair.albedo_color = Color(0.12, 0.10, 0.09)
	_mat_torso.albedo_color = p["torso"]
	_mat_sleeve.albedo_color = p["sleeve"]
	_mat_trouser.albedo_color = p["trouser"]
	_mat_shoe.albedo_color = p["shoe"]
	_mat_headwear.albedo_color = p["headwear"]
	if _headwear != null:
		_headwear.visible = bool(p["has_headwear"])

func update_animation(delta: float, state: int, speed_ratio: float) -> void:
	if _hips == null:
		return
	var target_leg: float = 0.0
	var target_arm: float = 0.0
	var target_hip_y: float = 0.90
	var target_lean: float = 0.0

	if state == AnimState.IDLE:
		_anim_time += delta * 2.2
		target_hip_y = 0.90 + sin(_anim_time) * 0.015
		target_arm = sin(_anim_time) * 0.04
		_leg_l.rotation.x = lerpf(_leg_l.rotation.x, 0.0, delta * 10.0)
		_leg_r.rotation.x = lerpf(_leg_r.rotation.x, 0.0, delta * 10.0)
		_arm_l.rotation.x = lerpf(_arm_l.rotation.x, target_arm, delta * 8.0)
		_arm_r.rotation.x = lerpf(_arm_r.rotation.x, -target_arm, delta * 8.0)
	elif state == AnimState.WALK or state == AnimState.RUN:
		var freq: float = 7.5 if state == AnimState.WALK else 12.0
		var amp_leg: float = 0.45 if state == AnimState.WALK else 0.85
		var amp_arm: float = 0.35 if state == AnimState.WALK else 0.78
		_anim_time += delta * freq * maxf(0.4, speed_ratio)
		var swing: float = sin(_anim_time)
		target_leg = swing * amp_leg
		target_arm = swing * amp_arm
		target_hip_y = 0.90 + absf(cos(_anim_time)) * (0.04 if state == AnimState.WALK else 0.08)
		target_lean = -0.05 if state == AnimState.WALK else -0.16
		_leg_l.rotation.x = target_leg
		_leg_r.rotation.x = -target_leg
		_arm_l.rotation.x = -target_arm
		_arm_r.rotation.x = target_arm
	elif state == AnimState.JUMP:
		target_hip_y = 0.94
		target_lean = -0.08
		_leg_l.rotation.x = lerpf(_leg_l.rotation.x, 0.42, delta * 12.0)
		_leg_r.rotation.x = lerpf(_leg_r.rotation.x, -0.32, delta * 12.0)
		_arm_l.rotation.x = lerpf(_arm_l.rotation.x, -0.65, delta * 12.0)
		_arm_r.rotation.x = lerpf(_arm_r.rotation.x, -0.65, delta * 12.0)

	_hips.position.y = lerpf(_hips.position.y, target_hip_y, delta * 14.0)
	_torso.rotation.x = lerpf(_torso.rotation.x, target_lean, delta * 10.0)
