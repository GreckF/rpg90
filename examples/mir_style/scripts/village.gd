extends Node2D
## Border village: a small 2D-MMO-style scene built from the RetroIso
## Mir-style example assets. Edit GROUND / OBJECTS below to change the map.
##
## Command line (docs / CI):
##   godot --path . res://examples/mir_style/scenes/village.tscn -- --shot=out.png
##     [--night] [--frames=60] [--outfit=0..2] [--weapon=0..2] [--cast] [--attack]
##     [--cell=x,y] [--dir=0..7] [--ui=off] [--seq=N]  (N frames; --shot contains %03d)
##     [--walk=0..7 [--run]]  (keep stepping in that direction)
##     [--fight]  (a ghoul is placed next to the player, who keeps hitting it)

const TERRAIN := preload("res://examples/mir_style/assets/terrain.res")
const HERO := preload("res://examples/mir_style/assets/hero.res")
const GHOUL := preload("res://examples/mir_style/assets/ghoul.res")
const PROPS := {
	"W": preload("res://examples/mir_style/assets/well.res"),
	"L": preload("res://examples/mir_style/assets/lamp.res"),
	"R": preload("res://examples/mir_style/assets/rocks.res"),
	"-": preload("res://examples/mir_style/assets/fence.res"),
	"|": preload("res://examples/mir_style/assets/fence.res"),
}
## Buildings stand at 45 degrees: "se" = door facing down-right, "sw" =
## down-left. Each is an IsoSlicedProp, sorted strip by strip.
const BUILDINGS := {
	"H": preload("res://examples/mir_style/assets/house_se.res"),
	"J": preload("res://examples/mir_style/assets/house_sw.res"),
	"S": preload("res://examples/mir_style/assets/shop_se.res"),
	"D": preload("res://examples/mir_style/assets/shop_sw.res"),
}
## 'T' picks one of these per cell (two broadleaf trees, twice as often as the pine).
const TREES := [
	preload("res://examples/mir_style/assets/tree_a.res"),
	preload("res://examples/mir_style/assets/tree_b.res"),
	preload("res://examples/mir_style/assets/tree_a.res"),
	preload("res://examples/mir_style/assets/tree_b.res"),
	preload("res://examples/mir_style/assets/pine.res"),
]

## Ground: '.' grass  ',' dirt road  '#' cobblestone. Each character is one
## 48x32 cell; tiles come from 8x8-cell terrain sheets so they join up.
const GROUND := [
	"....................................",
	"....................................",
	"....................................",
	"....................................",
	"....................................",
	"....................................",
	"....................................",
	"....................................",
	"....................................",
	"...........##############...........",
	"...........##############...........",
	"...........##############...........",
	",,,,,,,,,,,##############,,,,,,,,,,,",
	",,,,,,,,,,,##############,,,,,,,,,,,",
	"...........##############...........",
	"...........##############...........",
	"...........##############...........",
	".................,,.................",
	".................,,.................",
	".................,,.................",
	".................,,.................",
	".................,,.................",
	".................,,.................",
	".................,,.................",
	".................,,.................",
	".................,,.................",
]

## Objects: T tree  H J house  S D shop (centre cell; H S face down-right,
## J D down-left; they block the cells under their footprint)
## W well  L lamp post  R rocks  - | fences  G monster spawn  P player start.
const OBJECTS := [
	"T  T  T  T  T  T  T  T  T  T  T  T  ",
	"                                    ",
	"T     T                        T   T",
	"                                    ",
	"    T                   T           ",
	"T                                  T",
	"        H       S         J     G   ",
	"T                                   ",
	"                                   T",
	"     R      L            L      T   ",
	"                                    ",
	"                                    ",
	"                  W                 ",
	"                                    ",
	"   R             P              G   ",
	"                                    ",
	"           L            L           ",
	"T --- ----                  D      T",
	" |        |                         ",
	" |        |             T         G ",
	"T|   G    |                      T T",
	" |        |  T        T             ",
	" |      G |                  T      ",
	"T|        |          R         G   T",
	"  --------                T         ",
	"T  T  T  T  T        T  T  T  T  T  ",
]

const SHEETS := {".": 0, ",": 1, "#": 2}   # layer order in the terrain manifest
const DAY := Color(1, 1, 1)
const NIGHT := Color(0.2, 0.24, 0.42)
const RESPAWN_TIME := 10.0

@onready var screen: RetroScreen = $RetroScreen
@onready var ground: TileMapLayer = $Ground
@onready var objects: Node2D = $World
@onready var hud: MirHud = $Hud

var world: MirWorld
var player: MirPlayer
var night := false
var _player_start := Vector2i.ZERO
var _spawns: Array[Vector2i] = []


## Render resolution of this example. Characters are ~90 px tall and map
## cells 48x32, the density of the 800x600 classics; the project default
## (640x360) would make everything twice as close.
const RESOLUTION := Vector2i(960, 540)


func _ready() -> void:
	_setup_window()
	RenderingServer.set_default_clear_color(Color(0.05, 0.07, 0.04))
	world = MirWorld.new(ground, Vector2i(GROUND[0].length(), GROUND.size()))
	_paint_ground()
	_place_objects()
	_spawn_player(_player_start)
	for c in _spawns:
		_spawn_ghoul(c)
	hud.add_message("欢迎来到边境村。", Color(1.0, 0.9, 0.6))
	hud.add_message("村外的腐尸越来越多了……", Color(0.9, 0.75, 0.6))
	_handle_cmdline()


func _setup_window() -> void:
	var win := get_window()
	win.content_scale_size = RESOLUTION
	if DisplayServer.get_name() == "headless" or OS.has_feature("editor_hint"):
		return
	# Largest integer multiple that fits on screen (integer scaling, crisp pixels).
	var usable := DisplayServer.screen_get_usable_rect(win.current_screen).size
	var k := maxi(1, mini(usable.x / RESOLUTION.x, (usable.y - 40) / RESOLUTION.y))
	if win.mode == Window.MODE_WINDOWED:
		win.size = RESOLUTION * k
		win.move_to_center()


func _paint_ground() -> void:
	for y in GROUND.size():
		for x in GROUND[y].length():
			var c := Vector2i(x, y)
			var sheet: int = SHEETS.get(GROUND[y][x], 0)
			ground.set_cell(c, 0, RetroIsoBaker.sheet_coords(TERRAIN, sheet, c))


func _place_objects() -> void:
	for y in OBJECTS.size():
		for x in OBJECTS[y].length():
			var ch: String = OBJECTS[y][x]
			var c := Vector2i(x, y)
			match ch:
				"P":
					_player_start = c
				"G":
					_spawns.append(c)
				"H", "J", "S", "D":
					_building(ch, c)
				"T":
					var t := IsoProp.new()
					t.sprite_set = TREES[(c.x * 7 + c.y * 3) % TREES.size()]
					t.position = world.cell_to_pos(c)
					objects.add_child(t)
					world.block(c)
				"W", "L", "R", "-", "|":
					var p := _prop(ch, c)
					if ch == "-":
						p.layer = "fence_h"
					elif ch == "|":
						p.layer = "fence_v"
					elif ch == "L":
						var light := RetroLight.new()
						light.position = Vector2(11, 0)
						light.radius = 120.0
						light.energy = 1.25
						light.color = Color(1.0, 0.78, 0.45)
						light.flicker = 0.15
						p.add_child(light)
					world.block(c)


func _prop(ch: String, c: Vector2i) -> IsoProp:
	var p := IsoProp.new()
	p.sprite_set = PROPS[ch]
	p.position = world.cell_to_pos(c)
	p.occlusion_fade = false
	objects.add_child(p)
	return p


## A diagonal building: drawn in cell-wide strips that each depth-sort at the
## footprint's front edge, blocking the cells it stands on; its lanterns
## (markers from the render) get lights.
func _building(ch: String, c: Vector2i) -> void:
	var b := IsoSlicedProp.new()
	b.sprite_set = BUILDINGS[ch]
	b.position = world.cell_to_pos(c)
	objects.add_child(b)
	for off in b.get_footprint_cells():
		world.block(c + off)
	var markers: Dictionary = b.sprite_set.meta.get("markers", {})
	for l in markers:
		for m in markers[l]:
			var light := RetroLight.new()
			var p: Vector3 = markers[l][m]
			light.position = Vector2(p.x, p.y)  # lights work on the ground plane
			light.radius = 110.0
			light.energy = 1.0
			light.color = Color(1.0, 0.55, 0.3)
			light.flicker = 0.12
			b.add_child(light)


func _spawn_player(c: Vector2i) -> void:
	player = MirPlayer.new()
	player.sprite_set = HERO
	player.display_name = "无名剑客"
	player.max_hp = 120
	player.attack_min = 9
	player.attack_max = 15
	player.add_to_group(IsoProp.TARGET_GROUP)  # makes trees and houses see-through
	objects.add_child(player)
	player.spawn(world, c)
	player.direction = 2
	var cam := Camera2D.new()
	player.add_child(cam)
	cam.make_current()
	var light := RetroLight.new()  # a small personal light for the night
	light.radius = 110.0
	light.energy = 0.6
	player.add_child(light)
	hud.bind_player(player)
	hud.watch_unit(player)
	player.died.connect(_on_player_died)
	for m in get_tree().get_nodes_in_group(&"mir_units"):
		if m is MirMonster:
			m.target = player


func _spawn_ghoul(c: Vector2i) -> void:
	if not world.is_free(c):
		get_tree().create_timer(2.0).timeout.connect(_spawn_ghoul.bind(c))
		return
	var m := MirMonster.new()
	m.sprite_set = GHOUL
	m.display_name = "腐尸"
	m.level = 3
	m.max_hp = 45
	m.attack_min = 3
	m.attack_max = 7
	m.move_speed = 0.7
	objects.add_child(m)
	m.spawn(world, c)
	m.direction = randi() % 8
	m.target = player
	hud.watch_unit(m)
	m.died.connect(func(_u, _k): get_tree().create_timer(RESPAWN_TIME).timeout.connect(_spawn_ghoul.bind(c)))


func _on_player_died(_u: MirUnit, _k: MirUnit) -> void:
	hud.add_message("你被击败了……三秒后在村中复活。", Color(1.0, 0.4, 0.3))
	await get_tree().create_timer(3.0).timeout
	var old := player
	_spawn_player(_player_start)
	old.queue_free()


func set_night(on: bool, time := 1.5) -> void:
	night = on
	var tw := create_tween()
	tw.tween_property(screen, "ambient", NIGHT if on else DAY, time)
	hud.add_message("夜幕降临。" if on else "天亮了。", Color(0.7, 0.8, 1.0))


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo:
		if e.keycode == KEY_N:
			set_night(not night)
		elif e.keycode == KEY_ESCAPE:
			get_tree().quit()


# ---------------------------------------------------------------------------
# screenshots for the tutorial
# ---------------------------------------------------------------------------

func _handle_cmdline() -> void:
	var o := {}
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		o[kv[0]] = kv[1] if kv.size() > 1 else "true"
	if not o.has("shot"):
		return
	seed(int(o.get("seed", "3")))
	if o.has("night"):
		night = true
		screen.ambient = NIGHT
	if o.has("cell"):
		var xy: PackedStringArray = o["cell"].split(",")
		world.release(player.cell, player)
		player.spawn(world, Vector2i(int(xy[0]), int(xy[1])))
	player.outfit = int(o.get("outfit", "0"))
	player.weapon = int(o.get("weapon", "0"))
	player.apply_look()
	player.direction = int(o.get("dir", "1"))
	if o.get("ui", "on") == "off":
		hud.visible = false
	var foe: MirMonster = null
	if o.has("fight"):
		for m in get_tree().get_nodes_in_group(&"mir_units"):
			if m is MirMonster:
				foe = m
				break
		world.release(foe.cell, foe)
		foe.spawn(world, player.cell + Vector2i(1, 0))
	var frames := int(o.get("frames", "60"))
	if o.has("walk"):
		_auto_walk(int(o["walk"]), o.has("run"), frames + int(o.get("seq", "0")) * 3)
	for i in frames:
		await get_tree().process_frame
		if foe and not foe.dead and i % 20 == 0 and not player.is_busy():
			var d := foe.cell - player.cell
			player.attack(MirUnit.dir_of(d))
		if o.has("cast") and i == 5:
			player._cast_at = player.position + Vector2(150, 40)
			player._want_cast = true
		if o.has("attack") and i == 5:
			player.attack(player.direction)
	await RenderingServer.frame_post_draw
	if o.has("seq"):
		for i in int(o["seq"]):
			get_viewport().get_texture().get_image().save_png(o["shot"] % i)
			for k in 3:
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
	else:
		get_viewport().get_texture().get_image().save_png(o["shot"])
	print("saved ", o["shot"])
	get_tree().quit()


func _auto_walk(dir: int, run: bool, frames: int) -> void:
	for i in frames:
		if not player._moving and not player.is_busy():
			player.step(dir, run)
		await get_tree().process_frame
