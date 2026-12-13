class_name MirGroundItem
extends IsoProp
## Gold lying on the ground. The HUD shows its name; the player picks it up
## by stepping on its cell.

const GOLD := preload("res://examples/mir_style/assets/gold.res")

var amount := 10


func _init() -> void:
	sprite_set = GOLD
	occlusion_fade = false
	add_to_group(&"mir_items")


func label() -> String:
	return "金币 %d" % amount


func place(w: MirWorld, c: Vector2i, parent: Node) -> void:
	var old := w.items.get(c) as MirGroundItem
	if old:  # stack onto gold already lying there
		old.amount += amount
		queue_free()
		return
	w.items[c] = self
	position = w.cell_to_pos(c)
	parent.add_child(self)
