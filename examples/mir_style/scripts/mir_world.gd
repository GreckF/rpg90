class_name MirWorld
extends RefCounted
## The map grid of the example: which cells are walkable, who stands where,
## what lies on the ground. Like the classic 2D MMOs, every unit occupies
## exactly one cell, and moving reserves the destination cell immediately.

var ground: TileMapLayer
var size: Vector2i
var blocked := {}   # Vector2i -> true   (props, houses, map edge)
var units := {}     # Vector2i -> MirUnit
var items := {}     # Vector2i -> MirGroundItem


func _init(ground_layer: TileMapLayer, map_size: Vector2i) -> void:
	ground = ground_layer
	size = map_size


## Centre of a cell = where a unit's feet stand.
func cell_to_pos(c: Vector2i) -> Vector2:
	return ground.map_to_local(c)


func pos_to_cell(p: Vector2) -> Vector2i:
	return ground.local_to_map(p)


func in_bounds(c: Vector2i) -> bool:
	return c.x >= 0 and c.y >= 0 and c.x < size.x and c.y < size.y


func is_free(c: Vector2i) -> bool:
	return in_bounds(c) and not blocked.has(c) and not units.has(c)


func block(c: Vector2i) -> void:
	blocked[c] = true


func occupy(c: Vector2i, u: Object) -> void:
	units[c] = u


func release(c: Vector2i, u: Object) -> void:
	if units.get(c) == u:
		units.erase(c)


func move_unit(u: Object, from: Vector2i, to: Vector2i) -> void:
	release(from, u)
	occupy(to, u)


func unit_at(c: Vector2i) -> Object:
	return units.get(c)


## The living unit whose *sprite* is under screen point p (clicking a body,
## not only its feet), nearest first. Excludes [param except].
func unit_under(p: Vector2, except: Object = null) -> Object:
	var best: Object = null
	var best_d := INF
	for u in units.values():
		if u == except or u.dead:
			continue
		var r := Rect2(u.position + Vector2(-22, -96), Vector2(44, 100))
		if r.has_point(p):
			var d: float = p.distance_squared_to(u.position + Vector2(0, -45))
			if d < best_d:
				best_d = d
				best = u
	return best


static func chebyshev(d: Vector2i) -> int:
	return maxi(absi(d.x), absi(d.y))
