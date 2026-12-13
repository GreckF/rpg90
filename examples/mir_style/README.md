# 传奇式 2D 网游示例：边境村

运行：`godot --path . res://examples/mir_style/scenes/village.tscn`

教程（中文）：[docs/TUTORIAL_MIR.md](../../docs/TUTORIAL_MIR.md)

重新生成素材：

```bash
python examples/mir_style/blender/make_mir_assets.py   # 需要 bpy 或 Blender
GODOT=/path/to/godot ./examples/mir_style/bake.sh
```

本示例借鉴的是一类游戏共有的画面和玩法（斜俯视、按格移动、纸娃娃换装），
地图、角色、UI 和美术均为原创。
