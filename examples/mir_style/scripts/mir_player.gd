class_name MirPlayer
extends MirUnit
## The player: classic 2D-MMO mouse controls and a paperdoll look.
##
##   Left mouse (hold)          walk towards the cursor; on a monster: attack it
##   Right mouse (hold)         run towards the cursor (two cells per step)
##   Shift + left mouse         attack in place towards the cursor
##   1                          fireball at the cursor (costs MP)
##   2 / 3 / 4                  change outfit / weapon / toggle hair

signal stats_changed
signal message(text: String, color: Color)

## Whole-outfit layers: exactly one is visible. Weapon layers likewise.
const OUTFITS: Array[String] = ["armor", "robe", "naked"]
const OUTFIT_NAMES: Array[String] = ["青铜战甲", "法师长袍", "布衣"]
const WEAPONS: Array[String] = ["sword", "staff", ""]
const WEAPON_NAMES: Array[String] = ["巨剑", "法杖", "空手"]
const FIREBALL_COST := 8

@export var max_mp := 60
@export var spell_min := 14
@export var spell_max := 24

var mp := 0
var experience := 0
var gold := 0
var outfit := 0
var weapon := 0
var show_hair := true

var _want_cast := false
var _cast_at := Vector2.ZERO
var _regen := 0.0


func _ready() -> void:
	super()
	mp = max_mp
	apply_look()


func exp_to_next() -> int:
	return 60 * level


## The paperdoll: hide every outfit and weapon layer except the chosen ones.
func apply_look() -> void:
	var hidden := PackedStringArray()
	for i in OUTFITS.size():
		if i != outfit:
			hidden.append(OUTFITS[i])
	for i in WEAPONS.size():
		if i != weapon and WEAPONS[i] != "":
			hidden.append(WEAPONS[i])
	if not show_hair:
		hidden.append("hair")
	hidden_layers = hidden


func _unhandled_input(e: InputEvent) -> void:
	if dead or not (e is InputEventKey and e.pressed and not e.echo):
		return
	match e.keycode:
		KEY_1:
			_want_cast = true
			var t := world.unit_under(get_global_mouse_position(), self) as MirUnit
			_cast_at = t.position if t else get_global_mouse_position()
		KEY_2:
			outfit = (outfit + 1) % OUTFITS.size()
			apply_look()
			message.emit("换上了%s" % OUTFIT_NAMES[outfit], Color(0.8, 0.9, 1.0))
		KEY_3:
			weapon = (weapon + 1) % WEAPONS.size()
			apply_look()
			message.emit("装备了%s" % WEAPON_NAMES[weapon], Color(0.8, 0.9, 1.0))
		KEY_4:
			show_hair = not show_hair
			apply_look()


func _process(delta: float) -> void:
	super(delta)
	if dead:
		return
	# Slow regeneration, like resting in town.
	_regen += delta
	if _regen >= 2.0:
		_regen = 0.0
		hp = mini(hp + 1, max_hp)
		mp = mini(mp + 2, max_mp)
		stats_changed.emit()


func _think(_delta: float) -> void:
	if _want_cast:
		_want_cast = false
		if mp < FIREBALL_COST:
			message.emit("魔法值不足", Color(0.6, 0.7, 1.0))
		else:
			face(_cast_at - position)
			play(&"cast", true)
			return
	var mouse := get_global_mouse_position()
	var lmb := Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)
	var rmb := Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT)
	if lmb and Input.is_key_pressed(KEY_SHIFT):
		attack(IsoMath.direction_index(mouse - position, 8))
		return
	if lmb:
		var enemy := world.unit_under(mouse, self) as MirUnit
		if enemy:
			var d := enemy.cell - cell
			if MirWorld.chebyshev(d) == 1:
				attack(MirUnit.dir_of(d))
			else:
				step_towards(enemy.cell)
			return
	if (lmb or rmb) and world.pos_to_cell(mouse) != cell:
		var dir := IsoMath.direction_index(mouse - position, 8)
		if not step(dir, rmb):
			# Slide along obstacles like the classics do.
			step(posmod(dir + 1, 8), rmb) or step(posmod(dir - 1, 8), rmb)


func _release_spell() -> void:
	mp -= FIREBALL_COST
	stats_changed.emit()
	var fb := MirFireball.new()
	fb.caster = self
	fb.world = world
	fb.damage_min = spell_min
	fb.damage_max = spell_max
	fb.position = position
	fb.target = _cast_at
	get_parent().add_child(fb)


func _arrived() -> void:
	var item := world.items.get(cell) as MirGroundItem
	if item:
		gold += item.amount
		world.items.erase(cell)
		item.queue_free()
		message.emit("拾取了 %d 金币" % item.amount, Color(1.0, 0.85, 0.3))
		stats_changed.emit()


func gain_exp(amount: int) -> void:
	experience += amount
	message.emit("获得经验 %d" % amount, Color(0.75, 1.0, 0.6))
	while experience >= exp_to_next():
		experience -= exp_to_next()
		level += 1
		max_hp += 15
		max_mp += 8
		attack_min += 2
		attack_max += 3
		hp = max_hp
		mp = max_mp
		message.emit("等级提升！当前等级 %d" % level, Color(1.0, 0.9, 0.4))
		var s := get_tree().get_first_node_in_group(&"retro_screen") as RetroScreen
		if s:
			s.flash(Color(1.0, 0.85, 0.4), 0.45, 0.6)
	stats_changed.emit()


func take_damage(amount: int, source: MirUnit) -> void:
	super(amount, source)
	stats_changed.emit()
