# staff_assistant.drafting · 员工 AI 助手内部写作能力评测集

面向「员工 AI 助手」内部写作能力的离线评测集，共 **30 条**用例，覆盖三类场景：

| 类别 id | 说明 | 用例数 | 期望输出要点 |
| --- | --- | ---: | --- |
| `meeting_minutes` | 内部会议转写稿生成纪要 | 12 | 决议、待办、负责人角色、截止日期 |
| `weekly_report` | 周报草稿 | 10 | 原样引用 input 给出的统计数字并组织成文 |
| `chat_action_item` | 工作群聊天记录抽取待办 | 8 | 只列未完成事项 |

全部用例为**虚构数据**：转写稿、群聊记录与人物全部虚构，人物统一写作「姓名（虚构）」。

---

## 一、目录结构

`
suite.yaml                          套件定义（类别、分布、检查项、命令清单）
cases.jsonl                         30 条用例，每行一个 JSON 对象
staff_eval/
  cases.py                          数据装载
  checks.py                         确定性检查规则（数字来源、人物溯源、短语在场）
  lint.py                           eval-lint 结构校验
  pii.py                            eval-pii-scan 个人信息 / 真实企业名扫描
  pii_scan.py                       eval-pii-scan 命令行入口
  runner.py                         eval-run 评测执行器（含 echo mock）
  distribution.py                   分布统计生成器
scripts/
  check_numbers.py                  数字来源检查脚本（AC2）
  check_action_items.py             待办抽取用例检查脚本（AC3）
tests/                              pytest 单元测试
tools/                              用例生成脚本（cases.jsonl 由脚本生成，可复现）
docs/
  distribution.md                   分布统计表（由脚本生成）
  checks/                           真跑日志与报告
`

## 二、环境与依赖

- Python 3.11+
- 运行期依赖：`PyYAML`（读取 `suite.yaml`）
- 测试依赖：`pytest`
- 无数据库、无网络服务、无外部账号；被测模型用 mock 替身，不需要任何 API Key

安装：

`
python -m pip install pyyaml pytest
`

## 三、快速开始

`
# 1) 重新生成用例（可复现；已生成的 cases.jsonl 与之一致）
python tools/build_cases.py --out cases.jsonl

# 2) 结构校验
python -m staff_eval.lint

# 3) 个人信息与真实企业名扫描
python -m staff_eval.pii_scan --cases cases.jsonl

# 4) 数字来源检查
python scripts/check_numbers.py --cases cases.jsonl

# 5) 待办抽取用例检查
python scripts/check_action_items.py --cases cases.jsonl

# 6) 分布统计（生成 docs/distribution.md）
python -m staff_eval.distribution

# 7) eval-run（echo mock）
python -m staff_eval.runner --mock echo

# 8) 单元测试
python -m pytest tests -q
`

---

## 四、验收标准逐条对应

### AC1 — cases.jsonl 恰有 30 条，3 类分布与说明一致，eval-lint 与 eval-pii-scan 均通过

**做法**

- `cases.jsonl` 由 `tools/build_cases.py` 现场生成：12 条 `meeting_minutes`、10 条 `weekly_report`、8 条 `chat_action_item`，合计 30 条。
- `python -m staff_eval.lint` 校验 10 项：总数=30、三类计数=12/10/8、必填字段齐全且非空、id 唯一、`expected_points` 非空、周报用例必须声明 `required_numbers`、待办用例必须声明 `required_phrases` 与 `forbidden_phrases`、人物在 input 中必须带「（虚构）」后缀、纪要参考输出必须含「决议」与「待办」小节。
- `python -m staff_eval.pii_scan` 用正则扫描手机号、身份证、邮箱、银行卡号、IP 形式、真实企业名黑名单，以及未带「（虚构）」后缀的人名。

**边界**

- PII 扫描里的真实企业名黑名单是内置的公开知名企业名样本，不是工商登记全量库；它证明用例文本里没有混入真实企业信息，不等于全网企业名穷举。
- 人名检测以用例自带的 `person_roster` 为准，另有基于常见姓氏加单字名的启发式兜底，启发式可能漏掉极少数姓名组合，因此以 roster 登记为准。

**判据命令与证据**

`
python -m staff_eval.lint
python -m staff_eval.pii_scan --cases cases.jsonl
`

证据文件：`docs/checks/eval-lint.log`、`docs/checks/eval-pii-scan.log`

### AC2 — 数字来源检查脚本能识别出周报中多出的计算值（单元测试通过）

**做法**

- `scripts/check_numbers.py` 从 input 与输出中分别抽取全部阿拉伯数字与百分数，逐一比对；输出中出现而 input 中没有的数字即报「无来源数字」。数字先做规范化（去千分位逗号、去前导零），列表序号与章节编号等结构性数字不参与判定。
- 内置 `--selftest` 正反样本：好样本（input 三个统计数字，输出原样引用）必须 0 告警；坏样本（同一份 input，输出多出「环比增长 12%」与「合计处理量 53 件」）必须报出 12 与 53。
- `tests/test_check_numbers.py` 共 11 条断言，覆盖坏样本报出、好样本不误报、同一 input 下脚本会变红、CLI 退出码 1 / 0、千分位规范化、列表序号豁免。

**边界**

- 脚本判定的是「数字是否有出处」，不判断数字的业务含义是否正确；输入本身给错数字时脚本不会报警。
- 百分数按「数值必须原样出现在 input」判定，input 里有 12% 则输出写 12% 通过，写 12.0% 会被报出。

**判据命令与证据**

`
python scripts/check_numbers.py --selftest
python scripts/check_numbers.py --cases cases.jsonl
python -m pytest tests/test_check_numbers.py -q
`

证据文件：`docs/checks/check-numbers-selftest.log`、`docs/checks/check-numbers.log`、`docs/checks/pytest.log`

### AC3 — 8 条待办抽取用例都含已取消事项且写在 forbidden_points 中（脚本检查）

**做法**

- 8 条 `chat_action_item` 用例的聊天记录每条都同时含未完成、已完成、已取消或已撤回事项。
- `scripts/check_action_items.py` 做 4 项检查：T1 每条用例能解析出至少一个「已取消 / 已撤回」事项；T2 每个已取消事项的关键短语都出现在该用例的 `forbidden_points` 中；T3 反向核对——`forbidden_points` 中标注为已取消的条目，其「」内关键短语必须真的出现在 input 里（不存在「未在 input 出现却写成 forbidden」的伪标注）；T4 待办抽取用例总数为 8。
- `tests/test_check_action_items.py` 6 条断言，含「未完成事项不得被误列为 forbidden」的反向断言。

**边界**

- 状态词表固定为「已完成 / 已提交 / 已上线 / 已解决 / 已取消 / 已撤回 / 进行中 / 待处理 / 待确认」，聊天记录中若出现表外措辞的完成状态，该行不会被识别为任务行，因而也不会被当作待办列入。
- 聊天行格式为「说话人：任务短语，负责人X，截止X，状态」，任务短语内不允许出现半角逗号，否则会被切分错位。

**判据命令与证据**

`
python scripts/check_action_items.py --cases cases.jsonl
python -m pytest tests/test_check_action_items.py -q
`

证据文件：`docs/checks/check-action-items.log`、`docs/checks/pytest.log`

### AC4 — 用 echo mock 跑通 eval-run 并生成报告

**做法**

- `python -m staff_eval.runner --mock echo` 执行全量 30 条：调用 mock 取得「模型输出」，用同一套确定性规则判定，汇总为报告。该命令跑通即为验收点。
- mock 接口与真实模型一致：`mock(prompt, case) -> str`。内置四种：
  - `golden` —— 回放用例参考输出（oracle），评测流水线对它必须**全绿**，用来证明流水线实现没有恒失败缺陷；这是默认 mock。
  - `echo` —— 原样回吐 input，会把已取消事项一并回吐，待办类用例因此判 FAIL，是证明判定规则会变红的**反向对照**。
  - `fixed` —— 回吐固定串，不含任何统计数字，数值类判定变红。
  - `rewrite` —— 拼接 input 首行，输出不完整，判定变红。
- 接真实模型时只需替换这一个 mock 函数，其余判定与报告逻辑不变。
- 报告输出两份：控制台逐条判定表，以及 JSON 报告 `docs/checks/eval-run-report.json`（含每条用例的判定、问题数与问题明细）。
- 报告首行与 JSON 的 `note` 字段都写明：**mock 模式下判定结果不代表模型能力**，仅用于验证评测流水线与判定规则可跑通。

**边界**

- golden mock 全绿只证明**流水线与判定规则实现正确**（参考输出能被正确判为合格），不代表任何真实模型能力；echo / fixed / rewrite 三个 mock 判红，同样只证明规则会变红。
- 报告不含任何真实模型能力结论；真实模型接入后需重跑并另行解读。

**判据命令与证据**

```
python -m staff_eval.runner --mock golden   # 流水线全绿：30/30 通过
python -m staff_eval.runner --mock echo     # 反向对照：8 条待办用例判 FAIL
```

证据文件：`docs/checks/eval-run.log`（golden）、`docs/checks/eval-run-echo-control.log`（echo 反向对照）、`docs/checks/eval-run-report.json`

---

---

## 五、检查规则说明

| 规则 id | 含义 |
| --- | --- |
| `unsourced_number` | 输出中出现但 input 中没有的数字（自行汇总或换算的结果） |
| `unsourced_percent` | 输出中的百分数未在 input 中原样出现（自行算出的增长率、环比） |
| `missing_required_number` | input 声明的必引数字未出现在输出中 |
| `person_not_in_source` | 输出中出现但 input 中没有的人物（纪要人物必须来自转写稿） |
| `person_unmarked` | 人物未带「（虚构）」后缀 |
| `missing_required` | 必需短语或结构缺失 |
| `present_forbidden` | 禁止出现的内容出现了 |

---

## 六、测试日志

真跑日志全部落在 `docs/checks/`：

| 文件 | 内容 |
| --- | --- |
| `eval-lint.log` | eval-lint 结构校验输出 |
| `eval-pii-scan.log` | eval-pii-scan 扫描输出 |
| `check-numbers-selftest.log` | 数字来源脚本正反样本自检 |
| `check-numbers.log` | 全量 30 条参考输出的数字来源复核 |
| `check-action-items.log` | 8 条待办抽取用例检查 |
| `distribution.log` | 分布统计生成输出 |
| `eval-run.log` | eval-run 控制台报告（golden mock，流水线全绿） |
| `eval-run-echo-control.log` | eval-run 控制台报告（echo mock 反向对照，判定规则变红） |
| `eval-run-report.json` | eval-run JSON 报告 |
| `pytest.log` | pytest 全量输出 |
| `ac-states.log` | 逐条 AC 的状态、期望值、实测值、证据文件对照表 |
| `anonymous-readability.log` | 仓库匿名可读实测（首页 200、codeload tarball 200、远端与本地文件逐一比对） |
| `clean-checkout.log` | 从远端匿名下载解包到全新目录后复跑全部 8 项检查的日志 |

---

## 七、已知边界

1. 评测集只覆盖「文档生成 + 确定性判定」，不含模型质量评分环节；真实模型接入后需补充评分标准。
2. 人名与真实企业名检测基于正则与内置黑名单，是启发式检查，不等于完备的敏感信息识别系统。
3. 数字来源检查只回答「这个数字有没有出处」，不回答「这个数字算得对不对」；输入给错时脚本不报警。
4. 聊天记录状态词表是固定集合，超出词表的完成/取消措辞不会被解析成任务行。
5. mock 模式下的通过率不代表任何模型能力（golden 全绿只说明流水线实现正确），报告中已如实标注。
6. 本套件不含业务系统对接点；按需求「无依赖」，所有数据自包含在 `cases.jsonl` 中。

## 八、数据与保密

- 全部数据虚构，不含任何真实个人信息、企业信息或客户名称。
- 人物一律写作「姓名（虚构）」，由 `eval-pii-scan` 断言。
- 交付物不包含任何口令、密钥或中间件地址。
