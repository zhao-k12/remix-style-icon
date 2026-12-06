# Remix 风格图标制作

用于制作和审查与 Remix Icon 协调的 B 端 UI 图标。默认输出原创、单色、透明的 24 × 24 SVG，提供线性和填充两版。流程覆盖主题识别、构图、线面关系、原尺寸辨识，以及与同类图标的并排对照。

## 使用

将本仓库作为 `remix-style-icon` 技能目录，交给支持 `SKILL.md` 的客户端。可以直接提出「生成碳排放图标，提供线性和填充 SVG」或「审查这组菜单图标在 16 px 下的识别度和风格一致性」。

- [SKILL.md](SKILL.md) 包含绘制、检查和交付流程。
- [references/](references/) 包含构造准则和 Remix Icon 样本研究。
- [assets/examples/](assets/examples/) 提供原创示例。

## 本地检查

脚本使用 Python 3 标准库。在仓库根目录运行以下命令。

```sh
python scripts/check_icons.py assets/examples --require-pairs --preview preview.html --hide-names
```

预览会展示 16、20、24 px 下的线性与填充效果。每个对照 SVG 可通过 `--reference <文件>` 加入预览。

需要官方参照时，从 [Remix Icon 源码](https://github.com/Remix-Design/RemixIcon/tree/v4.9.1) 准备带有 `icons/` 的本地目录。下面的命令使用 4.9.1 作为参照。

```sh
git clone --depth 1 --branch v4.9.1 https://github.com/Remix-Design/RemixIcon.git ../RemixIcon
python scripts/prepare_references.py .icon-references cloud-line cloud-fill --remix-root ../RemixIcon
```

使用项目自己的 Remix Icon 快照时，可传入 `--registry <快照库目录>`。官方图标和许可见 [Remix Icon 项目](https://github.com/Remix-Design/RemixIcon)。
