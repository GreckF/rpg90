extends Node2D
## RetroIso demo: a torch-lit crypt hall built in code from the baked assets.
##
## Controls
##   Left click / hold   walk (Diablo-style)      Right click / Space  attack
##   1  palette on/off   2  lighting on/off       3  dither strength
##   4  swap sword/axe   5  switch palette        6  light bands on/off
##   F  hit flash        Esc quit
##
## Command line (for docs/CI):  -- --shot=path.png [--fx=off] [--frames=90]

const KNIGHT := preload("res://demo/assets/knight.res")
const TILES := preload("res://demo/assets/floor_tiles.res")
const PILLAR := preload("res://demo/assets/pillar.res")
const BARREL := preload("res://demo/assets/barrel.res")
const BRAZIER := preload("res://demo/assets/brazier.res")
## demo_auto: median-cut from the demo renders + the fire ramp of ashen256.
const PALETTES := [preload("res://demo/assets/demo_auto.res"), preload("res://demo/assets/ashen256.res"), preload("res://demo/assets/crypt32.res")]

const MAP_SIZE := 18
const WALK_SPEED := 95.0  # ground pixels / second

var screen: RetroScreen
var world: Node2D
var floor_layer: TileMapLayer
var player: IsoActor
var camera: Camera2D
var hud: Label
var target := Vector2.INF
var palette_i := 0
var npcs: Array[IsoActor] = []


func _ready() -> void:
	RenderingServer.set_default_clear_color(Color.BLACK)
	randomize()
	seed(7)
	_build_world()
	_build_ui()
	_handle_cmdline()


# ---------------------------------------------------------------------------
# construction
# ---------------------------------------------------------------------------

func _build_world() -> void:
	screen = RetroScreen.new()
	screen.palette = PALETTES[0]
	screen.ambient = Color(0.09, 0.085, 0.1)
	screen.light_bands = 8
	screen.band_dither = 0.3
	screen.dither_strength = 0.0
	screen.vignette = 0.35
	add_child(screen)

	floor_layer = TileMapLayer.new()
	floor_layer.tile_set = TILES
	floor_layer.z_index = -10
	floor_layer.material = RetroLighting.material(RetroLighting.Mode.GROUND)
	add_child(floor_layer)
	for x in MAP_SIZE:
		for y in MAP_SIZE:
			var r := randf()
			var v := 0 if r < 0.45 else (1 if r < 0.7 else (2 if r < 0.88 else 3))
			floor_layer.set_cell(Vector2i(x, y), 0, Vector2i(v, 0))

	world = Node2D.new()
	world.y_sort_enabled = true
	add_child(world)

	# Two colonnades along the hall.
	for x in range(2, MAP_SIZE - 1, 3):
		_prop(PILLAR, Vector2i(x, 4))
		_prop(PILLAR, Vector2i(x, 13))
	for c in [Vector2i(1, 6), Vector2i(1, 7), Vector2i(2, 6), Vector2i(15, 11), Vector2i(16, 11), Vector2i(9, 15), Vector2i(12, 2)]:
		var b := _prop(BARREL, c)
		b.position += Vector2(randf_range(-6, 6), randf_range(-3, 3))
	for c in [Vector2i(5, 8), Vector2i(12, 9), Vector2i(8, 3), Vector2i(8, 14), Vector2i(16, 6)]:
		_brazier(c)

	player = _knight(Vector2i(4, 10))
	player.add_to_group(IsoProp.TARGET_GROUP)
	player.hidden_layers = PackedStringArray(["axe"])
	var pl := RetroLight.new()
	pl.radius = 170.0
	pl.energy = 0.95
	pl.color = Color(1.0, 0.92, 0.8)
	player.add_child(pl)

	for c in [Vector2i(11, 7), Vector2i(14, 12)]:
		var n := _knight(c)
		n.hidden_layers = PackedStringArray(["sword"])
		n.modulate = Color(0.85, 0.8, 0.75)
		n.set_meta("home", n.position)
		npcs.append(n)

	camera = Camera2D.new()
	player.add_child(camera)
	camera.make_current()


func _cell_pos(c: Vector2i) -> Vector2:
	return floor_layer.map_to_local(c)


func _prop(sset: IsoSpriteSet, c: Vector2i) -> IsoProp:
	var p := IsoProp.new()
	p.sprite_set = sset
	p.position = _cell_pos(c)
	p.occlusion_fade = sset == PILLAR
	world.add_child(p)
	return p


func _brazier(c: Vector2i) -> void:
	var b := _prop(BRAZIER, c)
	var flame := RetroCycleSprite.new()
	flame.palette = PALETTES[0]
	flame.texture = RetroCycleSprite.make_flame_texture(18, 30, c.x * 31 + c.y)
	flame.range_name = "fire"
	flame.mirror = true
	flame.cycle_speed = 14.0
	flame.position = Vector2(0, -44)
	flame.add_to_group(&"flames")
	b.add_child(flame)
	var l := RetroLight.new()
	l.radius = 140.0
	l.energy = 1.15
	l.color = Color(1.0, 0.74, 0.5)
	l.flicker = 0.35
	l.position = Vector2(0, -2)
	b.add_child(l)


func _knight(c: Vector2i) -> IsoActor:
	var a := IsoActor.new()
	a.sprite_set = KNIGHT
	a.position = _cell_pos(c)
	a.direction = 2
	a.play(&"idle")
	a.animation_finished.connect(func(_act): a.play(&"idle"))
	world.add_child(a)
	return a


func _build_ui() -> void:
	var ui := CanvasLayer.new()
	ui.layer = 100  # above RetroScreen: UI is not palettised or lit
	add_child(ui)
	var panel := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.07, 0.06, 0.05, 0.92)
	sb.border_color = Color(0.45, 0.36, 0.22)
	sb.set_border_width_all(2)
	sb.set_content_margin_all(4)
	panel.add_theme_stylebox_override("panel", sb)
	panel.position = Vector2(4, 4)
	ui.add_child(panel)
	hud = Label.new()
	hud.add_theme_font_size_override("font_size", 8)
	hud.add_theme_color_override("font_color", Color(0.85, 0.75, 0.55))
	panel.add_child(hud)
	_update_hud()


func _update_hud() -> void:
	if not hud:
		return
	hud.text = "LMB walk  RMB/Space attack\n1 palette:%s  2 light:%s  3 dither:%.1f\n4 weapon:%s  5 %s  6 bands:%d  F flash" % [
		"on" if screen.palette_enabled else "off",
		"on" if screen.lighting_enabled else "off",
		screen.dither_strength,
		"axe" if player.is_layer_visible("axe") else "sword",
		PALETTES[palette_i].resource_path.get_file().get_basename(),
		screen.light_bands,
	]


# ---------------------------------------------------------------------------
# gameplay
# ---------------------------------------------------------------------------

func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.pressed:
		if e.button_index == MOUSE_BUTTON_LEFT:
			target = get_global_mouse_position()
		elif e.button_index == MOUSE_BUTTON_RIGHT:
			_attack(get_global_mouse_position())
	elif e is InputEventMouseMotion and Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
		target = get_global_mouse_position()
	elif e is InputEventKey and e.pressed and not e.echo:
		match e.keycode:
			KEY_SPACE: _attack(get_global_mouse_position())
			KEY_1: screen.palette_enabled = not screen.palette_enabled
			KEY_2: screen.lighting_enabled = not screen.lighting_enabled
			KEY_3: screen.dither_strength = fmod(screen.dither_strength + 0.5, 2.0)
			KEY_4:
				var axe := player.is_layer_visible("axe")
				player.set_layer_visible("axe", not axe)
				player.set_layer_visible("sword", axe)
			KEY_5:
				palette_i = (palette_i + 1) % PALETTES.size()
				screen.palette = PALETTES[palette_i]
				for f in get_tree().get_nodes_in_group(&"flames"):
					f.palette = screen.palette
			KEY_6: screen.light_bands = 0 if screen.light_bands > 0 else 8
			KEY_F: screen.flash(Color(0.8, 0.05, 0.02))
			KEY_ESCAPE: get_tree().quit()
		_update_hud()


func _attack(at: Vector2) -> void:
	if player.is_playing_action(&"attack"):
		return
	target = Vector2.INF
	player.face_towards(at)
	player.play(&"attack", true)


func _process(delta: float) -> void:
	_move(player, target, delta)
	if player.action != &"attack" or not player.playing:
		if target == Vector2.INF:
			player.play(&"idle")
	for n in npcs:
		_wander(n, delta)


## Walks [param a] towards [param to] at a constant *ground* speed (so the
## character covers the same ground distance diagonally as horizontally).
func _move(a: IsoActor, to: Vector2, delta: float) -> bool:
	if to == Vector2.INF or a.is_playing_action(&"attack"):
		return false
	var d := to - a.position
	var g := IsoMath.screen_to_ground(d)
	if g.length() < 3.0:
		if a == player:
			target = Vector2.INF
		return false
	var step := IsoMath.ground_to_screen(g.normalized() * WALK_SPEED * delta)
	if step.length() > d.length():
		step = d
	if _blocked(a.position + step):
		if a == player:
			target = Vector2.INF
		return false
	a.position += step
	a.face(d)
	a.play(&"walk")
	return true


func _blocked(p: Vector2) -> bool:
	var c := floor_layer.local_to_map(p)
	if c.x < 0 or c.y < 0 or c.x >= MAP_SIZE or c.y >= MAP_SIZE:
		return true
	for n in world.get_children():
		if n is IsoProp and IsoMath.ground_distance(n.position, p) < 20.0:
			return true
	return false


func _wander(n: IsoActor, delta: float) -> void:
	var goal: Vector2 = n.get_meta("goal", Vector2.INF)
	if goal == Vector2.INF or not _move(n, goal, delta):
		if n.action == &"walk":
			n.play(&"idle")
			n.set_meta("wait", randf_range(1.0, 3.0))
		var w: float = n.get_meta("wait", 0.0) - delta
		n.set_meta("wait", w)
		if w <= 0.0:
			var home: Vector2 = n.get_meta("home")
			n.set_meta("goal", home + IsoMath.ground_to_screen(Vector2(randf_range(-90, 90), randf_range(-90, 90))))
			n.set_meta("wait", 99.0)
	elif IsoMath.ground_distance(n.position, goal) < 4.0:
		n.set_meta("goal", Vector2.INF)


# ---------------------------------------------------------------------------
# screenshots for docs / CI
# ---------------------------------------------------------------------------

func _handle_cmdline() -> void:
	var o := {}
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		o[kv[0]] = kv[1] if kv.size() > 1 else "true"
	if not o.has("shot"):
		return
	if o.get("fx", "on") == "off":
		screen.palette_enabled = false
		screen.lighting_enabled = false
		screen.vignette = 0.0
	if o.has("palette"):
		screen.palette = PALETTES[int(o["palette"])]
		for f in get_tree().get_nodes_in_group(&"flames"):
			f.palette = screen.palette
	if o.has("dither"):
		screen.dither_strength = float(o["dither"])
	if o.get("ui", "on") == "off":
		hud.get_parent().visible = false
	player.position = _cell_pos(Vector2i(6, 6)) + Vector2(10, 4)
	player.direction = 1
	if o.has("cell"):
		var xy: PackedStringArray = o["cell"].split(",")
		player.position = _cell_pos(Vector2i(int(xy[0]), int(xy[1])))
	if o.has("dir"):
		player.direction = int(o["dir"])
	if o.has("attack"):
		player.play(&"attack", true)
		player.speed_scale = 0.0
		player.frame = int(o["attack"])
	if o.has("walk"):
		var xy: PackedStringArray = o["walk"].split(",")
		target = _cell_pos(Vector2i(int(xy[0]), int(xy[1])))
	for i in int(o.get("frames", "90")):
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	if o.has("seq"):
		# Numbered frames (every 3rd rendered frame) for animated previews.
		for i in int(o["seq"]):
			get_viewport().get_texture().get_image().save_png(o["shot"] % i)
			for k in 3:
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
	else:
		get_viewport().get_texture().get_image().save_png(o["shot"])
	print("saved ", o["shot"])
	get_tree().quit()
