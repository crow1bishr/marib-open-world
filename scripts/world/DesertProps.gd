extends Node3D

# Renders lightweight instanced desert palms & rocks in 1 draw call per prop type
var _palm_mm: MultiMeshInstance3D = null
var _rock_mm: MultiMeshInstance3D = null

func setup_props(manifest: Dictionary, ar_font: Font) -> void:
	_build_rock_multimesh(manifest)
	_build_palm_multimesh(manifest)

func _build_rock_multimesh(manifest: Dictionary) -> void:
	var chunks: Array = manifest.get("chunks", [])
	var transforms: Array[Transform3D] = []
	for item in chunks:
		var ch_dict: Dictionary = item
		var st: String = str(ch_dict.get("status", ""))
		if st != "NO_DATA_EMPTY" and st != "ROADS_ONLY_SPARSE":
			continue
		var coords: Array = ch_dict.get("chunk", [0, 0])
		var cx: int = int(coords[0])
		var cz: int = int(coords[1])
		var rng: RandomNumberGenerator = RandomNumberGenerator.new()
		rng.seed = hash("rock_%d_%d" % [cx, cz])
		var count: int = 3 if st == "NO_DATA_EMPTY" else 1
		for _i in range(count):
			var px: float = cx * 200.0 + rng.randf_range(15.0, 185.0)
			var pz: float = cz * 200.0 + rng.randf_range(15.0, 185.0)
			var sc: float = rng.randf_range(0.6, 1.8)
			var t: Transform3D = Transform3D.IDENTITY
			t = t.scaled(Vector3(sc * 1.3, sc * 0.65, sc))
			t = t.rotated(Vector3.UP, rng.randf_range(0.0, TAU))
			t.origin = Vector3(px, sc * 0.25, pz)
			transforms.append(t)

	if transforms.is_empty():
		return
	var mesh: SphereMesh = SphereMesh.new()
	mesh.radial_segments = 6
	mesh.rings = 3
	mesh.radius = 1.0
	mesh.height = 1.4
	var mat: StandardMaterial3D = StandardMaterial3D.new()
	mat.albedo_color = Color(0.62, 0.50, 0.36)
	mat.roughness = 0.95
	mesh.material = mat

	var mm: MultiMesh = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = transforms.size()
	for idx in range(transforms.size()):
		mm.set_instance_transform(idx, transforms[idx])

	_rock_mm = MultiMeshInstance3D.new()
	_rock_mm.multimesh = mm
	_rock_mm.visibility_range_end = 360.0
	add_child(_rock_mm)

func _build_palm_multimesh(manifest: Dictionary) -> void:
	var chunks: Array = manifest.get("chunks", [])
	var transforms: Array[Transform3D] = []
	for item in chunks:
		var ch_dict: Dictionary = item
		var st: String = str(ch_dict.get("status", ""))
		if st != "NO_DATA_EMPTY":
			continue
		var coords: Array = ch_dict.get("chunk", [0, 0])
		var cx: int = int(coords[0])
		var cz: int = int(coords[1])
		var rng: RandomNumberGenerator = RandomNumberGenerator.new()
		rng.seed = hash("palm_%d_%d" % [cx, cz])
		for _i in range(2):
			var px: float = cx * 200.0 + rng.randf_range(25.0, 175.0)
			var pz: float = cz * 200.0 + rng.randf_range(25.0, 175.0)
			var h_sc: float = rng.randf_range(0.85, 1.25)
			var t: Transform3D = Transform3D.IDENTITY
			t = t.scaled(Vector3(h_sc, h_sc, h_sc))
			t = t.rotated(Vector3.UP, rng.randf_range(0.0, TAU))
			t.origin = Vector3(px, 0.0, pz)
			transforms.append(t)

	if transforms.is_empty():
		return
	# Combined simple stylized palm mesh (trunk + crown) via SurfaceTool
	var st_tool: SurfaceTool = SurfaceTool.new()
	st_tool.begin(Mesh.PRIMITIVE_TRIANGLES)

	var trunk: CylinderMesh = CylinderMesh.new()
	trunk.top_radius = 0.22
	trunk.bottom_radius = 0.35
	trunk.height = 5.5
	trunk.radial_segments = 6
	var trunk_mat: StandardMaterial3D = StandardMaterial3D.new()
	trunk_mat.albedo_color = Color(0.45, 0.31, 0.19)
	st_tool.set_material(trunk_mat)
	st_tool.append_from(trunk, 0, Transform3D(Basis.IDENTITY, Vector3(0.0, 2.75, 0.0)))

	var crown: SphereMesh = SphereMesh.new()
	crown.radius = 2.0
	crown.height = 1.6
	crown.radial_segments = 7
	crown.rings = 3
	var crown_mat: StandardMaterial3D = StandardMaterial3D.new()
	crown_mat.albedo_color = Color(0.24, 0.44, 0.18)
	st_tool.set_material(crown_mat)
	st_tool.append_from(crown, 0, Transform3D(Basis.IDENTITY, Vector3(0.0, 5.6, 0.0)))

	var palm_mesh: ArrayMesh = st_tool.commit()
	var mm: MultiMesh = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = palm_mesh
	mm.instance_count = transforms.size()
	for idx in range(transforms.size()):
		mm.set_instance_transform(idx, transforms[idx])

	_palm_mm = MultiMeshInstance3D.new()
	_palm_mm.multimesh = mm
	_palm_mm.visibility_range_end = 420.0
	add_child(_palm_mm)
