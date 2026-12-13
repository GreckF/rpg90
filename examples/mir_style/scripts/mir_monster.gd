class_name MirMonster
extends MirUnit
## A simple field monster: wanders near home, chases and attacks the player
## when it comes close, leaves gold when it dies and fades away.

@export var aggro_range := 6
@export var leash_range := 10
@export var exp_reward := 30
@export var gold_min := 5
@export var gold_max := 30
@export var attack_cooldown := 1.6

var target: MirUnit
var home := Vector2i.ZERO
var _cool := 0.0
var _wait := 0.0


func spawn(w: MirWorld, c: Vector2i) -> void:
	super(w, c)
	home = c
	_wait = randf_range(0.5, 3.0)


func _process(delta: float) -> void:
	_cool -= delta
	super(delta)


func _think(delta: float) -> void:
	if target and not target.dead and MirWorld.chebyshev(target.cell - cell) <= aggro_range \
			and MirWorld.chebyshev(cell - home) <= leash_range:
		var d := target.cell - cell
		if MirWorld.chebyshev(d) == 1:
			if _cool <= 0.0:
				attack(MirUnit.dir_of(d))
				_cool = attack_cooldown
			else:
				direction = MirUnit.dir_of(d)
		else:
			step_towards(target.cell)
		return
	# Wander: a step now and then, drifting back home.
	_wait -= delta
	if _wait <= 0.0:
		_wait = randf_range(1.5, 4.0)
		if MirWorld.chebyshev(cell - home) > 3:
			step_towards(home)
		else:
			step(randi() % 8)


func die(killer: MirUnit) -> void:
	super(killer)
	if killer is MirPlayer:
		(killer as MirPlayer).gain_exp(exp_reward)
	var g := MirGroundItem.new()
	g.amount = randi_range(gold_min, gold_max)
	g.place(world, cell, get_parent())


func _on_animation_finished(a: StringName) -> void:
	super(a)
	if a == &"die":
		# Lie there a moment, then dissolve with a screen-door fade.
		var tw := create_tween()
		tw.tween_interval(3.0)
		tw.tween_property(self, "fade", 1.0, 1.2)
		tw.tween_callback(queue_free)
