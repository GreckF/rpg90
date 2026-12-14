#!/usr/bin/env bash
# Bakes examples/mir_style/renders (from blender/make_mir_assets.py) into
# examples/mir_style/assets.     GODOT=/path/to/godot ./examples/mir_style/bake.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
GODOT="${GODOT:-godot}"
CLI=(--headless --path . --script res://addons/retro_iso/cli/retro_iso_cli.gd --)
R=examples/mir_style/renders
A=res://examples/mir_style/assets

# 1. One palette for the whole village, cut from every render, keeping the
#    fire ramp of ashen256 for the fireball's palette cycling. --tint adds the
#    renders darkened by the night ambient (and a half-lit step) to the sample,
#    so the palette also has the blue-grey tones night lighting produces.
#    --weight: ~2600 character frames would otherwise outvote the 3 terrain
#    sheets and the few building/tree images, yet those fill most of the screen.
MANIFESTS=$(ls $R/*/manifest.json | paste -sd, -)
"$GODOT" "${CLI[@]}" palette-from --manifest "$MANIFESTS" --colors 256 \
  --reserve res://addons/retro_iso/palettes/ashen256.gpl:fire \
  --tint "0.2,0.24,0.42;0.55,0.55,0.7" --weight terrain:12,house:3,shop:3,tree:3,pine:3 --out $A/mir_auto.res
PAL=$A/mir_auto.res

# 2. Characters: every layer (outfits, hair, weapons, shadow) in one set each.
#    --matte 000000 --alpha 0.3: soft edges are darkened before the alpha cut,
#    giving the thin dark outline of sprites rendered on black and colour-keyed.
CHAR=(--palette $PAL --matte 000000 --alpha 0.3)
"$GODOT" "${CLI[@]}" bake-sprites --manifest $R/hero/manifest.json  "${CHAR[@]}" --out $A/hero.res
"$GODOT" "${CLI[@]}" bake-sprites --manifest $R/ghoul/manifest.json "${CHAR[@]}" --out $A/ghoul.res

# 3. Scenery (buildings, trees) with the characters' dark matte edge, so
#    everything rendered in 3D shares one outline. Then the small props.
for p in house_se house_sw shop_se shop_sw tree_a tree_b pine; do
  "$GODOT" "${CLI[@]}" bake-sprites --manifest $R/$p/manifest.json "${CHAR[@]}" --out $A/$p.res
done
for p in well lamp rocks gold fence; do
  "$GODOT" "${CLI[@]}" bake-sprites --manifest $R/$p/manifest.json --palette $PAL --out $A/$p.res
done

# 4. Terrain: three 8x8-cell sheets sliced into a 48x32 rectangular TileSet.
"$GODOT" "${CLI[@]}" bake-tiles --manifest $R/terrain/manifest.json --palette $PAL \
  --shape square --slice 8x8 --dither ordered --dither-strength 0.5 --out $A/terrain.res
