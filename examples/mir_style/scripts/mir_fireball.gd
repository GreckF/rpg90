class_name MirFireball
extends Node2D
## A fireball: palette-cycled additive orb, ember trail, and a moving light
## (which is what makes spells look great at night). Flies along the ground
## (the node sits on the ground for sorting and lighting; the orb is drawn
## at chest height) and explodes on the first unit in its cell.

const HEIGHT := 50.0
const SPEED := 230.0  # ground pixels / second

var caster: MirUnit
var world: MirWorld
var target := Vector2.ZERO
var damage_min := 10
var damage_max := 20

var _dir := Vector2.ZERO
var _travel := 0.0
var _orb: RetroCycleSprite
var _light: RetroLight
var _trail: CPUParticles2D


func _ready() -> void:
	var g := IsoMath.screen_to_ground(target - position)
	_travel = g.length()
	_dir = g.normalized() if _travel > 0.01 else Vector2.RIGHT
	z_index = 1

	var screen := get_tree().get_first_node_in_group(&"retro_screen") as RetroScreen
	_orb = RetroCycleSprite.new()
	_orb.texture = RetroCycleSprite.make_orb_texture(14, randi())
	_orb.palette = screen.palette if screen else null
	_orb.range_name = "fire"
	_orb.additive = true
	_orb.mirror = true
	_orb.cycle_speed = 30.0
	_orb.position = Vector2(0, -HEIGHT)
	add_child(_orb)

	_trail = _make_particles(24, 0.35, 10.0, Color(1.0, 0.55, 0.15))
	_trail.position = _orb.position
	add_child(_trail)

	_light = RetroLight.new()
	_light.radius = 90.0
	_light.energy = 1.1
	_light.color = Color(1.0, 0.6, 0.3)
	_light.flicker = 0.3
	add_child(_light)


func _process(delta: float) -> void:
	var step := minf(SPEED * delta, _travel)
	_travel -= step
	position += IsoMath.ground_to_screen(_dir * step)
	var c := world.pos_to_cell(position)
	var hit := world.unit_at(c) as MirUnit
	if (hit and hit != caster and not hit.dead) or _travel <= 0.0 or not world.in_bounds(c):
		if hit and hit != caster and not hit.dead:
			hit.take_damage(randi_range(damage_min, damage_max), caster)
		_explode()


func _explode() -> void:
	set_process(false)
	_orb.queue_free()
	_trail.emitting = false
	var burst := _make_particles(40, 0.5, 60.0, Color(1.0, 0.7, 0.25))
	burst.position = Vector2(0, -HEIGHT)
	burst.one_shot = true
	burst.explosiveness = 1.0
	add_child(burst)
	burst.emitting = true
	var tw := create_tween()
	_light.energy = 1.8
	_light.radius = 120.0
	tw.tween_property(_light, "energy", 0.0, 0.5)
	tw.tween_interval(0.3)
	tw.tween_callback(queue_free)


func _make_particles(amount: int, life: float, speed: float, color: Color) -> CPUParticles2D:
	var p := CPUParticles2D.new()
	p.amount = amount
	p.lifetime = life
	p.local_coords = false
	p.direction = Vector2(0, -1)
	p.spread = 180.0
	p.initial_velocity_min = speed * 0.3
	p.initial_velocity_max = speed
	p.gravity = Vector2(0, -20)
	p.scale_amount_min = 1.0
	p.scale_amount_max = 2.0
	var grad := Gradient.new()
	grad.set_color(0, color)
	grad.set_color(1, Color(0.5, 0.1, 0.02, 0.0))
	p.color_ramp = grad
	var m := CanvasItemMaterial.new()
	m.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD  # glows; the palette pass keeps it in range
	p.material = m
	return p
