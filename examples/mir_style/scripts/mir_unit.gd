class_name MirUnit
extends IsoActor
## Base class of everything that walks: the player and the monsters.
##
## Movement is cell by cell in 8 directions, like the classic 2D MMOs: a
## walk step moves one cell and takes exactly one walk cycle; a run step
## moves two cells in one run cycle. Attacks hit whatever stands in the
## faced cell on the attack's [member hit_frame].

signal died(unit: MirUnit, killer: MirUnit)
signal damaged(unit: MirUnit, amount: int, source: MirUnit)

## Direction index (see IsoMath) -> neighbouring cell offset. On this
## 48x32 grid the diagonals are exactly the 45-degree ground directions.
const DIRS: Array[Vector2i] = [Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 1), Vector2i(-1, 1),
		Vector2i(-1, 0), Vector2i(-1, -1), Vector2i(0, -1), Vector2i(1, -1)]
const BUSY_ACTIONS: Array[StringName] = [&"attack", &"cast", &"hurt"]

@export var display_name := "Unit"
@export var level := 1
@export var max_hp := 50
@export var attack_min := 3
@export var attack_max := 6
## Frame of the attack / cast animation where the blow lands.
@export var hit_frame := 3
## Slower units (monsters) use < 1: scales walk speed and animation alike.
@export var move_speed := 1.0

var hp := 0
var cell := Vector2i.ZERO
var world: MirWorld
var dead := false

var _moving := false
var _from := Vector2.ZERO
var _to := Vector2.ZERO
var _t := 0.0
var _dur := 1.0
var _strike_cell := Vector2i.ZERO


static func dir_of(d: Vector2i) -> int:
	return DIRS.find(Vector2i(signi(d.x), signi(d.y)))


func _ready() -> void:
	super()
	# Soft see-through shadow (the classics), not the dungeon-style dither.
	shadow_mode = ShadowMode.TRANSLUCENT
	shadow_opacity = 0.42
	add_to_group(&"mir_units")
	frame_changed.connect(_on_frame)
	animation_finished.connect(_on_animation_finished)


## Places the unit on the map.
func spawn(w: MirWorld, c: Vector2i) -> void:
	world = w
	cell = c
	position = w.cell_to_pos(c)
	w.occupy(c, self)
	hp = max_hp
	play(&"idle")


func is_busy() -> bool:
	return dead or _moving or (playing and action in BUSY_ACTIONS)


## One walk step (or a two-cell run) in direction [param dir]. Returns false
## if the way is blocked or the unit is busy.
func step(dir: int, run := false) -> bool:
	if is_busy():
		return false
	var dest := cell
	for k in (2 if run else 1):
		if not world.is_free(dest + DIRS[dir]):
			break
		dest += DIRS[dir]
	if dest == cell:
		return false
	if run and dest == cell + DIRS[dir]:
		run = false  # only one free cell: walk it
	world.move_unit(self, cell, dest)
	cell = dest
	direction = dir
	var a: StringName = &"run" if run else &"walk"
	speed_scale = move_speed
	play(a, true)
	_dur = sprite_set.get_frame_count(a) / sprite_set.get_fps(a) / move_speed
	_from = position
	_to = world.cell_to_pos(dest)
	_t = 0.0
	_moving = true
	return true


## Steps towards a cell, sliding around obstacles (tries the neighbouring
## directions when the direct one is blocked).
func step_towards(target: Vector2i, run := false) -> bool:
	var d := target - cell
	if d == Vector2i.ZERO:
		return false
	var dir := dir_of(d)
	for off in [0, 1, -1, 2, -2]:
		if step(posmod(dir + off, 8), run):
			return true
	return false


## Swings at the cell in direction [param dir].
func attack(dir: int) -> void:
	if is_busy():
		return
	direction = dir
	_strike_cell = cell + DIRS[dir]
	speed_scale = 1.0
	play(&"attack", true)


func take_damage(amount: int, source: MirUnit) -> void:
	if dead:
		return
	hp = maxi(hp - amount, 0)
	damaged.emit(self, amount, source)
	var tw := create_tween()
	modulate = Color(1.6, 0.6, 0.6)
	tw.tween_property(self, "modulate", Color.WHITE, 0.25)
	if hp == 0:
		die(source)
	elif not _moving and not (playing and action in [&"attack", &"cast"]):
		if source:
			direction = dir_of(source.cell - cell)
		play(&"hurt", true)


func die(killer: MirUnit) -> void:
	dead = true
	_moving = false
	world.release(cell, self)
	speed_scale = 1.0
	play(&"die", true)
	died.emit(self, killer)


func _process(delta: float) -> void:
	super(delta)  # IsoActor: advance the animation
	if _moving:
		_t += delta
		position = _from.lerp(_to, minf(_t / _dur, 1.0))
		if _t >= _dur:
			_moving = false
			_arrived()
	if not dead and not is_busy():
		_think(delta)
	if not dead and not _moving and action in [&"walk", &"run"]:
		play(&"idle")


## Called every frame while the unit is free to act: player input, AI.
func _think(_delta: float) -> void:
	pass


## Called when a step ends (before _think), e.g. to pick up items.
func _arrived() -> void:
	pass


## Called on the cast animation's hit frame.
func _release_spell() -> void:
	pass


func _on_frame(f: int) -> void:
	if f != hit_frame:
		return
	if action == &"attack":
		var t := world.unit_at(_strike_cell) as MirUnit
		if t and t != self and not t.dead:
			t.take_damage(randi_range(attack_min, attack_max), self)
	elif action == &"cast":
		_release_spell()


func _on_animation_finished(a: StringName) -> void:
	if a in BUSY_ACTIONS and not dead:
		play(&"idle")
