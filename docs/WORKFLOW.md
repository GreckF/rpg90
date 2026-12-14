# RetroIso 工作流

这份文档按顺序介绍：Blender 建模 → 渲染 → 调色板 → 烘焙 → 场景搭建 → 代码。每一节都会说明当年为什么这么做，方便你判断哪些规则可以改。

---

## 0. 坐标约定（全插件统一）

| 概念 | 约定 |
|---|---|
| 投影 | 正交，仰角 30°，地面菱形比例 2:1 |
| 尺度 | 1 个 Blender 单位 = 1 块地砖 = 屏幕上 64×32 像素（`pixels_per_unit = 32·√2 ≈ 45.25`） |
| 地图轴 | 地图 +x 指向屏幕右下，+y 指向屏幕左下（TileSet 布局 `DIAMOND_DOWN`） |
| 方向编号 | N 方向中第 i 个 = 在**地面上**从屏幕右方起顺时针转 i·360/N 度。8 方向时 0=东，2=南（朝向镜头），4=西，6=北 |
| 节点原点 | 精灵节点的 position = 角色脚底（地面锚点），放进 `y_sort_enabled` 的父节点即可得到正确的前后遮挡 |

`IsoMath.direction_index(screen_vec, n)` 会先把屏幕向量“拉回”地面（y×2），再换算成方向编号。所以沿 2:1 菱形对角线移动，会准确对应到 45° 的那一帧。

---

## 1. Blender：建模和绑定

- **朝向**：角色面朝 **-Y**（Blender 的“前视图”方向），原点放在两脚之间的地面上，Z 轴向上。
- **尺寸**：按真实尺寸建模（人物约 1.8 单位高），渲染出来大约 70 像素高，接近《暗黑 2》的角色比例。
- **分层（纸娃娃）**：每个可替换的部件放进一个 collection，例如 `Body`、`Sword`、`Axe`、`Helmet`。武器用骨骼父级绑定到手部骨骼上。
- **动画**：每个动作做成一个 Action（Idle / Walk / Attack……）。循环动作的最后一帧和第一帧相同，脚本会自动去掉重复帧。
- **材质比模型更重要**：这种风格的质感主要来自“脏”的材质，而不是多边形数量：
  - 用噪声叠加底色，明暗变化控制在 30–50% 左右，再配合凹凸（bump）。
  - 金属粗糙度中等（0.35–0.5），避免镜面一样的高光（量化后会变成白色斑点）。
  - 颜色可以比你想象中**更饱和、对比更强**，因为后面的光照分级和调色板会把画面压暗、压平。
- 灯光**不用自己打**：渲染脚本会搭一套跟随相机的三点光（主光固定在屏幕左上，并且只有主光投射阴影）。如果想用自己的灯，设置 `"lighting": "scene"`。

## 2. 渲染：`render_iso_sprites.py`

```bash
blender knight.blend -b -P addons/retro_iso/blender/render_iso_sprites.py -- knight.json
# 或在 Python 中（pip install bpy）：
#   import render_iso_sprites as ris; ris.render(config_dict, base_dir)
```

`knight.json`：

```json
{
  "output": "renders/knight",
  "frame_size": [128, 128],
  "anchor": [0.5, 0.76],
  "directions": 8,
  "samples": 24,
  "armature": "KnightRig",
  "shadow": true,
  "layers": [
    {"name": "body",  "collection": "Body"},
    {"name": "sword", "collection": "Sword", "holdout": ["body"]},
    {"name": "axe",   "collection": "Axe",   "holdout": ["body"]}
  ],
  "actions": [
    {"name": "idle",   "action": "Idle",   "start": 1, "end": 24, "frames": 4, "fps": 5,  "loop": true},
    {"name": "walk",   "action": "Walk",   "start": 1, "end": 24, "frames": 8, "fps": 12, "loop": true},
    {"name": "attack", "action": "Attack", "start": 1, "end": 20, "frames": 8, "fps": 16, "loop": false}
  ]
}
```

| 键 | 说明 |
|---|---|
| `frame_size` | 画布尺寸。最终会自动裁边，所以宁大勿小，留出挥武器的空间 |
| `anchor` | 脚底在画布中的位置（比例）。实际像素位置由脚本反算并写入 manifest |
| `directions` | 8 或 16；静态道具和地砖用 1（此时相机方位角为 `prop_azimuth`=45°，世界网格正好呈菱形） |
| `frames` | 每个动作采样多少帧。经典值：待机 4–8，走路 8，攻击 8–12。**帧少一点更有味道** |
| `holdout` | 渲染该层时，哪些层留在场景里只负责遮挡 |
| 层的 `collections` | 一层由多个集合组成（例如“身体 + 长袍”作为一整套外观），代替单个 `collection` |
| `elevation` / `pixels_per_unit` / `prop_azimuth` | 投影。默认等距：30°、45.25、45°。矩形斜俯视（48×32 格）：asin(2/3)≈41.81°、48、0°，见 [传奇式教程](TUTORIAL_MIR.md#2-投影为什么是-4832-的矩形格) |
| `ambient` / `key_energy` | 渲染时的环境光颜色和主光强度。明亮的户外场景用较高的环境光 |
| `transparent_bounces` | 透明表面的最大穿透次数（默认 8）。用几百张透明叶片卡做的树要调高（示例用 48），否则树冠深处会发黑 |
| `footprint` / `markers`（图层里） | 静态道具的地面轮廓与挂点，见下文“斜放的建筑” |

烘焙角色时可加 `--matte 000000 --alpha 0.3`：半透明边缘先与黑色混合再保留，得到经典的暗色描边。
| `shadow` | 额外渲染一个只有阴影的 pass（被投影物体对相机不可见，地面为 shadow catcher） |
| `samples` / `denoise` / `filter_width` | Cycles 参数。像素很少，24 个采样足够 |

输出：`renders/knight/<层>/<动作>/dXX_fYYY.png` 加上 `manifest.json`。脚本还会在输出目录放一个 `.gdignore`，避免 Godot 把这些原始渲染图当资源导入。

**为什么分层时使用 holdout？** 当年的纸娃娃系统需要为每个方向手写“武器画在身前还是身后”的表。使用 holdout 渲染后，武器图层里本来就只剩下露在身体前面的像素，绘制顺序永远是“身体 → 装备”，叠起来和整体渲染逐像素一致。

## 3. 调色板

三种做法（都会得到 `RetroPalette` 资源）：

1. **直接用 .gpl / .hex / .pal 文件**：放进项目后由导入器自动转成 `RetroPalette`，并在导入时预先烘焙好 LUT。可以用 Lospec 上的调色板，也可以用插件自带的 `ashen256.gpl`（暖灰、褐、锈红等 16 条色阶，外加 16 色火焰色阶）或 `crypt32.gpl`（32 色）。
2. **从你的渲染图生成**（推荐，最接近当年的做法）：在 RetroIso 面板的“Palette from renders”中生成，或者使用 CLI：
   ```bash
   godot --headless --path . --script res://addons/retro_iso/cli/retro_iso_cli.gd -- \
     palette-from --manifest renders/knight/manifest.json,renders/tiles/manifest.json \
     --colors 256 --reserve res://addons/retro_iso/palettes/ashen256.gpl:fire --out res://pal.res
   ```
   中位切分会把颜色预算花在你的美术真正用到的颜色上。`--reserve` 会保留纯黑和另一套调色板里的命名区间（这里是火焰色阶），供调色板循环使用；多个区间用逗号分隔。
   如果场景有夜晚或很暗的环境光，加上 `--tint "0.2,0.24,0.42"`（多个颜色用分号分隔）：采样像素乘以这些颜色后也参与中位切分，调色板就会包含光照产生的暗色，而不只是素材本身的颜色（见 [传奇式教程第 6 节](TUTORIAL_MIR.md#6-调色板别忘了夜晚)）。
   `--weight terrain:8` 让路径含 `terrain` 的 manifest 按 8 倍计入：地面占屏幕大部分，但图片数量远少于角色帧。
3. **代码里调用** `RetroPalette.from_images(images, 256, reserved, tints)`。

**命名区间**：在 .gpl 文件里加一行注释 `# range fire 240 16`，`RetroCycleSprite` 就能通过名字 `fire` 找到这个区间。换调色板后火焰依然正常。

**LUT**：32³ 的查找表，记录每个颜色格子对应的最近调色板索引。只有 32 KB，256 色烘焙约 1 秒，存放在资源里，运行时不再计算。调色板里有大量相近暗色时，可以改用 64³。

## 4. 烘焙

RetroIso 面板（编辑器右侧）：选择 manifest、调色板、输出类型（精灵集 / 地砖集）和抖动方式，然后点击 **Bake**。

CLI（适合构建脚本）：

```bash
CLI="--headless --path . --script res://addons/retro_iso/cli/retro_iso_cli.gd --"
godot $CLI bake-sprites --manifest renders/knight/manifest.json --palette res://pal.res --out res://knight.res
godot $CLI bake-tiles   --manifest renders/tiles/manifest.json  --palette res://pal.res --out res://floor.res --dither ordered --dither-strength 0.6
# 矩形斜俯视网格：整张地表图切成 8x8 块，用 RetroIsoBaker.sheet_coords() 刷地图
godot $CLI bake-tiles   --manifest renders/terrain/manifest.json --palette res://pal.res --out res://terrain.res --shape square --slice 8x8
```

| 选项 | 默认 | 说明 |
|---|---|---|
| `--alpha` | 0.5 | 低于此值的像素变成透明（1-bit alpha，硬边轮廓是这种风格的关键） |
| `--dither` | none | 精灵通常不加抖动；地砖和大面积渐变适合 `ordered`。`fs`（Floyd–Steinberg）最细腻，但动画时会“闪” |
| `--layers` | 全部 | 只烘焙指定的层 |

每一帧的处理：1-bit alpha → 量化到调色板 → 裁剪到不透明区域 → 哈希去重 → 按高度排序装箱进 1024² 图集页 → 以无损 WebP 嵌入 `.res`。Demo 中的骑士有 640 张渲染图，去重后剩 471 帧，装进一页图集。

地砖集：manifest 中每一层是一种地砖变体，输出 `TileSet`（等距、`DIAMOND_DOWN`、64×32），可以直接给 `TileMapLayer` 使用。如果地砖高于 32 像素（例如墙），也能用 `texture_origin` 对齐。

## 5. 场景搭建

```
Main (Node2D)
├─ RetroScreen          palette = pal.res, ambient = (0.09,0.085,0.1), light_bands = 8
├─ TileMapLayer         tile_set = floor.res, material = res://addons/retro_iso/materials/lit_ground.tres, z_index = -10
├─ World (Node2D, y_sort_enabled = true)
│  ├─ IsoActor          sprite_set = knight.res, hidden_layers = ["axe"]
│  │  ├─ RetroLight     radius = 170（玩家光圈）
│  │  └─ Camera2D
│  ├─ IsoProp           sprite_set = pillar.res（自动遮挡透明）
│  └─ IsoProp (brazier)
│     ├─ RetroCycleSprite  texture = 火焰色阶图, range_name = "fire", mirror = true
│     └─ RetroLight        color = 橙, flicker = 0.35
└─ UI (CanvasLayer, layer = 100)   ← 高于 RetroScreen 的 50，不受调色板和光照影响
```

要点：
- **光照模式**：地板使用 `GROUND`（逐像素）；`IsoActor` 和 `IsoProp` 运行时会自动使用 `FOOT`（按脚下位置整体受光，和当年按地砖格子整体打光一致）；阴影和火焰不受光照影响。你自己的 Sprite2D 可以用 `materials/lit_foot.tres`。
- **光照分级**：`light_bands` 设为 8–16 能得到一圈圈的明暗层次；`band_dither` 会在分级边界加少量抖动，0 则是硬边。
- **最大亮度**：`max_light = 1.0` 保证光照不会把美术提亮到溢出。暗黑式的地牢，`ambient` 建议设为 0.05–0.15。
- **斜放的建筑**：渲染配置里给静态道具的图层加 `"footprint": [[x, y], ...]`（地面轮廓，Blender 单位），可选 `"markers": {"灯笼": [x, y, z]}`。
  它们被投影成屏幕像素存进 `sprite_set.meta`。用 `IsoSlicedProp` 显示：整张图切成一格宽的竖条，每条在本列轮廓的前沿做 Y 排序；
  `get_footprint_cells()` 给出要挡住的格子。阴影（`"shadow": true` 渲染出的 `_shadow` 层）作为放在图片上沿的子节点绘制，总在站在影子里的角色下面。
- **遮挡透明**：把玩家加入组 `retro_occlusion_targets`。`IsoProp` 发现目标在自己身后，并且被自己的轮廓覆盖时，会渐变为棋盘格透明。
- **像素完美**：保持项目使用 viewport 拉伸和整数缩放。`RetroScreen` 的 LUT 每个游戏像素只采样一次，速度很快。

## 6. 运行时 API 速查

```gdscript
# IsoActor
actor.play(&"attack", true)                 # 重新播放
actor.face(velocity)                        # 屏幕向量 → 方向
actor.face_towards(get_global_mouse_position())
actor.set_layer_visible("helmet", false)
actor.equipment = [preload("res://gear/hood.res")]   # 另一次渲染的装备集（同一骨骼、同样的 frame_size/anchor/动作）
actor.animation_finished.connect(func(a): if a == &"attack": actor.play(&"idle"))

# 移动：按“地面距离”计速，对角线不会更快
var g := IsoMath.screen_to_ground(target - actor.position)
actor.position += IsoMath.ground_to_screen(g.normalized() * speed * delta)

# 屏幕
$RetroScreen.flash(Color(0.8, 0, 0), 0.6, 0.25)
$RetroScreen.palette = preload("res://pal_hell.res")   # 换关卡调色板（每关一套调色板）

# 调色板循环
var flame := RetroCycleSprite.new()
flame.texture = RetroCycleSprite.make_flame_texture(18, 30, seed)
flame.palette = pal; flame.range_name = "fire"; flame.mirror = true
# 也可以把渲染出来的水面/熔岩转成色阶图：
var ramp := RetroIsoBaker.make_ramp_image(Image.load_from_file("res://lava.png"))
```

## 7. 美术建议

- **画面整体偏暗**：环境光低一些，让灯光负责制造视觉焦点。当年的画面几乎就是在一片黑暗里点几盏灯。
- **一关一套调色板**：用该关的全部渲染图来切分调色板，色调自然统一（暗黑每一幕的色调就是这样来的）。
- **帧率要低**：动画 8–16 fps，方向 8 个就够了。帧少反而更有那个年代的感觉。
- **特效用加法混合**：在 Sprite2D 上设置 `CanvasItemMaterial.blend_mode = ADD`。叠加后的结果依然会被压回调色板，色调不会跑。
- **UI 用厚重边框**（石头、金属、皮革）。这对整体气质的影响比想象的大。

## 8. 已知限制

- 光照最多 32 盏（只取离屏幕中心最近的），够一般场景使用。
- `FOOT` 模式按节点原点的 y 坐标计算受光，非常宽的斜向墙体应该拆成每格一个节点（当年也是一格一块墙）。
- 调色板最多 256 色（LUT 中的索引是 8 位）。
- 后处理会把画面里所有内容（包括非 RetroIso 的节点）压到调色板，UI 记得放在更高的层。
