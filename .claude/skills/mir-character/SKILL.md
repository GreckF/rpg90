---
name: mir-character
description: Create or change characters (player outfits, weapons, hair, monsters, NPCs) for the late-90s 2D-MMO ("传奇式") look of this repo's examples/mir_style, using the code-only Blender character kit and the RetroIso bake pipeline. Use when asked to add/modify a character, outfit, weapon or monster, to fix how characters look, or to make characters "feel more like" classic 2D MMOs.
---

# 传奇式角色制作（mir-character）

本仓库的“边境村”示例（`examples/mir_style/`）里，所有角色都用 Blender Python **从代码生成**：
建模、绑定、动画、渲染，再由 RetroIso 烘焙成精灵。这份 skill 说明怎样做出**有那个年代 2D 网游感觉**的新角色，
以及哪些坑已经踩过。

开始前先读：
- `examples/mir_style/blender/mir_character.py`：角色工具包（骨架、loft 网格、蒙皮、服装、武器、动画）
- `examples/mir_style/blender/make_mir_assets.py`：`build_hero` / `build_ghoul` / `render_hero` / `render_ghoul`
- `docs/TUTORIAL_MIR.md` 第 3 节

## 0. 原创性（必须遵守）

只借鉴这一**类型**游戏共有的画面手法（写实比例、预渲染、纸娃娃、超大华丽武器、长袍大氅）。
**不要**复刻任何具体游戏的角色、装备造型、名字、配色方案或界面，即使用户给了某个游戏的截图作参考：
从截图里提炼“比例、明暗、材质、尺寸”这些通用特征，造型和名字自己设计。

## 1. 什么让角色“像传奇”：目标特征清单

动手前、渲染后都对照这张表。前三条最重要：

| # | 特征 | 本仓库的做法 |
|---|---|---|
| 1 | **写实比例**：约 7–7.5 头身，修长，有肘、膝、腰、肩的结构 | `mc.body()` + `mc.head()`，身高 1.85；`build` 参数调肩宽 |
| 2 | **蒙皮变形**：长袍、大氅、裙甲随腿摆动；不是积木拼接 | `mc.loft()` + `mc.bind()`；只有扣子、护肩、武器用 `mc.rigid()` |
| 3 | **角色比地图格子大**：人物约 90 px 高，格子 48×32 | 角色用 `pixels_per_unit=64`（`CHAR` 配置），地图仍是 48；游戏分辨率 960×540 |
| 4 | **超大、华丽的武器**：比例夸张，金色护手、宝石、镶嵌 | `mc.greatsword()` 刃长 1.27 m；金色 + 宝石自发光 |
| 5 | 材质**自然、有细纹理**，略低饱和；金属有强高光 | `mc.mats()`；颜色别用纯色、高饱和 |
| 6 | 明暗**对比强**：主光左上前方，暗部深 | `CHAR` 里 `ambient≈0.13`、`key_energy≈5.5` |
| 7 | 边缘**一圈暗色描边** | 烘焙参数 `--matte 000000 --alpha 0.3` |
| 8 | 半透明**软阴影**（不是网点） | `MirUnit` 里 `ShadowMode.TRANSLUCENT`，不透明度 0.42 |
| 9 | 8 方向，帧数少：待机 4、走 6、跑 6、攻击 6、施法 6、受击 3、死亡 8 | `HERO_ACTIONS` |
| 10 | 名字、血条由 HUD 画，**不烘进精灵** | `mir_hud.gd` |

反面特征（出现就说明不对）：圆柱 + 方块拼成的“玩具人”、大头短身、四肢等粗、关节处断开、
纯色无纹理、整体发灰发平、角色在 960×540 下小于 70 px 或大于 120 px。

## 2. 工作流

所有命令都在仓库根目录运行。Python 用带 `bpy` 的解释器（`pip install bpy pillow`），或者 `blender -b -P 脚本 -- 参数`。

1. **写设计说明**（几行即可）：身份、体型（`build`）、服装是整套替换还是叠加、武器、配色、动作风格（`"hero"` 或 `"ghoul"`）。
2. **写构建函数**：在 `make_mir_assets.py` 里仿照 `build_hero()` / `build_ghoul()`，只调用工具包；
   新的通用部件（新衣服、新武器）写进 `mir_character.py`，以便复用。
3. **检查骨骼约定**：`python examples/mir_style/blender/mir_character.py` 应输出 `convention failures: []`。
4. **预览**：`python examples/mir_style/blender/make_mir_assets.py --preview`
   （主角，2 个方向，约 40 秒）。新怪物就临时写一个同样的 preview 分支：`directions: 2`、`samples: 10`。
   **注意：2 个方向时 d00 = 朝东（右），d01 = 朝西（左）**，不是 8 方向里的东南。
5. **看接触表**（必做，并且要真的打开图片看）：
   ```bash
   python examples/mir_style/blender/contact_sheet.py examples/mir_style/renders/preview /tmp/sheet.png \
     --looks "armor+hair+sword;robe+hair+staff" --actions idle,walk,attack --zoom 2 --crop 0.6
   ```
   对照第 1 节和第 6 节逐条检查，不合格就回到第 2 步。
6. **全量渲染**：`--only hero` 或 `--only ghoul`（每张约 0.6 秒；主角约 2200 张，25 分钟左右。放后台运行）。
7. **烘焙**：`GODOT=/path/to/godot ./examples/mir_style/bake.sh`
   （会重新生成调色板；新角色的颜色会进入调色板）。
8. **游戏内检查**：
   ```bash
   godot --path . res://examples/mir_style/scenes/village.tscn -- --shot=/tmp/a.png --fight --frames=110
   godot --path . res://examples/mir_style/scenes/village.tscn -- --shot=/tmp/b.png --night --outfit=1 --weapon=1
   ```
   无显示器时用 `xvfb-run -a -s "-screen 0 1920x1080x24" godot --rendering-driver opengl3 ...`。
9. **跑测试**：`godot --headless --path . --script res://tests/run_tests.gd`。

## 3. 工具包速查（`mir_character.py`，`import mir_character as mc`）

### 骨架 `mc.build_rig(name)`

root → hips → spine → chest → neck → head；chest → upperarm → forearm → hand（.L/.R）；
hips → thigh → shin → foot（.L/.R）。角色面朝 **-Y**，**+X 是角色的左边**，Z 向上。

旋转约定（度，XYZ 欧拉，骨骼局部空间；`check_conventions()` 已验证）：

| 骨骼 | 想要的动作 | 写法 |
|---|---|---|
| upperarm、thigh（下垂） | 向前摆 | X 取负 |
| forearm | 屈肘（手向前上） | X 取负 |
| shin | 屈膝（脚向后） | X 取正 |
| spine、chest、neck、head | 前倾/低头 | X 取正 |
| hips、spine、chest | 扭身：正面转向角色**左侧** | Y 取正 |
| upperarm.L / upperarm.R | 手臂向外侧抬起 | **.L 用 Z 负，.R 用 Z 正** |
| root（在脚底） | 向后倒 | X 取负 |

扭转用 **Y**（骨骼自身的轴），不是 Z；Z 是侧向摆动。这两点都踩过坑。

### 网格 `mc.loft(name, rings, mats, seg=16, ...)`

沿一串截面生成光滑管状网格。截面是 `mc.ring(center, rx, ry, shape=2, mat=0)`：
`rx` 是左右半宽，`ry` 是前后半厚，`shape>2` 更方（肩、盔甲用 2.4–3），截面垂直于路径。
- `face_mat(i_ring, k_seg, angle)` 给某些面换材质：做滚边、前襟、镶嵌（`angle ≈ -π/2` 是正前方）
- 开口的衣服用 `cap_start=False, cap_end=False`
- 水平方向的 loft（脚、刀刃）要设 `front`，例如脚用 `front=(0, 0, 1)`，刀刃用 `front=(0, 1, 0)`
- 默认 `subsurf=1`；小零件用 `subsurf=0`

### 蒙皮 `mc.bind(obj, rig, bones, bias=None)`

按到骨骼线段的距离分配权重（每个顶点 2 根骨）。**只列出这件东西应该跟随的骨骼**：

| 部件 | 骨骼 | bias 建议 |
|---|---|---|
| 躯干、上衣 | hips, spine, chest (+neck) (+upperarm.L/R) | upperarm 0.3–0.4，免得腋下被拉走 |
| 长袍、大氅下摆 | hips, spine, chest, thigh.L/R, shin.L/R | hips 1.2–1.5，shin 0.6 |
| 短裙、裙甲片 | hips, thigh.L/R | hips 1.5–2.5 |
| 袖子 | chest, upperarm, forearm | — |
| 靴子 | shin, foot | shin 2 / foot 3 |

穿模的修法：先把衣服截面再加大 0.01–0.02，其次调 bias，最后才考虑改动画幅度。

### 刚体 `mc.rigid(obj, rig, bone)`

保持当前世界变换，挂到骨骼上。用于头部五官、头发、护肩、扣子、武器。

### 现成部件

`mc.mats()`（材质表，可以往里加）、`mc.body(rig, M, col, build, skin)`、`mc.head(..., jaw)`、
`mc.hair_topknot`、`mc.trousers`、`mc.boots`、`mc.outfit_tunic/robe/armor`、`mc.greatsword`、`mc.staff`。

### 武器朝向

武器沿 +Z 建模，握把在原点，再用 `tilt=(X, Y, Z)` 度数旋转到**静止姿势**里的方向，
然后挂到 `hand.R`。待机动作会把右臂向前弯约 35°，所以：
- 刀尖朝前下方贴近地面：`tilt X ≈ 170`（180 = 竖直向下）
- 法杖竖直：`tilt X ≈ 35`

改了待机手臂角度，就要同步改 tilt。

### 动画 `mc.animate(rig, style)`

生成 Idle / Walk / Run / Attack / Cast / Hurt / Die，动作名和帧区间要与 `HERO_ACTIONS` 一致。
- `style="hero"`：右手持武器；`"ghoul"`：驼背、双爪
- **走路一个循环 = 走一格，跑步一个循环 = 跑两格**。游戏按动画时长移动，不要改这个对应关系
- 攻击和施法在**第 3 帧**结算（`MirUnit.hit_frame`），挥砍最用力的姿势放在第 10 帧左右（24 帧取 6 帧时的第 3 帧）
- 死亡的最后一帧必须躺平，武器平放，不能插进地面
- 新风格：在 `animate` 里加一个 `base` 姿势分支，所有关键帧都会叠加它

## 4. 纸娃娃分层规则

- **整套外观层**（tunic / robe / armor）各自都包含身体集合（`"collections": ["Body", "Robe"]`），每次只显示一个
- **叠加层**（hair / sword / staff）设 `"holdout": ["tunic"]`，被身体挡住的部分自动挖空
- 层名就是游戏里的名字：新增外观或武器后，要同步修改 `scripts/mir_player.gd` 的 `OUTFITS / OUTFIT_NAMES / WEAPONS / WEAPON_NAMES`
- 怪物通常只有一层（如 `ghoul`），加 `shadow: True`
- 武器从护肩等比身体宽的部件后面穿过时，会画在护肩上面（holdout 只包含身体）。这是已知取舍，
  别给武器加盔甲 holdout：换上长袍时武器会出现缺口

## 5. 渲染与烘焙参数

- 角色统一用 `CHAR`：`OBLIQUE` 的俯角（asin(2/3)）+ `pixels_per_unit 64` + 较暗较硬的光
- 帧尺寸：主角 240×288、锚点 (0.5, 0.62)；怪物 208×256、锚点 (0.5, 0.6)。
  脚下要留约 100 px：**朝北（d06）死亡时是朝镜头倒下**，躺平的身体在脚下方约 80 px。
  看攻击第 2 帧（剑举过头）和所有方向的死亡最后一帧有没有被裁掉，被裁掉就加大
- 烘焙：`bake-sprites ... --matte 000000 --alpha 0.3`（见 `bake.sh`），得到暗色描边
- 调色板由所有渲染图自动生成，带 `--tint`（夜晚色调）。新角色有大面积新颜色时，重新跑完整的 `bake.sh`

## 6. 审图清单（预览和最终都要过）

- [ ] 头身比约 7–7.5，腿长约占身高一半，肩宽约 2 个头宽
- [ ] 走路：膝盖弯曲、脚不滑步、手臂反向摆动；长袍随腿摆，没有腿穿出袍子
- [ ] 待机：武器握在手里，刀尖朝前下方；法杖竖直
- [ ] 攻击：有蓄力（举过头）和斩下两个姿势，第 3 帧是挥下去的那一刻
- [ ] 8 个方向都看过（全量渲染后用 `--dirs 0,1,2,3,4,5,6,7`），没有方向出现武器穿过头部之类的错误
- [ ] 帧内没有被裁切的部分
- [ ] 进游戏截图：角色约 90 px 高，有暗色描边，阴影半透明；白天和夜晚都看一遍
- [ ] 测试通过

## 7. 已知的坑

- 2 方向预览的 d01 是**朝西**
- 预览只有东西两个方向，看不出“朝镜头倒下”被裁切的问题；全量渲染后一定要看 d06 的死亡动作
- `bind` 只按距离分配权重：袍子下摆如果绑了对侧的腿，会被扯成一片。每件衣服只列它该跟随的骨骼
- `loft` 截面太小会穿模（身体从衣服里露出来），衣服截面要比身体大 0.01 以上
- 渲染输出目录里有 `.gdignore`，Godot 不会导入原图；`renders/` 不进 git，`assets/*.res` 才进
- 全量渲染很慢，先预览，确认没问题再全量
