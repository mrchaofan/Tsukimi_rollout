# 连接 Blender 并自动迭代

按[初模实测与选形](head-fit.md#初模实测与选形)建立候选，核对标注与当前网格的对应关系。根据实际拓扑和标定机位绑定控制，连接 Blender 求值、测量与回滚，记录每轮结果和停止原因。

## 一次迭代需要哪些输入

1. 按[逐图登记](registry.md)保留全部视区，按[部位表](parts.md)和[测量细则](measurements.md)冻结标注和 G2 清单。完整登记若为 INSUFFICIENT，保留原判定。按主文允许继续时，派生仅含可独立推进需求的 local 登记，保留全部视区、排除项及冲突，只调整本轮 required_parts 和 required_angles。不得拿局部覆盖冒充全头通过。INVALID 先修登记。
2. 取同一中性副本。对准稳定的真实表面，标注承托面、作用区、过渡带、保护区和分支。每个控制先从同一基线试正、负、半步并恢复。用 [check_response.py](../scripts/check_response.py) 核对实际响应。只把可辨、获准、有效的变量交给自动搜索。多区一起偏移先回查 G1。
3. 冻结搜索计划，另存实际评分所用的完整 [阶段计划](replay.md)。两表在生效 ID、权重、硬项和候选判据上逐项对应。用 [check_targets.py](../scripts/check_targets.py) 核对应测、实测和实际用于选解的集合。搜索计划只负责试步和取舍，无法发现未登记的五官。
4. 在 Blender 进程中把本技能的 `scripts` 绝对路径放入 `sys.path`。读入 [ShapeControls](../scripts/blender_controls.py) 和 [refine](../scripts/refine.py)。用项目实际测量回调运行，参数按下文。Blender 内置 Python 若缺 Pillow，可让已有含 NumPy、Pillow 的普通 Python 环境按事件处理掩膜与复算，通过本地数据交换。执行检验后恢复最佳有效解，重新实测交接和重开，逐项复算。示范见 [Blender 自测](../scripts/smoke_blender.py) 与[局部修形到重开](../scripts/test_refine_replay.py)。

## 参考权重

先判造型相容、层次、镜像、遮挡、测量方向和机位稳定性。分不清的分量暂停，能辨认的分量照用。来源标签和生成顺序只进追溯表。每项按稳定 ID 固定顺序计算。换标签和换顺序时，从测量表重新建权，再比较全部候选及取舍，不能只比较预先写死的两个总分。

对同一特征同一方向、同单位的绝对误差，可以调用 `view_weights(registry, observations, budget=1.0)`。按每个有效视区 ID 传 `{"part":"jaw.arc.L","sigma":1.2,"group":"left-oblique"}`。sigma 是用重复标注、分割及机位扰动估出的正误差尺度。避免同时在误差中再次按同一 sigma 白化。证据有新增方向时独立分组。仅同一测量信息的相关变体共享 group，确证完全重复的像素在登记阶段就去重。

- 每组按组内最大 `1/sigma` 分配该特征的预定总权重，组内再按各自的 `1/sigma` 分摊。此方法用于绝对误差，其他损失按原登记口径确定权重并复算。
- 两个独立视角等质时各占一半。同一视角有两张等质且高度相关的变体，另一独立角度同等清晰，则前两张各占四分之一，另一张占一半。初图和新增图可落在任意位置。仅因共享生成输入不能判成同一组。

## 实际控制和测量

`ShapeControls(obj, keys)` 用于 Blender 5.2 中对象模式、独占可编辑网格、相对身份形态键的工作副本。加入当前视图层，固定帧，禁止其他动画、驱动或 NLA 同时写这些值。两款写实头均需先建控制。由原笼 Basis 坐标和有界局部位移写入身份键，使用 `shape_key_add(from_mix=False)` 后立即显式设定登记的起值。Blender 5.2.3 实测新增键可能从 1 开始。原有身份或表情照原登记保留。动作归零按主文 §3.0。

- `snapshot()` 返回完整受控值。每次 `apply(values)` 写全部绝对值，刷新依赖图并回读校验。仅恢复所列控制。若还改动原笼、姿态、曲线、绑定或缓存，编写同接口适配器，确保每次从冻结的完整状态重建，任何异常能还原。禁止在上一次试解上反复累加位移。
- `vertices()` 取视口求值后的世界坐标数组。另查实际面连接、法向、首命中、响应和修改器级别。原笼编号不能直接套到多级精度输出上。视口和渲染栈不一致时，按实际交付栈复测。
- 每次 `measure(event_id)` 以当前求值版本独立提取同机位差分、连续弧、锚点、截面和接口数据。将启动 ID、阶段、事件组成唯一主键。按[复算约定](replay.md)先保存运行顺序和原始读数，按冻结规格算真实误差，返回 `{"errors":{"jaw.L.arc":0.7},"gates":{"neck":"PASS"},"evidence":"run7/fit/trial-2"}` 这类结构。示例仅展示字段。必须覆盖全部软项和硬项，不能把测不到的值置零。模型遮挡用预登记的缺失代价及可见性检查。输入轮廓与结构用对应算法实算，不根据控制值猜误差。
- `record(row)` 在决策当时持久化实用值，包括硬项状态、实际贡献、总损失、是否接受、对照版本、取舍理由和证据 ID。事件 ID 在各次调用从 baseline、trial-1 重新开始，持久化时加运行和阶段前缀。保护上限对应独立的硬项，存原始读数和判据。拒绝步同样留证。

## 搜索计划与运行

在本阶段已有合格基线后运行 `result = refine(registry, search, controls, measure, record)`。下列键均位于 search 中。可运行的最小例子见 [test_refine.py](../scripts/test_refine.py) 的 plan 和 RefineTests。

| 字段 | 含义 |
|---|---|
| `parts` | 本轮计分的具体分区 ID 列表。每项必须有稳定证据，并接入全部可用视区。仅硬验或同源复核的分量另列入阶段清单。 |
| `terms` | 按软项 ID 填 `view, part, source, weight, tol`。source 是该项唯一计分来源，weight 为有效正权重，tol 为未加权误差目标，未定则填 null。可选 ceiling 为绝对退化上限。独立正则用 `prior:true` 并省略 view、part。 |
| `controls` | 每个可动键登记 `min, max, step, targets`，targets 为支持此控制的软项 ID 列表。锁定键不放入表。以实际回读的可表示值设置上下限。 |
| `joint` | 可选联合方向，如 `{"chin.jaw":{"Chin":0.1,"Jaw":-0.05}}`，分量不超过各自初始步长。依响应选取，同步检验邻区。 |
| `gates` | 当期硬项 ID 列表，包括零位、控制、结构、可见性、响应、保护区和适用接口。只有全部 PASS 才能保留。 |
| `levels, max_trials, max_updates, seconds` | 最多用几档步长、总试步、有效更新和时间预算。按主文 §5 分配剩余量，时限在步间检查。基模比较的 `uncertainty` 与阶段计划一致，局部默认 0。 |

逐方向从当前最佳值尝试正负步，越界跳过，单项后尝试已登记的联合方向。整轮无改善才减半。总损失按权重乘实际非负误差求和，需严格改善且越过适用的不确定度。异常或日志不全立即停止并恢复最后有效值。硬项失败的候选即使总分更低也回滚。未通过起点、眉弓分级修复、实拍对反事实比较等先按主文相应规则另做对照，不能强行套用普通搜索。

- `TARGETS_MET` 只代表本轮全部已登记误差达标，仍需独立复验。核实停止指标用的是有效上界，特别是连续弧。不得把未测的检查声明通过。
- `REVIEW` 表示本轮步长已用尽。检查响应、最差段、量化、联动、遮挡、可辨性和保护区，必要时在剩余预算内换合适的控制方向重试。
- `BUDGET` 返回预算内的最佳有效解，列明未达项。 `INVALID_BASE` 表示起点硬项失败，先排查并修复。任何异常都需记录现场、核实实际回滚，恢复失败时弃用副本。

## 独立复测

在现有工作目录运行。普通 Python 环境使用 NumPy 和 Pillow。后两条命令需 Blender 5.2，最后一条另需解压出的官方 v1.4.1 文件，不读取用户工程，不保存场景。

```sh
python3 -B -m unittest discover -s "$SKILL_DIR/scripts"
blender -b --factory-startup --offline-mode --disable-autoexec --python-exit-code 3 \
  -P "$SKILL_DIR/scripts/smoke_visibility.py"
blender -b --factory-startup --offline-mode --disable-autoexec --python-exit-code 3 \
  -P "$SKILL_DIR/scripts/smoke_blender.py" -- "$BUNDLE"
```

[初模选形测试](../scripts/test_initial_replay.py)验证眼角吻合但睑弧退化的试解会影响取舍。遮挡自测检查方向、相邻层和容差。头模联测先在两种官方原笼上以几何极值生成合成投影，核验候选搜索、随机重排顶点后的几何一致性和已知平移。在动画头上改变原笼宽度，从多级细分后的三角面重新切取截面，用独立的边与平面求交结果核验并回滚。再在雕刻头的独立内存对象上构造局部位移，回读三组正交投影和受保护区。两次搜索都应恢复控制值 0.625，且交换 AI 来源标签并倒序时整个决策序列一致。该试验使用合成坐标和已知对应关系，不能据此推断真人还原精度。
