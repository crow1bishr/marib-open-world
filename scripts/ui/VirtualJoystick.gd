extends Control

signal input_changed(vec: Vector2)

const MAX_RADIUS: float = 72.0
const KNOB_RADIUS: float = 28.0

var _touch_index: int = -1
var _mouse_active: bool = false
var _center: Vector2 = Vector2(90.0, 90.0)
var _knob_offset: Vector2 = Vector2.ZERO

func _ready() -> void:
	custom_minimum_size = Vector2(180.0, 180.0)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_center = size * 0.5

func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED:
		_center = size * 0.5
		queue_redraw()

func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var touch_ev: InputEventScreenTouch = event
		var local_pos: Vector2 = get_global_transform_with_canvas().affine_inverse() * touch_ev.position
		if touch_ev.pressed and _touch_index == -1:
			if Rect2(Vector2.ZERO, size).has_point(local_pos):
				_touch_index = touch_ev.index
				_update_stick(local_pos)
				get_viewport().set_input_as_handled()
		elif not touch_ev.pressed and touch_ev.index == _touch_index:
			_reset_stick()
			get_viewport().set_input_as_handled()
	elif event is InputEventScreenDrag:
		var drag_ev: InputEventScreenDrag = event
		if drag_ev.index == _touch_index:
			var local_pos: Vector2 = get_global_transform_with_canvas().affine_inverse() * drag_ev.position
			_update_stick(local_pos)
			get_viewport().set_input_as_handled()

func _gui_input(event: InputEvent) -> void:
	if _touch_index != -1:
		return
	if event is InputEventMouseButton:
		var mb: InputEventMouseButton = event
		if mb.device != -1 and mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed:
				_mouse_active = true
				_update_stick(mb.position)
			else:
				_mouse_active = false
				_reset_stick()
	elif event is InputEventMouseMotion:
		var mm: InputEventMouseMotion = event
		if mm.device != -1 and _mouse_active:
			_update_stick(mm.position)

func _update_stick(local_pos: Vector2) -> void:
	var delta: Vector2 = local_pos - _center
	if delta.length() > MAX_RADIUS:
		delta = delta.normalized() * MAX_RADIUS
	_knob_offset = delta
	queue_redraw()
	input_changed.emit(_knob_offset / MAX_RADIUS)

func _reset_stick() -> void:
	_touch_index = -1
	_knob_offset = Vector2.ZERO
	queue_redraw()
	input_changed.emit(Vector2.ZERO)

func _draw() -> void:
	draw_circle(_center, MAX_RADIUS, Color(0.12, 0.10, 0.08, 0.45))
	draw_arc(_center, MAX_RADIUS, 0.0, TAU, 36, Color(0.92, 0.78, 0.50, 0.85), 3.0)
	draw_circle(_center + _knob_offset, KNOB_RADIUS, Color(0.92, 0.68, 0.30, 0.90))
