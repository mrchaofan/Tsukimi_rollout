# Blender 官方头模与写实肖像流程

## 官方资产能提供什么

[Human Base Meshes v1.4.1][bundle] 的内置 README 标明最低版本为 Blender 4.2，包内资产按 CC0 发布。许可范围不延伸到参考照片、外部纹理和其他角色工程。[Blender Studio 视频][intro] 介绍初版资产包。下表依据 v1.4.1 文件核对，只统计头部主网格的基础顶点和面，排除眼球、细分结果与其他配件。版本不同时以实际文件为准。

| 资产浏览器中的名称 | 顶点 / 面 | 用途与形态键 |
| --- | ---: | --- |
| `Head (Animation) - Realistic` | 3242 / 3234 | `GEO-head_animation_realistic`，本项目新建首选，布线为绑定和表情变形优化，无形态键 |
| `Head (Sculpting) - Realistic` | 3307 / 3300 | `GEO-head_sculpting_realistic`，布线为多级雕刻优化，无形态键 |
| `Head - Generic Topology` | 318 / 316 | 通用低模，除 Basis 外有九个示例形态键，其中三个写实示例为 `Real_MALE`、`Real_FEMALE`、`Real_Kid` |

[写实头作者][neutral]介绍了中性头的设计和眉眼、下巴周围的走线。两个写实头按用途命名，名称本身不代表两种不同的长相。动画版的布线便于后续制作表情，使用前仍需单独检查绑定状态。[通用头作者][keys]用形态键混合出整体造型，再进入雕刻。示例键影响多个部位，不能独立控制每项五官尺寸。

## 只读核实本机资产

可在独立后台进程运行 [inspect_base.py](../scripts/inspect_base.py)。下例中 `BUNDLE` 是解压后的 .blend 文件，`OUT` 是工作区尚不存在的 JSON 文件。把 `blender` 换成本机可执行程序路径。

```sh
blender -b --factory-startup --offline-mode --disable-autoexec --python-exit-code 3 \
  -P "$SKILL_DIR/scripts/inspect_base.py" -- "$BUNDLE" --out "$OUT"
```

按 `head_candidates` 找到候选，用 `meshes` 核对原笼、形态键、修改器和 UV。对照 v1.4.1，`topology_and_positions` 表示编号、连接和局部坐标均匹配，`topology_only` 表示形状有变，`name_only` 只提示同名。保留并人工区分重名和改版。签名不证明资产来源，也不含多级雕刻的高层结果。另按实际修改器栈求值。

## 如何按参考挑起点

**新建优先用写实动画头。** 其眼睑和唇周走线适合局部形变，静态任务也适用，无需额外制作绑定或动作。两种写实头都按[本次几何与图像](head-fit.md)重新建立对应。资产核验不提供解剖标注。先在 `head_candidates.realistic_animation` 查找 `topology_and_positions`，核对实际参与拟合的网格与来源。报告头部、眼球、头发、衣装和身体的实际来源，不将头部来源推广到全身。

确需比较时，以实际形状与可改性判断。需要表情时，观察闭眼和闭口时眼睑和唇周是否留够了自然折叠所需的边线。静态近景检查鼻翼、唇峰与眼角的过渡。若默认头不适配且允许换模，记录对照依据、选用对象及新映射。两种写实头都能用于静态项目，不能按角色是否绑定推断底模。

建议先去掉发型和材质干扰，统一尺度、头部姿态、焦距和取景，用同一组相机比较候选。正面看颧宽、眼距、下颌收窄和下巴长度，侧面看额头坡度、鼻尖、唇与颏的前后位置，斜面看眼眶深度和颊部转折。先比较可见表面，再评估眼睑与唇周的布线是否适合后续变形。不要用低模控制点直接与另一候选的细分表面比较。两视图冲突时先检查透视与表情，缺少侧面时标出无法确定的深度。

把可用斜侧视图也纳入拟合与逐步复核。只有用户要求时才隔离独立留验图。例如正面下巴已对齐、侧面仍前突，就在侧面调颏部纵深，再回正面验证宽度没有改变。若每个候选都在同一个方向偏离，可先查相机俯仰和头部旋转。记录选择理由、尚未匹配的区域以及下一步要改的形状，避免依靠顶点数量判断相似度。

## 从大形到细节

[Blender Studio 的写实角色流程][design]先改整体比例，用多份参考核对眼球、牙齿的尺度和面部不对称。设计稳定后，再决定是否[重新布线][retopo]。这套方法来自角色制作，该教程未提供从照片自动拟合头型的步骤。

实际操作建议保留可回退的基础网格。使用通用头时，先保留原来的形态键，在单独副本上将选好的混合结果固定为基础形状，再做多级雕刻。[Multires 手册][multi]中的 Sculpt Base Mesh 允许预览高层细节时改底层大形。分别检查视口、雕刻与渲染级别。Delete Higher 会删除高层，Reshape 要求拓扑和顶点编号匹配，不能在两种写实头之间直接复制。若需转移已有细节，另用[表面重投影][project]，重点复查上下唇、眼睑与鼻翼内外侧是否贴错。

## 原生毛发曲线 Hair Curves

[开发者博客][hair]和[角色梳发示范][groom]展示了手工梳理与几何节点组合的做法。建议先按发际线、分缝与遮挡关系画少量导向线，分区检查耳前、刘海、后脑和发尾，再插值加密。已有密集发丝时先试局部梳理，避免重复加密。[聚束][clump]后检查是否跨过分缝或改变目标剪影。按实际头部比例调导向线间距，先在一小片头发上比较聚束前后的发尾位置。若近处发丝被拉向远处，先缩小间距或明确指定各束的导向线。以固定光照分别看灰模和发丝材质，区分发量不足与高光反射造成的亮斑。

[插值][interp]之后若接 [Deform Curves on Surface][deform]，开启 Resting Surface。核对绑定表面、UV 图、网格的 `rest_position` 和每根曲线的 `surface_uv_coordinate`。表面使用 Subdivision Surface 时按手册将 UV Smooth 设为 None。改动头皮或 UV 后试一次小幅形变，检查发根漂移、穿皮和耳侧空隙。

[bundle]: https://download.blender.org/demo/asset-bundles/human-base-meshes/human-base-meshes-bundle-v1.4.1.zip
[intro]: https://www.youtube.com/watch?v=qSR-qK2vRQY
[neutral]: https://devtalk.blender.org/t/asset-bundle-base-meshes/21535/55
[keys]: https://devtalk.blender.org/t/asset-bundle-base-meshes/21535/259
[design]: https://studio.blender.org/training/realistic-human-research/design-sculpting/
[retopo]: https://studio.blender.org/training/realistic-human-research/retopology/
[multi]: https://docs.blender.org/manual/en/5.2/modeling/modifiers/generate/multiresolution.html
[project]: https://studio.blender.org/training/realistic-human-research/reprojection-sculpt-layers/
[hair]: https://code.blender.org/2022/07/the-future-of-hair-grooming/
[groom]: https://www.youtube.com/watch?v=Kx88edAbiek
[interp]: https://docs.blender.org/manual/en/5.2/modeling/geometry_nodes/hair/generation/interpolate_hair_curves.html
[deform]: https://docs.blender.org/manual/en/5.2/modeling/geometry_nodes/curve/operations/deform_curves_on_surface.html
[clump]: https://docs.blender.org/manual/en/5.2/modeling/geometry_nodes/hair/guides/clump_hair_curves.html
