# 教程：用 RetroIso 做一个“传奇式”2D 网游画面

这篇教程从零做一个 90 年代末韩式/国产 2D 网游风格的小场景：“边境村”。完成后你会得到：

- 一个按格子行走的主角，换装换武器即时生效（纸娃娃）
- 会游荡、追人、攻击的怪物，打死以后掉金币
- 带调色板循环和动态光源的火球
- 昼夜切换，夜里灯笼和法术照亮地面
- 头顶名字、血条、飘字伤害、底部状态栏

所有素材都用 Blender 脚本从基本几何体程序化生成，不依赖任何外部美术资源。

![白天](images/mir/day.png)

![夜晚](images/mir/night.png)

> 本教程只借鉴这一类游戏共有的**画面与玩法类型**（斜俯视、按格移动、纸娃娃换装、点击攻击），
> 地图、角色、UI、名字和美术都是原创的。做自己的游戏时也建议这样：学习类型和手法，不照搬具体作品。

---

## 0. 先跑起来

```bash
# 素材已经烘焙好提交在仓库里，直接打开 Godot 4.3+ 运行即可：
godot --path . res://examples/mir_style/scenes/village.tscn
```

| 操作 | 效果 |
|---|---|
| 按住左键 | 朝鼠标方向走；点在怪物身上则走过去攻击 |
| 按住右键 | 跑（一步两格） |
| Shift + 左键 | 原地朝鼠标方向攻击 |
| 1 | 向鼠标处放火球（消耗 8 MP） |
| 2 / 3 / 4 | 换衣服 / 换武器 / 显示隐藏头发 |
| N | 白天 ↔ 夜晚 |

想自己从头生成全部素材：

```bash
pip install bpy                    # 或者用 Blender 4.x 自带的 Python
python examples/mir_style/blender/make_mir_assets.py            # 约 2600 张图，CPU 上十分钟左右
python examples/mir_style/blender/make_mir_assets.py --preview  # 只渲 2 个方向几个动作，先看效果
GODOT=/path/to/godot ./examples/mir_style/bake.sh               # 约 1 分钟
```

文件一览：

```
examples/mir_style/
  blender/make_mir_assets.py   建模 + 绑定 + 动画 + 渲染（主角、怪物、道具、地表）
  bake.sh                      生成调色板，烘焙精灵集和 TileSet
  assets/*.res                 烘焙结果（提交在仓库里）
  scenes/village.tscn          场景
  scripts/
    village.gd                 地图（ASCII）、刷怪、昼夜、截图命令行
    mir_world.gd               格子：哪里能走、谁站在哪、地上有什么
    mir_unit.gd                单位基类：按格移动、攻击、受伤、死亡
    mir_player.gd              玩家：鼠标操作、纸娃娃、经验金币
    mir_monster.gd             怪物 AI、掉落
    mir_fireball.gd            火球
    mir_ground_item.gd         地上的金币
    mir_hud.gd                 名字、血条、飘字、底部状态栏
```

---

## 1. 这类画面的特点

同是“预渲染 3D → 2D 精灵”，地牢类 ARPG 和这类 2D 网游的观感差别很大。动手之前先把差别列清楚，后面每个参数都是照着这张表调的：

| | 地牢类 ARPG（插件主 demo） | 2D 网游（本教程） |
|---|---|---|
| 地面网格 | 64×32 菱形，等距 30° | **48×32 矩形**，网格与屏幕对齐 |
| 移动 | 自由移动 | **按格移动**，8 方向，走一格 / 跑两格 |
| 光照 | 很暗，靠火把 | 白天明亮平光，**夜晚**才靠灯 |
| 角色外观 | 固定 | **纸娃娃**：衣服、武器、发型分层，随时换 |
| 信息显示 | 少 | 头顶**名字 + 血条**、飘字、地上物品名 |
| 法术 | — | **加色混合**的光球、粒子、移动光源 |
| 分辨率 | 640×360（插件默认） | 同样 640×360，整数放大 |

记住两条主线：**一切以格子为单位**（渲染、地表、移动、攻击判定都对齐格子），以及**白天要亮、夜晚要有氛围**。

---

## 2. 投影：为什么是 48×32 的矩形格

![两种网格](images/mir/grids.png)

等距（isometric）视角把相机绕竖轴转 45°，地面格子在屏幕上变成菱形。这类网游通常**不转**相机，只从正前方往下俯视，所以地面格子仍是矩形，地图的 x/y 与屏幕的 x/y 直接对应。

俯视角怎么定？我们希望一格地面在屏幕上是 48 像素宽、32 像素高：

- 宽度不受俯仰角影响：1 个 Blender 单位 = 48 像素，即 `pixels_per_unit = 48`
- 高度被压扁成 `sin(俯角)` 倍：要得到 32/48，就要 `sin(e) = 2/3`，即 **e = asin(2/3) ≈ 41.81°**

于是 Blender 端的配置（`make_mir_assets.py`）是：

```python
OBLIQUE = {
    "elevation": math.degrees(math.asin(2.0 / 3.0)),  # 41.81°
    "pixels_per_unit": 48.0,
    "prop_azimuth": 0.0,       # 相机不绕竖轴转 → 矩形格（等距时是 45）
    "ambient": [0.32, 0.31, 0.30],
    "key_energy": 3.6,         # 白天的平光：环境光高、主光不必太强
}
```

8 个方向在这个网格上有个好性质：方向 i 对应地面角度 i×45°，正好是“右、右下、下、左下……”八个相邻格子。所以 `MirUnit.DIRS` 可以直接写成格子偏移：

```gdscript
const DIRS: Array[Vector2i] = [Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 1), Vector2i(-1, 1),
		Vector2i(-1, 0), Vector2i(-1, -1), Vector2i(0, -1), Vector2i(1, -1)]
```

Godot 端要告诉插件“地面被压扁成 2/3”，光源的圆形照明区域、距离计算才会正确（等距默认是 0.5）。在 `RetroScreen` 上设置：

```
RetroScreen.ground_squash = 0.667
```

它会同时设置 `IsoMath.ground_squash` 和着色器全局变量 `retro_projection`，所有 `RetroLight` 的照明椭圆都跟着变。

---

## 3. 主角：纸娃娃分层

### 3.1 绑定与动作

主角是基本几何体拼成的人形，挂在一副简单骨架上（`build_armature()`，和主 demo 共用）。动作用关键帧在脚本里摆出来：

| 动作 | 帧数 | fps | 说明 |
|---|---|---|---|
| idle | 4 | 4 | 呼吸 |
| walk | 6 | 10 | **一个循环正好走一格**（0.6 秒） |
| run | 6 | 12 | **一个循环跑两格**（0.5 秒） |
| attack | 6 | 12 | 第 3 帧命中 |
| cast | 6 | 12 | 第 3 帧放出法术 |
| hurt | 3 | 10 | 受击 |
| die | 8 | 10 | 倒地，武器平放在地上 |

“一个循环走一格”是按格移动显得扎实的关键：脚步和位移同步，不会滑步。`MirUnit.step()` 就是用动画长度来算移动时间的：

```gdscript
_dur = sprite_set.get_frame_count(a) / sprite_set.get_fps(a) / move_speed
```

### 3.2 分层配置

纸娃娃的做法是：**同一套骨架和动画，每一层单独渲一遍**，引擎里按顺序叠起来。

```python
"layers": [
    # 整套衣服：三选一，每层都包含身体
    {"name": "naked", "collections": ["Body"]},
    {"name": "robe",  "collections": ["Body", "Robe"]},
    {"name": "armor", "collections": ["Body", "Armor"]},
    # 叠加层：画在任何一套衣服之上
    {"name": "hair",  "collection": "Hair",  "holdout": ["naked"]},
    {"name": "sword", "collection": "Sword", "holdout": ["naked"]},
    {"name": "staff", "collection": "Staff", "holdout": ["naked"]},
],
```

两个要点：

1. **整套衣服层包含身体**。如果把身体、上衣、裤子都拆开渲，层与层之间的边缘、阴影、遮挡会出很多问题。“整套替换”简单可靠，也最接近这类游戏的做法：换一件衣服就是换一整套身体图。
2. **叠加层用 holdout**。`"holdout": ["naked"]` 的意思是：渲染剑的时候，身体仍在场景里，但被设成 holdout（挖空）。剑被身体挡住的部分会变成透明，叠在任何衣服上面时前后关系都正确。比如角色背对镜头时，剑在身体后面，就只露出身体两侧的部分。

![三套外观](images/mir/outfits.png)

阴影单独渲一层（`"shadow": True`），引擎用半透明 + 抖动显示，任何外观都共用。

### 3.3 尺寸与锚点

```python
"frame_size": [160, 160],
"anchor": [0.5, 0.72],   # 脚底在画面中的位置（比例）
"directions": 8,
```

锚点就是角色站的那个点，烘焙器会把它对齐到节点原点，所以 `position = 格子中心` 就站在格子正中。160×160 的帧会被裁到不透明区域并去重，实际占用远小于 8 方向 × 7 动作 × 6 层 × 帧数。

先用 `--preview` 渲 2 个方向检查一下，比全量渲染快得多。

---

## 4. 怪物与道具

**怪物**（腐尸）复用主角的骨架和动作，只换了网格和材质，眼睛用自发光材质。这是这类游戏量产怪物的常用办法：一套动作配许多外形。

**道具**都是单帧 `static` 动作：树、房子、井、路灯、石头、金币、两种朝向的篱笆。只有一个细节要注意，就是**原点放在哪**：

- 树、井、路灯：原点在底部中心，就是它所在的格子
- 房子：占 3×2 格，**原点放在前墙底边的中点**。Y 排序按原点的 y 值比较，原点在前墙，角色走到房子前面就画在房子前，走到后面会被挡住

```python
# House: footprint x in [-1.5, 1.5], y in [0, 2]; origin = front edge
```

在 Godot 里，被 `IsoProp.TARGET_GROUP` 组里的角色走到后面时，树和房子会自动半透明（`occlusion_fade`）。

---

## 5. 地表：整张 8×8 的地表图

地表不一格一格渲染。**一张图里渲出 8×8 格**的草地、泥路、石板地，烘焙时切成 64 块 48×32 的瓦片。这样一张图内部的纹理是连续的，不会每格重复同一个图案。

![地表图：两张并排，红线是接缝处](images/mir/terrain_sheet.png)

### 5.1 无缝

Blender 的程序化噪声不会自动首尾相接，两张地表图并排时会出现一条明显的直线。`make_mir_assets.py` 渲完后做一次**错位交叉淡化**：

```python
shifted = np.roll(px, (h // 2, w // 2), axis=(0, 1))   # 平移半张图
# 权重：中心 0，边缘 1
out = px * (1 - t) + shifted * t
```

边缘处用的是平移后的副本，它的左右边缘原本是原图中间相邻的两列，所以首尾天然连续。上图并排的两张之间看不出接缝。

### 5.2 烘焙成矩形 TileSet

```bash
retro_iso_cli.gd bake-tiles --manifest renders/terrain/manifest.json --palette mir_auto.res \
  --shape square --slice 8x8 --dither ordered --dither-strength 0.5 --out terrain.res
```

- `--shape square`：矩形瓦片（`prop_azimuth` 为 0 时这也是默认值）
- `--slice 8x8`：每张图切 8×8 块，瓦片大小自动为 384/8 × 256/8 = 48×32
- 每张图占图集的 8 行，顺序同 manifest 里的 layers（grass、dirt、cobble）

### 5.3 刷地图

`RetroIsoBaker.sheet_coords(tileset, 第几张图, 格子坐标)` 给出该格子应该用图集里的哪一块：格子 (x, y) 用这张图的第 (x mod 8, y mod 8) 块，相邻格子就是相邻的块，整片地面连续。

```gdscript
const SHEETS := {".": 0, ",": 1, "#": 2}

func _paint_ground() -> void:
	for y in GROUND.size():
		for x in GROUND[y].length():
			var c := Vector2i(x, y)
			var sheet: int = SHEETS.get(GROUND[y][x], 0)
			ground.set_cell(c, 0, RetroIsoBaker.sheet_coords(TERRAIN, sheet, c))
```

地图本身是 `village.gd` 里两段 ASCII，直接改字符就能改地图：

```
GROUND:  '.' 草地   ',' 泥路   '#' 石板
OBJECTS: T 树  H 房子  W 井  L 路灯  R 石头  - | 篱笆  G 刷怪点  P 出生点
```

---

## 6. 调色板：别忘了夜晚

整个村子共用一套 256 色调色板，由 `palette-from` 从**所有渲染图**中用中位切分算出：

```bash
retro_iso_cli.gd palette-from --manifest "<所有 manifest，逗号分隔>" --colors 256 \
  --reserve res://addons/retro_iso/palettes/ashen256.gpl:fire \
  --tint "0.2,0.24,0.42;0.55,0.55,0.7" \
  --out assets/mir_auto.res
```

- `--reserve ...:fire`：从 ashen256 保留一段 16 色的火焰色阶，并记录成名为 `fire` 的区间，火球的调色板循环要用（第 9 节）。多个区间用逗号分隔
- `--tint`：**这个参数是踩坑之后加的**

第一版只用渲染图算调色板，白天很好看，夜里却满屏红蓝噪点：

> 渲染图都是白天的颜色，调色板里根本没有“暗蓝灰”。夜晚的画面 = 素材 × 深蓝环境光，量化时只能用暗红和灰色抖动去凑。

`--tint` 让采样像素再乘上指定颜色（这里是夜晚环境光，以及一个半亮的过渡色）后一起参与中位切分，调色板就为光照会产生的颜色留出了位置。原则是：**调色板要覆盖最终画面的颜色，而不只是素材的颜色。**

---

## 7. 烘焙

`bake.sh` 依次做四件事：生成调色板、烘焙主角和怪物、烘焙道具、烘焙地表。全部完成大约一分钟：

```
hero.res     ~850 KB   8 方向 × 7 动作 × 6 层 + 阴影，裁边去重后约 1700 帧
ghoul.res    ~150 KB
terrain.res            3 张地表 × 64 块
mir_auto.res           256 色 + 查找表
```

烘焙时完成量化（映射到调色板）、1 位透明、裁边、去重和装箱。运行时不再做任何图像处理。

---

## 8. 场景结构

```
Village (Node2D, village.gd)
├── RetroScreen (CanvasLayer 50)   调色板后处理 + 光照全局参数
│     palette = mir_auto.res, ground_squash = 0.667,
│     light_bands = 6, band_dither = 0.25
├── Ground (TileMapLayer, z = -10) tile_set = terrain.res, material = lit_ground.tres
├── World (Node2D, y_sort_enabled) 所有角色、怪物、道具、金币
└── Hud (CanvasLayer 100)          名字、血条、状态栏
```

- `lit_ground.tres`：地面逐像素受光，灯光在地上画出圆形光斑
- `World` 开启 Y 排序：角色、道具按脚底 y 坐标前后遮挡
- `Hud` 的 layer（100）高于 `RetroScreen`（50），所以文字**不经过**调色板量化，也不会被夜色压暗，始终清晰

---

## 9. 按格移动：MirWorld 与 MirUnit

### 9.1 格子世界

`MirWorld` 是一个很小的 `RefCounted`，只记三件事：

```gdscript
var blocked := {}   # Vector2i -> true        道具、房子
var units := {}     # Vector2i -> MirUnit     谁站在哪
var items := {}     # Vector2i -> MirGroundItem
```

格子与像素的换算直接用 `TileMapLayer.map_to_local / local_to_map`，因为地表就是 48×32 的矩形 TileSet。

### 9.2 一步

```gdscript
func step(dir: int, run := false) -> bool:
	if is_busy():
		return false
	var dest := cell
	for k in (2 if run else 1):
		if not world.is_free(dest + DIRS[dir]):
			break
		dest += DIRS[dir]
	if dest == cell:
		return false
	if run and dest == cell + DIRS[dir]:
		run = false  # 只空出一格：改成走
	world.move_unit(self, cell, dest)   # 立即占住目标格
	...
	play(a, true)
	_dur = sprite_set.get_frame_count(a) / sprite_set.get_fps(a) / move_speed
```

要点：

- **出发时立刻占住目标格**，而不是走到才占。两个单位不会同时走进同一格，这是按格移动游戏的标准做法（网络同步时服务器也是这样裁决的）
- 移动时间 = 动画一个循环的时间，脚步和位移同步
- 走完之前 `is_busy()` 为真，不接受新指令。这就是这类游戏操作手感“一步一顿”的来源

`step_towards()` 在正前方被挡时依次尝试 ±45°、±90° 的方向，绕开障碍。简单，但对小地图够用（练习里有 A* 寻路）。

![奔跑](images/mir/run.gif)

### 9.3 攻击判定

攻击不做碰撞检测，只看**面朝的那一格**：

```gdscript
func attack(dir: int) -> void:
	direction = dir
	_strike_cell = cell + DIRS[dir]
	play(&"attack", true)

func _on_frame(f: int) -> void:       # IsoActor.frame_changed
	if f != hit_frame:
		return
	if action == &"attack":
		var t := world.unit_at(_strike_cell) as MirUnit
		if t and t != self and not t.dead:
			t.take_damage(randi_range(attack_min, attack_max), self)
	elif action == &"cast":
		_release_spell()
```

伤害在动画的**命中帧**结算，而不是按下按键的瞬间，刀落下时数字才跳出来。

---

## 10. 玩家：鼠标操作与换装

`MirPlayer._think()` 每帧（在不忙的时候）读鼠标：

```gdscript
if lmb:
	var enemy := world.unit_under(mouse, self) as MirUnit
	if enemy:
		var d := enemy.cell - cell
		if MirWorld.chebyshev(d) == 1:
			attack(MirUnit.dir_of(d))     # 相邻：打
		else:
			step_towards(enemy.cell)      # 不相邻：走过去
		return
if (lmb or rmb) and world.pos_to_cell(mouse) != cell:
	var dir := IsoMath.direction_index(mouse - position, 8)
	if not step(dir, rmb):
		step(posmod(dir + 1, 8), rmb) or step(posmod(dir - 1, 8), rmb)  # 贴着障碍滑过去
```

`unit_under()` 按**精灵的矩形**判断鼠标点中了谁，而不是按脚下的格子。点怪物的身体就能选中它，手感好得多。

换装只有一个函数：把不需要的层加进 `IsoActor.hidden_layers`：

```gdscript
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
```

所有层共用同一个动作、方向和帧号，切换是即时的，不需要重新加载任何东西。要加新衣服，只需在 Blender 里多加一个集合、在 `layers` 里多写一行。

---

## 11. 怪物、战斗、掉落

![战斗](images/mir/fight.png)

`MirMonster._think()` 只有十几行：

- 玩家在 `aggro_range`（6 格）内，且自己离出生点不超过 `leash_range`（10 格）：追过去；相邻就攻击，冷却 1.6 秒
- 否则闲逛，离家超过 3 格就往回走

死亡时给击杀者经验，在原地放一个 `MirGroundItem`（金币，同一格的金币会合并），死亡动画播完后停 3 秒，再用插件的网点淡出（`IsoActor.fade`）消失。`village.gd` 在 10 秒后于原刷怪点重生。

玩家走到金币所在格时，在 `_arrived()` 里拾取。

---

## 12. 火球：调色板循环 + 加色混合 + 移动光源

![火球（夜晚）](images/mir/cast.png)

一个好看的老式法术由三样东西组成：

```gdscript
_orb = RetroCycleSprite.new()
_orb.texture = RetroCycleSprite.make_orb_texture(14, randi())
_orb.palette = screen.palette
_orb.range_name = "fire"     # 第 6 节保留的火焰色阶
_orb.additive = true         # 加色混合：叠在任何背景上都发亮
_orb.mirror = true           # 来回循环，不会从最亮突然跳回最暗

_trail = _make_particles(...)  # 拖尾粒子，CanvasItemMaterial.BLEND_MODE_ADD

_light = RetroLight.new()      # 跟着火球移动的光，夜里照亮沿途地面和角色
```

1. **调色板循环**：火球贴图存的不是颜色，而是“在色阶里的位置”，着色器每帧把位置往前推。这是 256 色时代的经典技巧，不用逐帧动画就能让火焰翻滚
2. **加色混合**：法术光效叠加在背景上，不会出现黑边
3. **移动光源**：白天几乎看不出来，夜里最出效果

火球沿地面飞（节点在地面上，用于 Y 排序和光照），光球画在离地 36 像素的位置。速度在“地面坐标”里计算，用 `IsoMath.screen_to_ground / ground_to_screen` 换算，上下飞和左右飞的速度一致。

---

## 13. HUD

`MirHud` 每帧把单位的世界坐标转成屏幕坐标，放置名字和血条：

```gdscript
func _to_screen(world_pos: Vector2) -> Vector2:
	return get_viewport().get_canvas_transform() * world_pos
```

- 玩家名字是蓝白色，怪物显示“名字 Lv.等级”
- 伤害数字往上飘并淡出，玩家受伤为红色，怪物受伤为黄色
- 地上的金币显示“金币 N”
- 底部状态栏有 HP、MP、经验条、属性、4 行消息和按键提示

因为 HUD 在 `RetroScreen` 上方的图层，文字不被量化、不被压暗。如果你**想要**像素字效果，把 HUD 的 layer 调到 50 以下即可。

---

## 14. 昼夜

昼夜只改一个值，`RetroScreen.ambient`：

```gdscript
const DAY := Color(1, 1, 1)
const NIGHT := Color(0.2, 0.24, 0.42)

func set_night(on: bool, time := 1.5) -> void:
	var tw := create_tween()
	tw.tween_property(screen, "ambient", NIGHT if on else DAY, time)
```

所有使用 `retro_lit` 材质的东西（地面、角色、道具）都会被环境光乘暗，再加上附近 `RetroLight` 的照明。路灯、玩家身上的小光源（半径 110、强度 0.6）、火球，在白天几乎看不出来，夜里就成了画面的主角。

`light_bands = 6` 让光照分成 6 个亮度台阶，`band_dither` 在台阶之间加一点抖动，是老游戏那种“一圈一圈”的光斑。

---

## 15. 截图与调试命令行

`village.gd` 支持命令行参数，本教程的图片都是这样生成的，CI 也用它做冒烟测试：

```bash
godot --path . res://examples/mir_style/scenes/village.tscn -- --shot=out.png \
  [--night] [--frames=60] [--outfit=0..2] [--weapon=0..2] [--cast] [--attack] \
  [--fight] [--walk=0..7 [--run]] [--cell=x,y] [--dir=0..7] [--ui=off] [--seq=N]
```

`--seq=N` 连续保存 N 张（`--shot` 里写 `%03d`），可以用来做 GIF。

---

## 16. 练习

由易到难：

1. **新怪物**：在 `make_mir_assets.py` 里复制 `render_ghoul()`，换颜色和形状（例如骷髅），在 `village.gd` 的地图里用新字符刷出来
2. **新装备**：加一顶头盔（叠加层，`holdout: ["naked"]`），按 5 键切换
3. **地表过渡**：现在草地和石板之间是直边。给每对地表渲一组过渡瓦片（例如草地压在泥路上的 16 种边缘），用 Godot 的 Terrain（autotile）功能自动选择
4. **A\* 寻路**：用 `AStarGrid2D`（`DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES`）替换 `step_towards()`，点远处自动绕路
5. **NPC 与对话**：给 NPC 一个 idle 动作和名字颜色，点中时弹出对话框
6. **技能动画**：给 cast 动作加不同版本（举杖、双手前推），对应不同法术
7. **网络化**：按格移动天生适合服务器裁决。客户端只发“朝方向 d 走/跑一步”，服务器检查 `MirWorld.is_free()` 后广播结果，客户端照常播放走路动画

---

## 附：与插件的关系

本教程对插件做了几处通用扩展，其他项目也能用：

| 功能 | 位置 |
|---|---|
| 可配置投影（`ground_squash`、全局 `retro_projection`） | `RetroScreen`、`IsoMath`、`retro_lit.gdshader` |
| 矩形瓦片、整张地表图切片、`sheet_coords()` | `RetroIsoBaker.bake_tileset`，CLI `--shape --slice` |
| 加色混合的调色板循环精灵 | `RetroCycleSprite.additive`、`make_orb_texture()` |
| 多区间保留、按环境光扩充调色板 | CLI `palette-from --reserve a:x,b:y --tint ...` |
| 层按集合组合、渲染时的环境光和主光强度 | `render_iso_sprites.py` 的 `collections`、`ambient`、`key_energy` |
| 整体淡出 | `IsoActor.fade` |

完整的插件工作流见 [WORKFLOW.md](WORKFLOW.md)。
