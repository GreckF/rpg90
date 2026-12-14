extends SceneTree
## Headless test suite:
##   godot --headless --path . --script res://tests/run_tests.gd

var failures := 0
var checks := 0


func check(cond: bool, what: String) -> void:
	checks += 1
	if not cond:
		failures += 1
		printerr("FAIL: ", what)


func _init() -> void:
	test_iso_math()
	test_palette_parsing()
	test_lut_matches_exact()
	test_median_cut()
	test_baker()
	test_sliced_tiles()
	test_sliced_prop()
	test_ground_squash()
	test_actor()
	print("%d checks, %d failures" % [checks, failures])
	quit(1 if failures else 0)


func test_iso_math() -> void:
	# 8 directions: 0=E, 2=S (towards camera), 4=W, 6=N in screen space.
	check(IsoMath.direction_index(Vector2(1, 0), 8) == 0, "east")
	check(IsoMath.direction_index(Vector2(0, 1), 8) == 2, "south")
	check(IsoMath.direction_index(Vector2(-1, 0), 8) == 4, "west")
	check(IsoMath.direction_index(Vector2(0, -1), 8) == 6, "north")
	# A 2:1 screen diagonal is a 45 deg ground diagonal.
	check(IsoMath.direction_index(Vector2(2, 1), 8) == 1, "iso diagonal SE")
	for i in 16:
		check(IsoMath.direction_index(IsoMath.direction_vector(i, 16), 16) == i, "roundtrip dir %d" % i)
	var p := Vector2(3, 5)
	check(IsoMath.screen_to_map(IsoMath.map_to_screen(p)).is_equal_approx(p), "map roundtrip")
	check(IsoMath.map_to_screen(Vector2(1, 0)) == Vector2(32, 16), "map +x is down-right")
	check(IsoMath.map_to_screen(Vector2(0, 1)) == Vector2(-32, 16), "map +y is down-left")


func test_palette_parsing() -> void:
	var pal := RetroPalette.load_from_file("res://addons/retro_iso/palettes/ashen256.gpl")
	check(pal != null and pal.size() == 256, "gpl parses 256 colours")
	check(pal.get_range("fire") == Vector2i(240, 16), "gpl range comment parsed")
	check(pal.colors[0] == Color.BLACK, "index 0 black")
	var tmp := "user://_t.hex"
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	f.store_string("ff0000\n#00ff00\n0000ff\n")
	f.close()
	var hx := RetroPalette.load_from_file(tmp)
	check(hx.size() == 3 and hx.colors[1] == Color(0, 1, 0), "hex parses")
	var imported = load("res://addons/retro_iso/palettes/crypt32.gpl")
	if imported != null:  # only after the editor has imported it
		check(imported is RetroPalette and imported.has_lut(), "importer gives baked RetroPalette")


func test_lut_matches_exact() -> void:
	var pal := RetroPalette.load_from_file("res://addons/retro_iso/palettes/crypt32.gpl")
	pal.lut_size = 64
	pal.bake_lut()
	var rng := RandomNumberGenerator.new()
	rng.seed = 3
	var same := 0
	for i in 400:
		var c := Color(rng.randf(), rng.randf(), rng.randf())
		if pal.lookup_index(c) == pal.nearest_index(c):
			same += 1
		else:
			# A miss must be a near-tie: almost as close as the true nearest.
			check(_dist(c, pal.colors[pal.lookup_index(c)]) - _dist(c, pal.colors[pal.nearest_index(c)]) < 12.0, "LUT near-tie only")
	check(same > 360, "LUT agrees with exact search (%d/400)" % same)
	var img := Image.create(8, 8, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.5, 0.3, 0.2, 1))
	pal.quantize_image(img, RetroPalette.Dither.FLOYD_STEINBERG)
	check(img.get_pixel(3, 3) in Array(pal.colors).map(func(c): return Color(c.r, c.g, c.b, 1)), "quantised pixel is a palette colour")


func _dist(a: Color, b: Color) -> float:
	return sqrt(RetroPalette.color_distance_sq(a.r * 255, a.g * 255, a.b * 255, b.r * 255, b.g * 255, b.b * 255))


func test_median_cut() -> void:
	var img := Image.create(16, 16, false, Image.FORMAT_RGBA8)
	for y in 16:
		for x in 16:
			img.set_pixel(x, y, Color(x / 15.0, y / 15.0, 0.5, 1))
	var pal := RetroPalette.from_images([img], 16, PackedColorArray([Color.BLACK]))
	check(pal.size() == 16, "median cut gives requested count (%d)" % pal.size())
	check(pal.colors[0] == Color.BLACK, "reserved colour kept first")
	# Tinting adds dark copies of the sample, so the palette gains dark tones.
	var bright := Image.create(16, 16, false, Image.FORMAT_RGBA8)
	bright.fill(Color(0.9, 0.8, 0.6))
	bright.fill_rect(Rect2i(0, 0, 8, 16), Color(0.6, 0.9, 0.7))
	var plain := RetroPalette.from_images([bright], 8, PackedColorArray([Color.BLACK]))
	var tinted := RetroPalette.from_images([bright], 8, PackedColorArray([Color.BLACK]), PackedColorArray([Color(0.2, 0.24, 0.42)]))
	var darkest := func(p: RetroPalette) -> float:
		var lo := 1.0
		for c in p.colors.slice(1):
			lo = minf(lo, c.get_luminance())
		return lo
	check(darkest.call(plain) > 0.5 and darkest.call(tinted) < 0.3, "tint adds night tones to the palette")


func test_baker() -> void:
	# Synthetic 2-direction manifest with a body layer and a shadow pass.
	var dir := OS.get_user_data_dir().path_join("_bake_test")
	DirAccess.make_dir_recursive_absolute(dir)
	var m := {
		"format": "retro_iso_manifest", "version": 1, "frame_size": [16, 16], "anchor": [8, 12],
		"directions": 2, "layers": ["body"], "shadow": true,
		"actions": [{"name": "idle", "frames": 2, "fps": 4, "loop": true}],
		"footprints": {"body": [[-4, 0], [0, 2], [4, 0], [0, -2]]},
		"markers": {"body": {"lamp": [1, 2, 3]}},
	}
	for layer in ["body", "_shadow"]:
		for d in 2:
			for f in 2:
				var p := dir.path_join("%s/idle/d%02d_f%03d.png" % [layer, d, f])
				DirAccess.make_dir_recursive_absolute(p.get_base_dir())
				var img := Image.create(16, 16, false, Image.FORMAT_RGBA8)
				img.fill_rect(Rect2i(4 + d, 2, 6, 10), Color(0.8, 0.4, 0.2, 0.9 if f == 0 else 0.3))
				img.save_png(p)
	var mf := FileAccess.open(dir.path_join("manifest.json"), FileAccess.WRITE)
	mf.store_string(JSON.stringify(m))
	mf.close()
	var pal := RetroPalette.load_from_file("res://addons/retro_iso/palettes/ashen256.gpl")
	var s := RetroIsoBaker.bake_sprite_set(dir.path_join("manifest.json"), pal)
	check(s != null, "bake succeeds")
	_baked = s
	check(s.meta.get("footprints", {}).get("body", PackedVector2Array()).size() == 4, "footprint copied to meta")
	check(s.meta.get("markers", {}).get("body", {}).get("lamp") == Vector3(1, 2, 3), "marker copied to meta")
	var out := {}
	check(s.get_frame("body", &"idle", 1, 0, out), "frame exists")
	check(out["region"].size == Vector2(6, 10), "frame trimmed to opaque bounds")
	check(out["offset"] == Vector2(5, 2) - Vector2(8, 12), "offset relative to anchor")
	check(not s.get_frame("body", &"idle", 1, 1, out), "alpha below threshold -> empty frame")
	check(s.get_frame(IsoSpriteSet.SHADOW_LAYER, &"idle", 0, 1, out), "shadow kept at low alpha")
	# Matte: a half-transparent edge pixel is kept and darkened towards black.
	var edge := Image.create(2, 1, false, Image.FORMAT_RGBA8)
	edge.set_pixel(0, 0, Color(1, 1, 1, 1))
	edge.set_pixel(1, 0, Color(1, 1, 1, 0.4))
	var mo := RetroIsoBaker._opts({"alpha_threshold": 0.3, "matte": Color.BLACK, "quantize": false})
	var me := RetroIsoBaker.process_color_frame(edge, null, mo)
	check(me.get_pixel(0, 0).r > 0.99 and me.get_pixel(1, 0).a == 1.0 and me.get_pixel(1, 0).r < 0.45, "matte darkens soft edges")
	check(ResourceSaver.save(s, "user://_bake_test.res") == OK, "saves")
	var re: IsoSpriteSet = ResourceLoader.load("user://_bake_test.res", "", ResourceLoader.CACHE_MODE_IGNORE)
	check(re.pages[0].get_image() != null and re.pages[0].get_width() > 0, "atlas survives save/load")


var _baked: IsoSpriteSet


func test_sliced_prop() -> void:
	var diamond := PackedVector2Array([Vector2(-4, 0), Vector2(0, 2), Vector2(4, 0), Vector2(0, -2)])
	check(is_equal_approx(IsoSlicedProp.front_y(diamond, -4, -2), 1.0), "front_y follows the near edge")
	check(is_equal_approx(IsoSlicedProp.front_y(diamond, -1, 1), 2.0), "front_y takes the column's front corner")
	check(is_equal_approx(IsoSlicedProp.front_y(diamond, 6, 8), 0.0), "front_y outside = nearest edge")
	var big := PackedVector2Array([Vector2(-60, 0), Vector2(0, 40), Vector2(60, 0), Vector2(0, -40)])
	var b := IsoSlicedProp.new()
	b.footprint = big
	var cells := b.get_footprint_cells()
	check(cells.size() == 5 and Vector2i(1, 0) in cells and Vector2i(0, 1) in cells and not Vector2i(1, 1) in cells, "footprint cells %s" % [cells])
	if _baked:
		b.footprint = diamond
		b.strip_width = 4.0
		b.strip_phase = 0.0
		b.sprite_set = _baked
		b.layer = "body"
		b.action = &"idle"
		b._rebuild()
		check(b._strips.size() == 2, "frame cut into strips at the strip grid (%d)" % b._strips.size())
		if b._strips.size() == 2:
			check(b._strips[0].position.y == 2.0 and b._strips[1].position.y == 2.0, "strips sit at the front edge")
			check(b._strips[0].src.size.x + b._strips[1].src.size.x == 6.0, "strips cover the frame")
		b.free()


func test_sliced_tiles() -> void:
	# Two 32x16 "sheets" sliced 2x2 into 16x8 rectangular (oblique) tiles.
	var dir := OS.get_user_data_dir().path_join("_tiles_test")
	var m := {
		"format": "retro_iso_manifest", "version": 1, "frame_size": [32, 16], "anchor": [16, 8],
		"directions": 1, "layers": ["grass", "road"], "shadow": false, "prop_azimuth": 0.0,
		"actions": [{"name": "static", "frames": 1, "fps": 1, "loop": true}],
	}
	for i in 2:
		var p := dir.path_join("%s/static/d00_f000.png" % m["layers"][i])
		DirAccess.make_dir_recursive_absolute(p.get_base_dir())
		var img := Image.create(32, 16, false, Image.FORMAT_RGBA8)
		img.fill(Color(0.2, 0.6, 0.2) if i == 0 else Color(0.6, 0.4, 0.2))
		img.save_png(p)
	var mf := FileAccess.open(dir.path_join("manifest.json"), FileAccess.WRITE)
	mf.store_string(JSON.stringify(m))
	mf.close()
	var ts := RetroIsoBaker.bake_tileset(dir.path_join("manifest.json"), null, {"slice": Vector2i(2, 2), "quantize": false})
	check(ts != null and ts.tile_shape == TileSet.TILE_SHAPE_SQUARE, "prop_azimuth 0 -> square tiles")
	check(ts.tile_size == Vector2i(16, 8), "tile size = sheet / slice")
	var src := ts.get_source(0) as TileSetAtlasSource
	check(src.get_tiles_count() == 8, "2 sheets x 2x2 tiles")
	check(RetroIsoBaker.sheet_coords(ts, 1, Vector2i(3, -1)) == Vector2i(1, 3), "sheet_coords wraps cells into the sheet")
	check(src.has_tile(RetroIsoBaker.sheet_coords(ts, 1, Vector2i(5, 4))), "sheet_coords hits a real tile")


func test_ground_squash() -> void:
	var old := IsoMath.ground_squash
	IsoMath.ground_squash = IsoMath.squash_for_elevation(rad_to_deg(asin(2.0 / 3.0)))
	check(is_equal_approx(IsoMath.ground_squash, 2.0 / 3.0), "squash = sin(elevation)")
	var g := Vector2(30, -12)
	check(IsoMath.screen_to_ground(IsoMath.ground_to_screen(g)).is_equal_approx(g), "ground roundtrip with oblique squash")
	check(is_equal_approx(IsoMath.ground_distance(Vector2.ZERO, Vector2(0, 32)), 48.0), "32 px down = 48 ground px at 2/3")
	IsoMath.ground_squash = old


func test_actor() -> void:
	var a := IsoActor.new()
	a.sprite_set = load("res://demo/assets/knight.res")
	root.add_child(a)
	a.play(&"attack")
	var finished := [false]
	a.animation_finished.connect(func(_x): finished[0] = true)
	for i in 120:
		a._process(1.0 / 60.0)
	check(finished[0] and a.frame == 7 and not a.playing, "one-shot attack finishes on last frame")
	a.play(&"walk")
	for i in 600:
		a._process(1.0 / 60.0)
	check(a.playing and a.frame < 8, "walk loops")
	a.face(Vector2(-1, 0))
	check(a.direction == 4, "face west")
	a.set_layer_visible("axe", false)
	check(not a.is_layer_visible("axe"), "paperdoll hide")
	a.queue_free()
