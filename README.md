# RetroIso — 90 年代预渲染等距画面工具包（Godot 4 插件）

![RetroIso demo](docs/images/hero.png)

RetroIso 是一套**完整的管线 + 运行时**，用来在 Godot 4 里重现早期《暗黑破坏神》《辐射》《博德之门》《传奇》那种“预渲染 3D → 低分辨率 2D 精灵 → 256 色调色板”的画面质感。

它不是一个滤镜，而是把当年那套工作流拆成了可复用的环节：

```mermaid
flowchart LR
    A[Blender 模型 + 骨骼动画] -->|render_iso_sprites.py<br/>正交 2:1 相机 · 8/16 方向 · 分层 · 阴影 pass| B[PNG 序列 + manifest.json]
    B -->|RetroIso 烘焙器<br/>编辑器面板 / CLI| C[IsoSpriteSet .res<br/>1-bit alpha · 调色板量化 · 裁边 · 去重 · 图集]
    B -->|中位切分| P[RetroPalette<br/>256 色 + 3D LUT]
    C --> D[IsoActor / IsoProp / TileSet]
    P --> E[RetroScreen<br/>灯光 + 调色板后处理]
    D --> E
```

左：原始精灵（无 RetroScreen）　右：地面投影光照 + 调色板 LUT

![compare](docs/images/compare.png)

![walk](docs/images/walk.gif)

## 功能

**离线管线**
- **Blender 转台渲染脚本**（`addons/retro_iso/blender/render_iso_sprites.py`）：正交相机，30° 仰角得到标准 2:1 菱形地砖；1 个 Blender 单位正好等于一块 64×32 的地砖；支持 8/16 方向、多动作、关键光固定在屏幕左上（灯光随相机旋转）、单独的阴影 pass。
- **纸娃娃分层渲染**：每个装备层单独渲染，身体作为 holdout 遮挡，所以“剑在身后”的像素会被正确挖掉，叠回去和整体渲染完全一致，又能自由换装（传奇式）。
- **烘焙器**：1-bit 透明（硬边轮廓）、量化到调色板（无 / Bayer 有序抖动 / Floyd–Steinberg）、按不透明区域裁边、相同帧去重、打包成图集，并以无损方式嵌入 `.res`，一个文件即可使用。
- **调色板**：读取 `.gpl` / `.pal` / `.hex` / 图片；可以用中位切分从你自己的渲染图生成调色板（当年按关卡做调色板就是这么做的）；支持命名区间（如 `fire`），用于调色板循环。
- **编辑器面板 + 无界面 CLI**，方便接入构建脚本和 CI。

**运行时**
- `RetroScreen`：全屏后处理，通过 3D LUT 把每个像素压回调色板（每像素只需一次纹理采样），带可选有序抖动、受击闪屏、暗角、扫描线。UI 放在更高的 CanvasLayer 上即可不受影响。
- **地面投影光照**：灯光是地面上 2:1 的椭圆，线性衰减并分级（暗黑式“光照半径”）。地板逐像素受光；角色和道具按**脚下位置**整体受光，所以柱子不会出现“顶部变黑”的问题。
- `IsoActor`：多方向、多动作的纸娃娃角色，支持装备显隐、抖动阴影、动画信号。
- `IsoProp`：静态道具，玩家走到身后时自动变成网格状的“纱窗式”半透明（抖动透明，保持 1-bit 风格）；可带地面阴影。
- `IsoSlicedProp`：斜放的大型建筑。按渲染时给出的占地轮廓切成一格宽的竖条，每条在自己那一列的前沿参与 Y 排序，人物绕着斜放的房子走也能正确遮挡。
- `RetroCycleSprite`：调色板循环（火焰、熔岩、水），同一张图可以配合任何定义了同名区间的调色板使用。
- `IsoMath`：等距坐标换算，屏幕向量到 8/16 方向，以及“地面速度”换算。

## 安装

1. 把 `addons/retro_iso` 复制到你项目的 `addons/` 下（发布到 Asset Library 后也可以直接在编辑器的 AssetLib 里安装）。
2. 打开 **项目 → 项目设置 → 插件**，启用 **RetroIso**。插件会自动在项目设置里注册光照所需的全局 shader uniform。
3. **项目 → 工具 → RetroIso: Configure Project**（或在 RetroIso 面板里点击按钮）：设置 640×360 内部分辨率、viewport 拉伸、整数缩放、最近邻过滤、像素对齐。

需要 **Godot 4.3+**。已在 Compatibility 渲染器下测试；着色器没有用到渲染器特有的功能，Forward+ / Mobile 应该同样可用。离线渲染需要 **Blender 4.2+**（已在 5.3 上测试）。

## 五分钟上手

```text
1. Blender：角色面朝 -Y，原点在脚底；每个装备放一个 collection；动画做成 Action。
2. 写一个 config.json（见 docs/WORKFLOW.md），运行：
   blender knight.blend -b -P addons/retro_iso/blender/render_iso_sprites.py -- config.json
3. Godot → RetroIso 面板：选择 manifest.json + 调色板 → Bake → knight.res
4. 场景：RetroScreen + TileMapLayer(material = lit_ground.tres) + 开启 y_sort 的 Node2D
        └─ IsoActor(sprite_set = knight.res) + RetroLight
5. UI 放在 layer > 50 的 CanvasLayer 上。
```

```gdscript
# 点击移动（暗黑式），按“地面速度”行走，并朝向移动方向
var step := IsoMath.ground_to_screen(IsoMath.screen_to_ground(target - actor.position).normalized() * speed * delta)
actor.position += step
actor.face(step)
actor.play(&"walk")

actor.set_layer_visible("axe", true)        # 换装
actor.set_layer_visible("sword", false)
$RetroScreen.flash(Color.RED)               # 受击闪屏
```

完整流程、参数说明和美术建议见 **[docs/WORKFLOW.md](docs/WORKFLOW.md)**。

## Demo

仓库根目录就是一个 Godot 项目：用 Godot 4.3+ 打开并运行即可。左键行走，右键/空格攻击，`1`–`6` 切换调色板、光照、抖动、武器、调色板方案、光照分级，`F` 闪屏。

Demo 里所有素材（骑士、地砖、柱子、木桶、火盆）都由 `demo/blender/make_demo_assets.py` 用基本几何体程序化生成，没有任何外部素材。重新生成：

```bash
blender -b -P demo/blender/make_demo_assets.py        # 或：python demo/blender/make_demo_assets.py（pip install bpy）
GODOT=/path/to/godot ./demo/bake_demo.sh
```

## 示例：传奇式 2D 网游画面

![边境村](docs/images/mir/night.png)

`examples/mir_style/` 是一个完整的小场景：48×32 矩形格斜俯视、按格行走、纸娃娃换装、怪物 AI 与掉落、火球、昼夜切换、写实比例的蒙皮人物。手把手教程见 **[docs/TUTORIAL_MIR.md](docs/TUTORIAL_MIR.md)**。

```bash
godot --path . res://examples/mir_style/scenes/village.tscn
```

让 AI 制作新角色（外观、武器、怪物）时，可以使用仓库自带的 Claude Code skill：[`.claude/skills/mir-character`](.claude/skills/mir-character/SKILL.md)。房子和树用 [`.claude/skills/mir-scenery`](.claude/skills/mir-scenery/SKILL.md)。

## 目录

```
addons/retro_iso/          ← 插件本体（发布的就是这个目录）
  blender/                 Blender 渲染脚本
  core/                    RetroPalette · IsoSpriteSet · IsoMath · 烘焙器 · RetroLighting
  runtime/                 RetroScreen · RetroLight · IsoActor · IsoProp · IsoSlicedProp · RetroCycleSprite
  shaders/                 后处理 / 受光精灵 / 调色板循环
  editor/                  面板 · 调色板导入器 · 项目设置
  cli/                     无界面 CLI
  palettes/                ashen256.gpl（256 色）· crypt32.gpl（32 色）
  materials/               lit_ground / lit_foot / unlit 预设材质
demo/                      Demo 场景、Blender 素材脚本、烘焙脚本
examples/mir_style/        传奇式网游示例（见 docs/TUTORIAL_MIR.md）
docs/                      工作流文档、教程、发布指南
tests/                     无界面测试（CI 中运行）
```

## 测试

```bash
godot --headless --editor --path . --quit-after 300   # 首次：导入项目
godot --headless --path . --script res://tests/run_tests.gd
```

## 许可

MIT，见 [LICENSE](LICENSE)。Demo 素材同样是原创并以 MIT 发布。本项目借鉴的是那个年代的**技术**（预渲染、索引色、调色板循环、分级光照），不包含也不模仿任何特定游戏的美术、角色或资源。
