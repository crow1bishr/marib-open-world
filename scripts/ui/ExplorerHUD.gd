extends CanvasLayer

signal move_changed(vec: Vector2)
signal look_dragged(delta: Vector2)
signal toggle_sprint_pressed
signal toggle_time_pressed
signal cycle_outfit_pressed
signal next_landmark_pressed
signal jump_pressed

const JoystickScript := preload("res://scripts/ui/VirtualJoystick.gd")

var _status_label: Label = null
var _sprint_btn: Button = null
var _look_touch_index: int = -1

func setup_hud(ar_font: Font) -> void:
	var root: Control = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var ui_theme: Theme = Theme.new()
	if ar_font != null:
		ui_theme.default_font = ar_font
	ui_theme.default_font_size = 20
	root.theme = ui_theme
	add_child(root)

	var look_pad: Control = Control.new()
	look_pad.set_anchors_preset(Control.PRESET_FULL_RECT)
	look_pad.anchor_left = 0.40
	look_pad.mouse_filter = Control.MOUSE_FILTER_PASS
	look_pad.gui_input.connect(_on_look_pad_input)
	root.add_child(look_pad)

	var panel: PanelContainer = PanelContainer.new()
	panel.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	panel.offset_left = -660.0
	panel.offset_top = 14.0
	panel.offset_right = -16.0
	panel.offset_bottom = 175.0
	var style: StyleBoxFlat = StyleBoxFlat.new()
	style.bg_color = Color(0.08, 0.06, 0.05, 0.74)
	style.corner_radius_top_left = 12
	style.corner_radius_top_right = 12
	style.corner_radius_bottom_left = 12
	style.corner_radius_bottom_right = 12
	style.content_margin_left = 14
	style.content_margin_right = 14
	style.content_margin_top = 10
	style.content_margin_bottom = 10
	panel.add_theme_stylebox_override("panel", style)
	root.add_child(panel)

	_status_label = Label.new()
	_status_label.text_direction = Control.TEXT_DIRECTION_RTL
	_status_label.layout_direction = Control.LAYOUT_DIRECTION_RTL
	_status_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_status_label.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_status_label.language = "ar"
	_status_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	panel.add_child(_status_label)

	var joystick: Control = JoystickScript.new()
	joystick.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	joystick.offset_left = 32.0
	joystick.offset_top = -212.0
	joystick.offset_right = 212.0
	joystick.offset_bottom = -32.0
	joystick.input_changed.connect(func(v: Vector2) -> void: move_changed.emit(v))
	root.add_child(joystick)

	var grid: GridContainer = GridContainer.new()
	grid.columns = 2
	grid.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	grid.offset_left = -330.0
	grid.offset_top = -245.0
	grid.offset_right = -24.0
	grid.offset_bottom = -24.0
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	root.add_child(grid)

	_sprint_btn = _make_btn("جري: تلقائي", Color(0.22, 0.45, 0.62, 0.88))
	_sprint_btn.pressed.connect(func() -> void: toggle_sprint_pressed.emit())
	grid.add_child(_sprint_btn)

	var outfit_btn: Button = _make_btn("تبديل الملابس", Color(0.45, 0.34, 0.56, 0.88))
	outfit_btn.pressed.connect(func() -> void: cycle_outfit_pressed.emit())
	grid.add_child(outfit_btn)

	var time_btn: Button = _make_btn("تبديل الوقت", Color(0.55, 0.38, 0.20, 0.88))
	time_btn.pressed.connect(func() -> void: toggle_time_pressed.emit())
	grid.add_child(time_btn)

	var lm_btn: Button = _make_btn("معلم تالي", Color(0.24, 0.50, 0.34, 0.88))
	lm_btn.pressed.connect(func() -> void: next_landmark_pressed.emit())
	grid.add_child(lm_btn)

	var jump_btn: Button = _make_btn("قفز", Color(0.80, 0.52, 0.18, 0.92))
	jump_btn.pressed.connect(func() -> void: jump_pressed.emit())
	grid.add_child(jump_btn)

func _make_btn(txt: String, col: Color) -> Button:
	var btn: Button = Button.new()
	btn.text = txt
	btn.text_direction = Control.TEXT_DIRECTION_RTL
	btn.language = "ar"
	btn.custom_minimum_size = Vector2(145.0, 62.0)
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = col
	sb.corner_radius_top_left = 12
	sb.corner_radius_top_right = 12
	sb.corner_radius_bottom_left = 12
	sb.corner_radius_bottom_right = 12
	btn.add_theme_stylebox_override("normal", sb)
	return btn

func set_sprint_label(locked: bool) -> void:
	if _sprint_btn != null:
		_sprint_btn.text = "جري: مفعل" if locked else "جري: تلقائي"

func update_status(fps: int, mem_mb: float, chunk_info: Dictionary, time_str: String, anim_ar: String, outfit_ar: String, current_landmark: String) -> void:
	if _status_label == null:
		return
	var coords: Vector2i = chunk_info.get("coords", Vector2i.ZERO)
	var raw_st: String = str(chunk_info.get("status", ""))
	var st_ar: String = "خارج النطاق"
	if raw_st == "WELL_MAPPED":
		st_ar = "موثق من OSM"
	elif raw_st == "ROADS_ONLY_SPARSE":
		st_ar = "طرق حقيقية + مبانٍ افتراضية"
	elif raw_st == "BUILDINGS_NO_ROADS":
		st_ar = "مبانٍ موثقة"
	elif raw_st == "NO_DATA_EMPTY":
		st_ar = "أطراف صحراوية"

	var loaded: int = int(chunk_info.get("loaded_count", 0))
	_status_label.text = (
		"مدينة مأرب — %s | FPS: %d | RAM: %.1f MB\n"
		+ "القطعة [%d, %d] (%s) | محمّلة: %d | الحركة: %s\n"
		+ "الزي: %s | الوجهة: %s"
	) % [time_str, fps, mem_mb, coords.x, coords.y, st_ar, loaded, anim_ar, outfit_ar, current_landmark]

func _on_look_pad_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var te: InputEventScreenTouch = event
		if te.pressed and _look_touch_index == -1:
			_look_touch_index = te.index
		elif not te.pressed and te.index == _look_touch_index:
			_look_touch_index = -1
	elif event is InputEventScreenDrag:
		var de: InputEventScreenDrag = event
		if de.index == _look_touch_index:
			look_dragged.emit(de.relative)
