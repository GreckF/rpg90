# 发布到 Godot Asset Library

Godot 的 Asset Library 不托管文件，它记录的是“某个 Git 仓库的某个提交”，用户安装时下载的是该提交的压缩包。所以发布流程是：**把仓库推到公开的 GitHub/GitLab → 在 godotengine.org 提交条目 → 每次更新提交新的版本号和 commit**。

## 1. 仓库准备（本仓库已经做好）

- 插件位于 `addons/retro_iso/`，包含 `plugin.cfg`（name / description / author / version / script）和 `LICENSE`。
- `.gitattributes` 用 `export-ignore` 排除了 demo、docs、tests、tools、project.godot。压缩包里只剩 `addons/`、`README.md`、`LICENSE`，用户安装时不会把 demo 混进自己的项目。
- 所有脚本都有 `class_name` 和图标；插件启用时会自动注册全局 shader uniform，不需要用户手动配置。

> 如果你也想把 demo 作为一个独立条目发布（Asset Library 的“Projects / Demos”分类），可以另开一个分支或仓库，不加 `export-ignore`。

## 2. 发布前检查

```bash
godot --headless --editor --path . --quit-after 300
godot --headless --path . --script res://tests/run_tests.gd     # 应输出 0 failures
git archive --format=zip HEAD -o /tmp/retro_iso.zip && unzip -l /tmp/retro_iso.zip   # 确认只有 addons/ README LICENSE
```

把 `plugin.cfg` 中的 `author` 改成你的名字或组织名，把 `LICENSE` 中的版权人也改掉。然后打 tag：

```bash
git tag v0.1.0 && git push origin v0.1.0
```

## 3. 提交条目

1. 用 GitHub 账号登录 <https://godotengine.org/asset-library/asset>，点击 **Submit Assets**。
2. 填写：
   - **Asset Name**：RetroIso
   - **Category**：2D Tools（或 Shaders）
   - **Godot version**：4.3
   - **Version**：0.1.0（和 plugin.cfg 保持一致）
   - **Repository host / URL**：你的公开仓库地址
   - **Download commit**：v0.1.0 这个 tag 对应的**完整 commit hash**
   - **Icon URL**：一张 128×128 以上的 PNG 的 raw 链接（例如 `docs/images/hero.png` 的裁剪图，需要放在仓库里并使用 raw.githubusercontent.com 链接）
   - **License**：MIT
   - **Description**：可以直接使用 README 第一段和功能列表
   - **Previews**：上传 `docs/images/` 中的截图和 walk.gif 链接
3. 提交后由社区审核（通常几天）。审核通过后，用户就能在编辑器的 AssetLib 标签页里搜索到并一键安装。

## 4. 更新版本

修改 `plugin.cfg` 的 version → 提交 → 打新 tag → 在 Asset Library 条目页点击 **Edit**，填写新的 version 和 commit hash → 再次进入审核。

## 5. 其他分发渠道

- **GitHub Releases**：上传 `git archive` 生成的 zip，用户解压后得到 `addons/retro_iso/`，复制进项目即可。
- **新版资源商店**（Godot Asset Store，beta）：同样基于 Git 仓库，流程类似。
