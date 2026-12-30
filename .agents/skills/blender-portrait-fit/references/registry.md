# 逐图登记与缺口审计

按 [逐图标定](views.md) 保存完整证据。下面的精简索引用于对接选解。每份登记只对应同一身份和同一版共享基准。运行 `python3 -B "$SKILL_DIR/scripts/check_references.py" < registry.json`，也可调用 `check_references.audit(data)`。仅用标准库，不读取图片。

## 可直接运行的合成例子

同批 AI 图中，正面能看清两眼内眦，侧面远眼被遮挡。侧面可辨鼻尖前突，正面无法单独确定其深度。斜侧保留能核验的下颌。选择取决于相应部位的造型一致性、清晰度、可见性、标定稳定性和测量方向。原图和补图都记 `ai`，可选 `origin` 只供追溯，互换标签不影响证据、权重或主视区。示例摘要与标定记录名均为占位值。

```json
{
  "scope":"full", "required_parts":["eye.inner_distance","nose.tip_profile","jaw"],
  "files":[
    {"id":"f1","path":"pair.png","digest":"pair-v1","size":[800,500],"regions":["front","side"]},
    {"id":"f2","path":"angle.png","digest":"angle-v1","size":[400,500],"regions":["angle"]}
  ],
  "views":[
    {"id":"front","kind":"ai","origin":"supplement","pixels":"p1","mirrored":false,"crop":[0,0,400,500],"baseline_visible":true,
     "camera":{"yaw":1,"elevation":0,"roll":0,"yaw_range":[-1,3],"elevation_range":[-2,2],"stable":true,"proof":"g1/front.json"},
     "parts":{"eye.inner_distance":"DESIGN","nose.tip_profile":null}},
    {"id":"side","kind":"ai","origin":"original","pixels":"p2","mirrored":false,"crop":[400,0,800,500],"baseline_visible":true,
     "camera":{"yaw":-87,"elevation":1,"roll":0,"yaw_range":[-90,-84],"elevation_range":[-1,3],"stable":true,"proof":"g1/side.json"},
     "parts":{"eye.inner_distance":null,"nose.tip_profile":"DESIGN"}},
    {"id":"angle","kind":"ai","pixels":"p3","mirrored":false,"baseline_visible":true,"requested":{"yaw":60,"elevation":0},
     "camera":{"yaw":46,"elevation":2,"roll":1,"yaw_range":[43,49],"elevation_range":[0,4],"stable":true,"proof":"g1/angle.json"},
     "parts":{"jaw":"DESIGN"}}
  ]
}
```

## 逐图交代取舍

在项目现有记录中为每个视区列出实得机位和可信范围、可见部位、具体测量 ID、排除的分量、依据、权重、关联控制与验收结果。重建时由测量 ID 反查视区、像素和姿态，再沿事件记录追到接受或回滚的局部修形。重新标定或新增参考后，把改动前后判定保留在各自版本。逐图记录和按部位汇总必须能互相核对。

若两张图只在下巴尖圆上有争议，按所见分别登记 `chin.arc.width`、`chin.height`、`chin.profile.depth`。先检查相机俯角和取弦高度，仍冲突才将宽度记入 conflicts。任一图能可靠约束的高度或侧影仍可使用。若某图根本看不清下巴，它在相应格是 null，不能单独构成反证。

## 使用约定

- 每个文件版本填唯一 `id`、路径、内容摘要、像素宽高和逐区 ID。拼图逐区填半开裁剪框，单区默认整图。先独立清点文件、视区和需求，再填 `views`。工具只核对已声明的清单，无法发现整份遗漏、识别图片内容或核实摘要。
- `pixels` 标识经配准核实的同一像素来源。身份相同、生成时共用输入、机位相近均不足以合并。像素改变的图独立标定，新增角度和部位分别保留，共享证据的权重在测量表内分摊。纯翻转、裁剪或放大共用像素组，选有效范围最全且配准可靠的一条计数，副本给 `copy_of` 指向它、`registration` 指向配准记录，`forward` 和 `inverse` 为正逆二维仿射矩阵头两行按行展平。副本继承机位，不另填相机和目标。局部重叠按独立视区或测量段拆开。
- `camera` 只填实测角和扰动范围，`proof` 指向含投影参数、自由求角、回投及敏感性检查的 G1 记录。缺证保留空值。能辨认基准所需比例、颌缘并已查透视时才设 `baseline_visible`。平视默认 ±10°，预先调整时同时填 `level_limit` 和 `level_reason`。工具不使用 `requested` 判断覆盖，不复算 G1。只部分稳定的分量单列人工复核。
- `parts` 按侧、组织、分支与可辨方向命名。仅把可拟合的证据写为 `DESIGN` 或实拍 `photo` 的 A/B。其余填 C、D 或 `null`，另存依据。清障图加 `"purpose":"clear","exposed":["ear.L"],"changed":["hair.temple.L"]`，相应 `parts` 可写 `{"ear.L":"DESIGN","hair.temple.L":null}`。所有图都登记实际漂移的部位。待消歧时顶层加 `"conflicts":[{"part":"jaw","views":["a","b"]}]`，用精确到分支和方向的 ID，此项在本轮所有视图暂停，第三张同名项不能靠票数解锁。其他相容部位照用。复核后记录解决依据并换版。截图 `screenshot`、自渲染 `render` 只诊断，明确指定的部位可用 `user_design` 按部位附用户指令出处并记 DESIGN，仍不补角。
- 用户指定的留验视区及像素副本全部设 `holdout:true`。冻结前仅登记清单与隔离信息，顶层 `frozen` 记录冻结的最终解版本后才单独标定。逐图 `inputs` 记补图输入视区 ID，顶层 `uses` 按用途列实际使用的视区 ID 数组，包含工作标定、设权、定容差、调形、选解和停止。未申报使用无法审计。留验若已参与调优，改记 `holdout:false,tuned:true` 并披露。
- `full` 固定查 front、oblique、profile。局部或按主文分流的子任务用 `partial` 或 `local`，以 `required_angles` 和 `required_parts` 声明相关方向和部位。两项分别检查。需要绑定方向时使用带方向的部位名，并在测量表核实对应机位。

输出 `coverage`、`missing_angles`、`unresolved`、`missing_parts`、`copies`、`holdouts` 和 `issues`。后续只取 `usable` 中各视区的 `targets`。READY（退出 0）仅说明声明的登记覆盖满足，不能证明 G0、G1 或相似度通过。INSUFFICIENT（1）列出缺口，保留可用分量，按主文分流。INVALID（2）表示登记冲突、泄漏或输入错误，清空拟合支持，先修登记。
