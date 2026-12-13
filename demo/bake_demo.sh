#!/usr/bin/env bash
# Bakes demo/renders (from demo/blender/make_demo_assets.py) into demo/assets.
#   GODOT=/path/to/godot ./demo/bake_demo.sh
set -euo pipefail
cd "$(dirname "$0")/.."
GODOT="${GODOT:-godot}"
CLI=(--headless --path . --script res://addons/retro_iso/cli/retro_iso_cli.gd --)
R=demo/renders

# 1. Palettes: the two shipped ones, plus one cut from the demo's own renders
#    (keeping ashen256's fire ramp for palette cycling).
for p in ashen256 crypt32; do
  "$GODOT" "${CLI[@]}" palette --in res://addons/retro_iso/palettes/$p.gpl --out res://demo/assets/$p.res
done
"$GODOT" "${CLI[@]}" palette-from --manifest $R/knight/manifest.json,$R/tiles/manifest.json,$R/pillar/manifest.json,$R/barrel/manifest.json,$R/brazier/manifest.json \
  --colors 256 --reserve res://addons/retro_iso/palettes/ashen256.gpl:fire --out res://demo/assets/demo_auto.res

# 2. Sprites and tiles, quantised to that palette.
PAL=res://demo/assets/demo_auto.res
"$GODOT" "${CLI[@]}" bake-sprites --manifest $R/knight/manifest.json --palette $PAL --out res://demo/assets/knight.res
"$GODOT" "${CLI[@]}" bake-tiles   --manifest $R/tiles/manifest.json  --palette $PAL --out res://demo/assets/floor_tiles.res --dither ordered --dither-strength 0.6
for p in pillar barrel brazier; do
  "$GODOT" "${CLI[@]}" bake-sprites --manifest $R/$p/manifest.json --palette $PAL --out res://demo/assets/$p.res
done
