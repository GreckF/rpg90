---
name: mir-scenery
description: Create or change scenery (houses, shops, walls, trees, bushes, other large props) for the late-90s 2D-MMO ("传奇式") look of this repo's examples/mir_style, using the code-only Blender scenery kit (mir_scenery.py), diagonal placement with IsoSlicedProp, and the RetroIso bake pipeline. Use when asked to add/modify buildings or trees, place buildings diagonally, fix depth sorting around big props, or make scenery "feel more like" classic 2D MMOs.
---

# 传奇式场景制作（mir-scenery）

“边境村”示例（`examples/mir_style/`）里的房子和树都用 Blender Python **从代码生成**，再由 RetroIso 烘焙。
角色的做法见 `mir-character` skill，场景沿用同一套原则：**写实比例、零件多、材质脏、对比强、深色细边**。

开始前先读：
- `examples/mir_style/blender/mir_scenery.py`：场景工具包（材质、房子、屋顶、窗、树）
- `examples/mir_style/blender/make_mir_assets.py` 的 `render_scenery`
- `addons/retro_iso/runtime/iso_sliced_prop.gd`
- `docs/TUTORIAL_MIR.md` 第 4 节

## 0. 原创性（必须遵守）

只借鉴类型和年代感：东亚乡村的木构、瓦顶、灯笼都是通用元素。**不要**复刻任何具体游戏的建筑、地图、招牌或配色。
招牌、幌子保持空白或用自己编的图案，不写现成游戏里的店名。

## 1. 目标特征清单

1. 真实尺度：1 单位 = 1 格 ≈ 1 米多；墙高约 1.75，人物 1.85 高，门约 1.3 高
2. 结构可读：台基 → 木构架（角柱、檐檩、腰枋）→ 墙 → 屋顶，各自是独立零件，颜色互相区分
3. 屋顶是画面主体：下凹坡面、起翘的檐角、瓦垄和瓦行、正脊和上卷的脊端、瓦当、博风板
4. 每栋房子至少 4–6 个生活细节：灯笼、柴垛、水缸、草垛、木桶、货物、布篷
5. 材质“脏”：墙脚返潮发黑（按世界 Z 混色）、木头有纹理和灰白的风化斑、石头有缝
6. 斜放（±45°）：两面墙可见，屋顶的体积和剪影最好看
7. 树：参差的透明叶缘 + 不透明的叶团芯 + 按叶团外法线着色（亮面/暗面分明）+ 团间暗缝
8. 与角色同样的强对比光（`SCENE`），同样的 `--matte 000000` 深色细边
9. 投影阴影：`shadow: True`，每个物体单独一个精灵集

反例（第一版的问题）：方盒子房子 + 三角屋顶、绿色球体拼的树、平光、材质干净、房子和网格对齐摆放。

## 2. 工作流

1. 在 `mir_scenery.py` 写/改构建函数，统一在局部坐标里建：长边沿 X，门朝 -Y，原点 = 房子中心，地面 z=0
2. 用 `turn(col, angle)` 整体转向；用 `rotate_pts` 把占地轮廓、挂点转到同一角度并返回
3. 在 `make_mir_assets.render_scenery` 里注册：每个物体一个 `ris.render(...)`，图层里带 `footprint` / `markers`
4. 预览：`python examples/mir_style/blender/make_mir_assets.py --only scenery --preview`（24 采样，约 2–3 分钟），
   把 `_shadow` 以 45% 黑垫在底下、在草地色背景上拼图检查
5. 正式渲染（64 采样）→ `examples/mir_style/bake.sh`（新素材名加进第 3 步循环，必要时加进 `--weight`）
6. 在 `village.gd` 里放置，截图检查白天、夜晚、人物在房子前后左右
7. 更新教程截图（`docs/images/mir/scenery.png`、`behind.png`）

## 3. 工具包速查（`import mir_scenery as ms`）

| 函数 | 用途 |
|---|---|
| `ms.scenery_mats()` | 全部场景材质：`plaster(2)`、`timber(_red)`、`plank`、`bark`、`pine_bark`、`stone`、`tile(_brown)`、`paper`、`lantern`（自发光）、`iron`、`cloth(_red)`、`straw`、`clay`、`leaf(2)`、`needle`、`core(2)`、`pine_core` |
| `ms.house(name, M, kind, angle, w, d)` | `kind="house"` 民居 / `"shop"` 铺子；返回 `(footprint, markers)`，已转好角度 |
| `ms.tiled_roof(name, M, col, length, span, rise, eave_z, overhang, lift, tile)` | 两坡瓦顶（含脊、瓦当、博风板），返回檐口高度 |
| `ms.lattice_window(name, M, col, cx, y, cz, w, h, axis)` | 格子窗；`axis="x"` 在 -Y 墙，`"y"` 在 ±X 山墙（按 y 的正负判断朝向） |
| `ms.box / beam / grid_surface / mesh_obj` | 按范围建盒子、两点间的圆/方木、参数曲面 `fn(u,v)->(x,y,z)` |
| `ms.barrel / firewood` | 木桶、靠墙的柴垛 |
| `ms.broadleaf(name, M, seed, height, spread, leaf)` | 阔叶树：树干、根、4–6 根主枝 + 小枝，每个枝端一个叶团 |
| `ms.pine(name, M, seed, height)` | 松树：分层下垂的枝条 + 针叶卡 + 扁平叶团芯 |
| `ms.leaf_cards(name, mat, center, radii, n, size, col, up, droop, shell)` | 在椭球里撒 n 张叶片卡，写入面属性 `rand`（色差）和 `cn`（着色法线） |
| `ms.core(name, mat, center, radii, col)` | 叶团内的不透明“芯” |

叶片材质 `leaf_material(name, dark, light, stretch, density, size, translucent, shape)`：
UV 里用 Voronoi 画叶子（`size` 越大越密，`stretch` > 1 变成针叶），`shape` 改变整张卡的外形（针叶用 `(2.2, 1.0)` 的窄椭圆）。

## 4. 斜放与排序

- 角度：`+45` → 长边向右上延伸，门朝右下（`*_se`）；`-45` → 门朝左下（`*_sw`）。只做朝向镜头的两种
- 前墙朝哪边，哪边的山墙就可见：+45 时看得见 -X 山墙，-45 时看得见 +X 山墙。两侧山墙都要有细节
- 图层配置：`{"name": n, "collection": n, "footprint": [[x, y], ...], "markers": {"lantern0": [x, y, z]}}`
- 游戏里用 `IsoSlicedProp`（不要用 `IsoProp`）：原点 = 房子中心所在的格子；`get_footprint_cells()` 返回要 `world.block` 的格子偏移；
  `meta["markers"][layer][name]` 是 `Vector3(x, 地面 y, 高度)`，灯光放在 `(x, y)`
- 竖条宽 = 格宽 48，`strip_phase` = 24（原点在格子中心时条带边界落在格子边上）
- 占地轮廓用台基外沿；伸出去的屋檐不算，否则会挡住本该能走的格子
- 小道具贴着墙放；离墙太远的东西（例如铺子的布篷、旗杆）在轮廓之外，会按所在列的轮廓前沿排序，放之前想清楚

## 5. 渲染与烘焙参数

| | 房子 | 树 |
|---|---|---|
| frame_size | 384×336 | 320×320 |
| anchor | (0.42, 0.64) | (0.42, 0.86) |
| 光 | `SCENE`（环境 0.15，主光 5.0） | 同左 |
| samples | 64（预览 24） | 64，`transparent_bounces=48` |
| 烘焙 | `--matte 000000 --alpha 0.3` | 同左 |

主光从左前上方来，影子落在右后方：锚点 x 偏左（0.42），右侧多留空间。

## 6. 审图清单

- [ ] 剪影：屋顶占画面一半以上，檐角起翘明显；树冠边缘参差，不是圆球
- [ ] 明暗：亮面/暗面/投影三层清楚；树冠有亮的顶部和暗的底部、团间暗缝
- [ ] 材质：墙脚脏、木头有纹理、瓦顶有瓦垄（放大 2 倍看）
- [ ] 比例：门比人物矮一点点、窗台在人物胸口
- [ ] 夜里：灯笼附近亮，房子其余部分正常变暗；没有大片噪点（不行就调 `--weight`）
- [ ] 排序：人物在左墙前、右墙前、房后、檐下各站一次截图；走到房后时房子半透明
- [ ] 占地：人物走不进房子，也不会被看不见的格子挡住
- [ ] 影子没有被画框切掉（看 `_shadow` 图的边缘）

## 7. 已知的坑

- 同一个精灵集里放多个变体，阴影会叠在一起（阴影 pass 一次显示所有图层）→ 每个物体单独渲染
- 叶片卡用随机法线着色 = 满屏噪点 → 用面属性 `cn`（叶团外法线）
- 只有叶片卡的树冠太透、发灰 → 加 `core`
- 透明叶片卡层数多时深处发黑 → `transparent_bounces` 调高
- 墙的脏污用物体坐标的话，每个盒子的原点不同，脏污高度会乱 → 用世界坐标（Geometry → Position）
- 节点名冲突：材质函数里的局部变量别和参数同名（`weather` 那次）
- 改了 `render_iso_sprites.py` 后要重新启动渲染进程，已经 import 的旧模块不会更新
