class_name MirHud
extends CanvasLayer
## Everything drawn on top of the game: names and health bars over heads,
## floating damage numbers, item labels, and the bottom status bar with the
## message log. It lives on a CanvasLayer above RetroScreen's layer, so the
## text stays crisp and is neither palettised nor darkened at night.

## Overhead layout, relative to the unit's feet: HP bar above the head,
## name under the feet (as the classics did; neighbours' names never collide).
const BAR_Y := -104.0
const NAME_Y := 4.0

var player: MirPlayer
var _overlay: Control
var _overhead := {}   # Node -> Control
var _log: Label
var _lines: Array[String] = []
var _hp_bar: ProgressBar
var _mp_bar: ProgressBar
var _exp_bar: ProgressBar
var _stats: Label
var _hint: Label


func _init() -> void:
	layer = 100


func _ready() -> void:
	# Names, bars and numbers live in an overlay added before the status bar,
	# so the bar always covers them.
	_overlay = Control.new()
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_overlay)
	_build_bottom_bar()


func bind_player(p: MirPlayer) -> void:
	player = p
	p.stats_changed.connect(_refresh_stats)
	p.message.connect(add_message)
	_refresh_stats()


func watch_unit(u: MirUnit) -> void:
	u.damaged.connect(_on_damaged)


# ---------------------------------------------------------------------------

func _style(bg: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(1)
	sb.set_content_margin_all(2)
	return sb


func _bar(color: Color, w: float) -> ProgressBar:
	var b := ProgressBar.new()
	b.custom_minimum_size = Vector2(w, 12)
	b.show_percentage = false
	b.add_theme_stylebox_override("background", _style(Color(0.05, 0.04, 0.04), Color(0.35, 0.28, 0.16)))
	var fill := StyleBoxFlat.new()
	fill.bg_color = color
	b.add_theme_stylebox_override("fill", fill)
	return b


func _label(size: int, color: Color) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 3)
	l.add_theme_constant_override("line_spacing", -3)
	return l


func _build_bottom_bar() -> void:
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", _style(Color(0.09, 0.07, 0.05, 0.94), Color(0.62, 0.48, 0.24)))
	panel.anchor_left = 0.0
	panel.anchor_right = 1.0
	panel.anchor_top = 1.0
	panel.anchor_bottom = 1.0
	panel.offset_top = -86
	panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	add_child(panel)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	panel.add_child(row)

	var bars := VBoxContainer.new()
	bars.add_theme_constant_override("separation", 1)
	row.add_child(bars)
	_hp_bar = _bar(Color(0.75, 0.1, 0.08), 180)
	_mp_bar = _bar(Color(0.15, 0.3, 0.85), 180)
	_exp_bar = _bar(Color(0.85, 0.7, 0.2), 180)
	_stats = _label(13, Color(0.95, 0.88, 0.7))
	for c in [_hp_bar, _mp_bar, _exp_bar, _stats]:
		bars.add_child(c)

	_log = _label(13, Color(0.9, 0.9, 0.85))
	_log.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_log.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	_log.custom_minimum_size = Vector2(0, 60)
	_log.clip_text = true
	row.add_child(_log)

	_hint = _label(12, Color(0.75, 0.68, 0.5))
	_hint.text = "左键 走/攻击  右键 跑\nShift+左键 原地攻击  1 火球\n2 换装  3 换武器  4 头发  N 昼夜"
	row.add_child(_hint)


func _refresh_stats() -> void:
	if not player:
		return
	_hp_bar.max_value = player.max_hp
	_hp_bar.value = player.hp
	_mp_bar.max_value = player.max_mp
	_mp_bar.value = player.mp
	_exp_bar.max_value = player.exp_to_next()
	_exp_bar.value = player.experience
	_stats.text = "HP %d/%d  MP %d/%d\nLv.%d  金币 %d" % [player.hp, player.max_hp, player.mp, player.max_mp, player.level, player.gold]


func add_message(text: String, color := Color.WHITE) -> void:
	_lines.append(text)
	while _lines.size() > 4:
		_lines.pop_front()
	_log.text = "\n".join(_lines)
	_log.add_theme_color_override("font_color", color.lerp(Color.WHITE, 0.3))


# ---------------------------------------------------------------------------
# overhead names, bars and item labels
# ---------------------------------------------------------------------------

func _to_screen(world_pos: Vector2) -> Vector2:
	return get_viewport().get_canvas_transform() * world_pos


func _process(_delta: float) -> void:
	var alive := {}
	for u in get_tree().get_nodes_in_group(&"mir_units"):
		var unit := u as MirUnit
		if unit.dead:
			continue
		alive[unit] = true
		var c: Control = _overhead.get(unit)
		if c == null:
			c = _make_overhead(unit)
		c.position = _to_screen(unit.position).round()
		var bar: ProgressBar = c.get_node("Bar")
		bar.max_value = unit.max_hp
		bar.value = unit.hp
	for it in get_tree().get_nodes_in_group(&"mir_items"):
		alive[it] = true
		var c: Control = _overhead.get(it)
		if c == null:
			c = _make_item_label(it)
		(c as Label).text = it.label()
		c.position = (_to_screen(it.position) + Vector2(-c.size.x * 0.5, -26)).round()
	for k in _overhead.keys():
		if not alive.has(k) or not is_instance_valid(k):
			_overhead[k].queue_free()
			_overhead.erase(k)


func _make_overhead(u: MirUnit) -> Control:
	var root := Control.new()
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var name_l := _label(13, Color(0.75, 0.95, 1.0) if u is MirPlayer else Color(1.0, 0.92, 0.75))
	name_l.text = u.display_name if u is MirPlayer else "%s Lv.%d" % [u.display_name, u.level]
	name_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	name_l.position = Vector2(-80, NAME_Y)
	name_l.size = Vector2(160, 18)
	root.add_child(name_l)
	var bar := _bar(Color(0.2, 0.85, 0.2) if u is MirPlayer else Color(0.85, 0.15, 0.1), 40)
	bar.name = "Bar"
	bar.custom_minimum_size = Vector2(40, 4)
	bar.size = Vector2(40, 4)
	bar.position = Vector2(-20, BAR_Y)
	root.add_child(bar)
	_overlay.add_child(root)
	_overhead[u] = root
	return root


func _make_item_label(it: Node) -> Control:
	var l := _label(12, Color(1.0, 0.85, 0.3))
	_overlay.add_child(l)
	_overhead[it] = l
	return l


func _on_damaged(u: MirUnit, amount: int, _source: MirUnit) -> void:
	var l := _label(16, Color(1.0, 0.3, 0.2) if u is MirPlayer else Color(1.0, 0.95, 0.5))
	l.text = "-%d" % amount
	_overlay.add_child(l)
	var start := _to_screen(u.position) + Vector2(randf_range(-12, 6), -84)
	l.position = start
	var tw := create_tween().set_parallel()
	tw.tween_property(l, "position", start + Vector2(0, -30), 0.8)
	tw.tween_property(l, "modulate:a", 0.0, 0.8).set_delay(0.3)
	tw.chain().tween_callback(l.queue_free)
