extends Node3D

func setup_props(manifest: Dictionary, _ar_font: Font) -> void:
	var props_data: Dictionary = {}
	if FileAccess.file_exists("res://maps/processed/marib_props.json"):
		var pf: FileAccess = FileAccess.open("res://maps/processed/marib_props.json", FileAccess.READ)
		var parsed: Variant = JSON.parse_string(pf.get_as_text())
		if parsed is Dictionary:
			props_data = parsed

	_build_rock_multimesh(manifest)
	_build_palm_multimesh(manifest, props_data.get("palms", []))
	_build_planters_and_bollards(props_data.get("planters", []), props_data.get("bollards", []))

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

	var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.visibility_range_end = 360.0
	add_child(mmi)

func _build_palm_multimesh(manifest: Dictionary, street_palms: Array) -> void:
	var transforms: Array[Transform3D] = []
	# 1. Urban sidewalk avenue palms
	for sp in street_palms:
		var arr: Array = sp
		if arr.size() >= 4:
			var sc: float = float(arr[3])
			var t: Transform3D = Transform3D.IDENTITY
			t = t.scaled(Vector3(sc, sc, sc))
			t = t.rotated(Vector3.UP, fmod(absf(float(arr[0]) * 1.7 + float(arr[2])), TAU))
			t.origin = Vector3(float(arr[0]), float(arr[1]), float(arr[2]))
			transforms.append(t)

	# 2. Desert outer palms
	var chunks: Array = manifest.get("chunks", [])
	for item in chunks:
		var ch_dict: Dictionary = item
		if str(ch_dict.get("status", "")) != "NO_DATA_EMPTY":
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
	var st_tool: SurfaceTool = SurfaceTool.new()
	st_tool.begin(Mesh.PRIMITIVE_TRIANGLES)

	var trunk: CylinderMesh = CylinderMesh.new()
	trunk.top_radius = 0.20
	trunk.bottom_radius = 0.34
	trunk.height = 5.4
	trunk.radial_segments = 6
	var trunk_mat: StandardMaterial3D = StandardMaterial3D.new()
	trunk_mat.albedo_color = Color(0.45, 0.31, 0.19)
	st_tool.set_material(trunk_mat)
	st_tool.append_from(trunk, 0, Transform3D(Basis.IDENTITY, Vector3(0.0, 2.7, 0.0)))

	var crown: SphereMesh = SphereMesh.new()
	crown.radius = 1.9
	crown.height = 1.4
	crown.radial_segments = 7
	crown.rings = 3
	var crown_mat: StandardMaterial3D = StandardMaterial3D.new()
	crown_mat.albedo_color = Color(0.22, 0.44, 0.17)
	st_tool.set_material(crown_mat)
	st_tool.append_from(crown, 0, Transform3D(Basis.IDENTITY, Vector3(0.0, 5.5, 0.0)))

	var palm_mesh: ArrayMesh = st_tool.commit()
	var mm: MultiMesh = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = palm_mesh
	mm.instance_count = transforms.size()
	for idx in range(transforms.size()):
		mm.set_instance_transform(idx, transforms[idx])

	var mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.visibility_range_end = 420.0
	add_child(mmi)

func _build_planters_and_bollards(planters: Array, bollards: Array) -> void:
	if not planters.is_empty():
		var p_mesh: BoxMesh = BoxMesh.new()
		p_mesh.size = Vector3(1.15, 0.45, 1.15)
		var p_mat: StandardMaterial3D = StandardMaterial3D.new()
		p_mat.albedo_color = Color(0.68, 0.58, 0.46)
		p_mesh.material = p_mat
		var p_mm: MultiMesh = MultiMesh.new()
		p_mm.transform_format = MultiMesh.TRANSFORM_3D
		p_mm.mesh = p_mesh
		p_mm.instance_count = planters.size()
		for i in range(planters.size()):
			var a: Array = planters[i]
			p_mm.set_instance_transform(i, Transform3D(Basis.IDENTITY, Vector3(float(a[0]), float(a[1]) + 0.22, float(a[2]))))
		var p_mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
		p_mmi.multimesh = p_mm
		p_mmi.visibility_range_end = 220.0
		add_child(p_mmi)

	if not bollards.is_empty():
		var b_mesh: CylinderMesh = CylinderMesh.new()
		b_mesh.top_radius = 0.11
		b_mesh.bottom_radius = 0.13
		b_mesh.height = 0.85
		b_mesh.radial_segments = 6
		var b_mat: StandardMaterial3D = StandardMaterial3D.new()
		b_mat.albedo_color = Color(0.85, 0.72, 0.22)
		b_mesh.material = b_mat
		var b_mm: MultiMesh = MultiMesh.new()
		b_mm.transform_format = MultiMesh.TRANSFORM_3D
		b_mm.mesh = b_mesh
		b_mm.instance_count = bollards.size()
		for i in range(bollards.size()):
			var a: Array = bollards[i]
			b_mm.set_instance_transform(i, Transform3D(Basis.IDENTITY, Vector3(float(a[0]), float(a[1]) + 0.42, float(a[2]))))
		var b_mmi: MultiMeshInstance3D = MultiMeshInstance3D.new()
		b_mmi.multimesh = b_mm
		b_mmi.visibility_range_end = 180.0
		add_child(b_mmi)
