# 逐阶段复算

按[测量细则](measurements.md)设置 `SKILL_DIR`。首测前冻结应测项和规格。求值时记录实际事件，测量器导出原始读数，求解器和验收器分别导出实际使用值与决策。保留拒绝步。每次交接复算已到期部分，交付再按任务范围查全。禁止从计划或事后复算结果生成实用日志。

## 到期项

同阶段按视图、解剖侧、区域、组织层、分支、特征和可辨方向分别展开 ID。对照[分区细则](geometry.md)查完整性，查清同源和重复计分。方法、权重、容差、机位、零位、分辨率、参考和有效域变更须换版并同批重测。每个应测 ID 在下表各适用时点都要有当前版本的读数或预先登记的排除理由。

机位版本引用[逐图标定记录](views.md)，包括头部坐标、投影、图像变换、扰动集及视区用途。核对复测时的实际相机，不能只比较机位名称或取整角度。将颏弧绝对误差和派生弦宽的复核分开。发量按原生、导出重载和最终查看器区分版本，固定分缝与覆盖区，以掩膜和现场记录复核最差露肤块。对照或同源派生量不增加独立证据权重。

| 时点 | 必核记录 |
|---|---|
| G0–G2 | 输入与同源、留验隔离、证据等级、标定往返误差、尺度、可见范围、设计和实测的可辨方向、应测清单及独立核对 |
| G3 默认、基模与混合候选、V_base | 粗覆盖和连续轮廓、布局点和相对量、合法试值与回读、配对不确定度、眉弓诊断 |
| G3 局部、V₀ 和重开 | 八组轮廓与分侧点、器官内部关系和截面、眉弓几何与适用的投影硬项、参数响应和补偿 |
| G4 各单体 | 每个器官、眉、睫与发型组各验适用覆盖、分支轮廓、特征点及实际承托、根位和接口。真实依赖联验后再放行 |
| P₀、各次联调、P_f、最终装配 | 裸头及实装分层复测差分和点位，另验遮挡、相对位姿、接口与绑定。裸头历史损失不叠加。保留首次实装及首次有效实装的真实版本 |
| 续修、修形、对称化、细分或改变可见性的操作 | 同一阶段新候选，复查所有受影响视图、只读邻区、接口和总损失。续修只验授权范围和必要依赖 |
| G6–G7 | 动作和恢复、灰模分层、材质、包内依赖、重开原状、实际编辑和离线交互。重开重新提取同版逐项读数与差图 |

每次适用求值另验静态零位、首命中、锁值、G5 结构和实际响应。记录工程项的对象、版本、判据、方法、原始输出、最差位置、结论和复验。按[复验细则](verification.md)运行现场正反例。工程未测与参考缺证分开，参考集不支持的观测不得补成零误差。差分与锚点都可测时，两路都要实际参与求解、选解或有明确定义的复核。对独立关键项不能用纯诊断代替。表面实拍对须先过测量细则 §2.4。

**G3 基线与试解。** `base` 交接与 `fit` 基线使用同一 V_base，核对顶点及面序、形态键值、对象变换和修改器栈。换成初模清单重新实测该基线。各档平滑、局部修正及修后版本各记一次 `trial`。区分生成时的共同初形与决策时比较的当前最佳候选。原笼控制残差仅作诊断。用同版实际表面记录点、相对量、连续弧和截面，检查眼睑中段偏差等能独立改变取舍。交接与重开记录胜出版本的实际读数。示例见[初模取舍测试](../scripts/test_initial_replay.py)。

## 执行

```sh
python3 -B "$SKILL_DIR/scripts/check_stages.py" plan.json ledger.json measured.json used.json > replay.json
python3 -B "$SKILL_DIR/scripts/check_response.py" < response.json > response-check.json
```

使用 Python 3.9+、NumPy、Pillow。需要数值自检时可在当前工作目录运行 `python3 -B -m unittest discover -s "$SKILL_DIR/scripts"`。完整合成输入见 [test_stages.py 的 fixture()](../scripts/test_stages.py)。其中工程读数仅作演示，实盘按该文件 test_cli_plan_digest_and_duplicate_fields() 用计划原始字节的 SHA-256 替换三份日志中的 v1。以下四份 JSON 禁重复键、非有限数、布尔冒充数值。文件引用均为相对 plan 所在目录的 `{"path":"…","sha256":"…"}`，摘要按文件原始字节计算。

1. `plan.json` 写 `scope` 和 `stages`。每个阶段 ID 对应 `{phase,required,checks}`。独立编制的 `required` 将应测 ID 映射到下表类别，`checks` 将同组 ID 映射到下节规格。不同部位可用同一 phase 的多个阶段 ID。额外依赖放在 `requires` 阶段 ID 数组中。需原样重开加 `"reopen":true`。
2. 其余三份顶层均写 `plan_sha256` 和 `events`。摘要取当时实际使用的计划文件。独立运行台账 `ledger.json` 的 events 是按实际顺序排列的 `{id,stage,candidate,mode}` 数组。id 唯一。candidate 标识实际求值版本，绑定网格、参数、机位、层和依赖。每次改动用新版本，重开同版用新事件。
3. `measured.json` 的 events 按事件 ID 映射到 `{stage,candidate,items}`。items 按检查 ID 记录原始回投、掩膜、曲线、截面或现场证据，不能只存得分。
4. `used.json` 同样按事件 ID 映射，字段为 `{stage,candidate,items,total,accept}`。items 来自实际评分与验收路径，逐项填下面规定的贡献、状态或复核读数。total 为同尺度贡献总和，accept 为布尔值。两份日志都必须恰好覆盖全部生效项。

| phase | required 至少列出的类别 |
|---|---|
| setup | input、camera、observability |
| base | 公共项。另在阶段填非负 uncertainty |
| fit | 公共项、brow_point、brow_arc。交接后重开 |
| part、edit | 公共项、interface |
| assembly | 公共项、brow_point、brow_arc、interface、binding |
| final | assembly 各项及 motion、appearance、package。交接后重开 |

公共项为 `mask arc anchor distance section pair zero visibility structure response controls`。只有结构用途的截面归入 `structure`，kind 取 section，另说明参考截面是否可辨。单有截面硬上限不算图像依据。未指定眉弓与眉毛投影重合时，用 exclude 说明 brow_point 和 brow_arc 无此设计要求。眉弓本身的实际几何仍查 structure，可见眉形和转折分别列入常规点与弧。每类按实际项目展开，表中的类别名不能代替逐器官、逐侧和逐视图的 ID。可增加其他工程或数值项。参考缺证、超出范围或未到期的观测仅填 `{"exclude":"具体原因"}`，不得删除 ID。范围内工程项仍须验，局部任务无关的接口、绑定、动作、材质和整包可按范围排除。全无图像目标时单报工程状态与缺证，不签发拟合通过。

- `scope=full` 检查 setup → base → fit → part → assembly → final 的交接依赖。完整任务须覆盖所有适用分件，base 须比较对照。仅静态、局部任务或阶段中间复算用 `local`，显式列出实际依赖。单阶段结果只代表本次清单。
- mode 依次用 `baseline`、零或多次 `trial`、`handoff`、要求时 `reopen`。trial 另填 `against`，指向当前保留的候选。setup、final 单纯验收可从 handoff 开始。起点硬项失败时保留其诊断，accept 为 false。有效候选替换无效起点，同级有效解比较总损失，基模和整体混合替换还须超过配对不确定度。交接及重开须为同一选定版本，重新导出原始读数。脚本按精确样本和文件内容摘要核对，不比较搬移路径。现场报告每次重新生成。

## 检查规格与实用值

数值规格填 `kind`、`ref` 和下列三种用途之一。一般图像误差按软项处理。工程硬项须有明确的判据，提前启用也须按硬项验收。

- `weight` 为已合并单位、尺度、区域与视图归一的有效正权重。实用值为误差乘权重。用 `source` 标识独立计分来源，同一来源只计一次。省略时以 ID 区分。同源诊断另列。可见参考分段冻结。模型丢失的弧、点或距离软项仅可按预定正误差 `missing` 计损，模型填 `{"missing":"原因"}`。部分丢失分段计，不缩小分母。
- `limit` 为非负硬上限，实用值为 PASS、FAIL 或 NOT TESTED。曲线须按上下界判断，limit 与 tol 一致。眉弓指定点、整段分别为 brow_point 和 brow_arc，使用 anchor 及最大距离 arc 的正限值。缺脊线按主文 §5 拦截。
- `review` 指向同阶段的独立 report 检查 ID，本项实用值为未加权误差。检查报告写明所复核 ID、触发判据、检查结果与取舍。适用于同源派生量及诊断，禁止用来绕过独立关键项计分。

| kind | 冻结规格和输入 | 复算读数 |
|---|---|---|
| anchor | ref 和模型均为原像素 `[u,v]`。axis 默认 uv，或 u、v、二维单位向量。单轴时另一轴可为 null。用 group 按视图、侧别、部位及同一方向分组 | 有符号分量及绝对误差或二维欧氏距离，anchors 分组汇总实测数、模型缺失数、中位数、P95、最大值及最差 ID |
| distance | 各给有序两点，axis 同上 | 第二点减第一点的投影或点距，比较模型与参考 |
| mask | ref、valid 和模型为工具 A 文件引用。min_ref_px 正数，threshold 可选 | 固定域 1−IoU、正负面积及连通块 |
| arc | 各给同一分支的有序二维折线，正 tol、step，metric 选 max 或 p95，完整闭环可设 closed 为 true | 工具 B 双向最大值或 P95、上下界及最差位置 |
| pair | ref 引用含 A B KA KB TBA roi roiB 的 NPZ，模型引用含 ZA ZB 的 NPZ。填 radius、std_min、z_tol、min_windows | 工具 B 正反方向固定域代价的均值，反向使用 roiB 和逆变换 |
| section | 各给同路径同采样位置至少两个标量 | 最大绝对差、符号和位置，交接核对所有样本 |
| scalar | ref 为数值或有序区间，模型为实测数值 | 绝对误差或超界量 |

工程项用对应原始 scalar、section 及 limit，或用 `{"kind":"report","rule":"实际判据"}`。后者的模型输入引用现场 JSON，填事件 id、stage、candidate、检查 ID check、同一 rule、status、具体发现 finding、非空原始证据文件引用数组 evidence。实用值为 status。报告可用 PASS、FAIL、NOT TESTED、INSUFFICIENT。只有 PASS 可交接。脚本核对报告归属、判据、证据摘要与实用状态，不代替现场检查。

**核对输出。** CONSISTENT 只确认日志与复算一致。逐事件查 gates（硬项）、eligible（硬项是否全过）、accept（取舍）和 rows（分项读数）。软项超差仍列未达，另按主文 §5 核验停止条件。合成自测应保留 mesh3，外缘最大误差 2 px 超出软目标 1 px。非零退出检查原因，缺证按主文 §1 分流。

**适用边界。**另验清单依据、分层、排除理由、工程证据内容、选解时序与真实扰动响应。涉及稳健损失、眉弓未达时的分级修复、实拍对冲突或支持丢失的反事实比较、容差内非逐字节重开等，用工程等价复算器落实主文 §5，保留原始读数与决策复验。不得为套用脚本改评分、丢弃拒绝步或把合成测试当工程通过。

## 响应记录

`response.json` 按同一基线、同一可行分支和证据类别单独提交。例如

```json
{"rows":["lid.v"],"base":[2],"noise":[0.5],"rank_tol":0.01,
 "directions":[{"id":"open","step":0.1,"scale":1,
 "plus":[2.2],"plus_half":[2.1],"minus":[1.8],"minus_half":[1.9]}]}
```

填独立的有符号原读数、正噪声、合法步长、参数尺度和预定绝对秩阈值。边界指定 side 为 plus 或 minus，仅给该侧两步。联合及停用探针可设 `"probe":true` 排除在基方向之外。不同基线分开运行，正则不入数据矩阵。分报原步及半步导数、白化列范数、奇异值、有效秩与未辨维度，核对无变化列、半步偏差和邻区响应。低秩按主文记录等效方向。将原始输入、结果和结合实际回读的判断附到 response 检查。命令成功本身不判响应合格。
