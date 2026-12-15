# prompt-regression

**给提示词做回归测试：先把一组标准用例（golden cases）和模型输出存下来，
之后每次改提示词，都用包含/正则/精确匹配/相似度等离线规则自动打分，
通过率不达标就让 CI 报错，防止越改越差。**

**Regression-test your prompts against golden cases, offline: record model
outputs once, then score every prompt change with contains / regex / exact /
similarity checks and a CI-friendly pass rate.**

[English](README.md) · [中文](#快速开始)

改提示词修好一个用例，却悄悄弄坏另外三个——这是最常见的翻车方式。
prompt-regression 就是那张小而无聊的安全网：一份 JSONL 标准用例，
确定性打分，不要 API Key、不联网、不用大模型当裁判。可以用任何模型
录制好的输出离线打分，也可以把你自己的模型命令行实时接进来。

- 零依赖，Python 3.9+，只用标准库
- 离线、确定性：同样的用例和输出，永远同样的报告
- 匹配规则：`contains`、`not_contains`、`regex`、`exact`、
  对照 `reference` 文本的 `min_similarity`
- 通过率低于阈值时退出码为 1，可直接放进 CI 把关

## 快速开始

```bash
pip install prompt-regression   # 发布到 PyPI 后
# 或从源码：
git clone https://github.com/Jacksonx01/prompt-regression.git
cd prompt-regression && pip install -e .
```

```bash
prompt-regression run examples/cases.jsonl --outputs examples/outputs.jsonl
```

```text
PASS greeting
PASS refund-window
PASS ticket-category
PASS no-password-ask
PASS summary-similarity
PASS chinese-greeting

6/6 passed (pass rate 100.0%)
```

也可以跑故意写坏的输出集，看失败原因长什么样：

```bash
prompt-regression run examples/cases.jsonl --outputs examples/outputs-bad.jsonl
# FAIL greeting
#      - missing required substring: 'Hello'
# ... 退出码 1
```

## 用例格式

每行一个 JSON 对象（`cases.jsonl`）：

```json
{"id": "refund-window", "input": "How long do customers have to request a refund?", "expect": {"contains": ["30 days"], "regex": "\\d+ days"}}
{"id": "ticket-category", "input": "Classify: 'I was charged twice.'", "expect": {"exact": "billing"}}
{"id": "summary", "input": "Summarize: ...", "expect": {"reference": "The deploy failed.", "min_similarity": 0.7}}
```

录制好的模型输出（`outputs.jsonl`），每个用例 id 一行：

```json
{"id": "refund-window", "output": "Customers can request a refund within 30 days."}
```

某个用例没有对应输出时，该用例判失败，原因 `no output recorded for this case id`。

## 实时模式：`--cmd`

对每个用例运行一条命令，`{input}` 会被替换为经过 shell 转义的用例输入，
命令的标准输出拿来打分：

```bash
prompt-regression run cases.jsonl --cmd 'my-model-cli --prompt {input}' --timeout 60
```

> **警告：** `--cmd` 会执行你提供的 shell 命令，每个用例跑一次。
> 只用你信任的命令。用例输入本身经过 `shlex.quote` 转义，
> 无法跳出参数位置；但命令模板本身按设计就是任意代码。

## CI 把关

```bash
# 通过率低于 90% 就让构建失败
prompt-regression run cases.jsonl --outputs outputs.jsonl --min-pass-rate 0.9

# 机器可读的 JSON 报告
prompt-regression run cases.jsonl --outputs outputs.jsonl --json
```

## 作为库使用

```python
from prompt_regression import load_cases, load_outputs, run_with_outputs

report = run_with_outputs(load_cases("cases.jsonl"), load_outputs("outputs.jsonl"))
print(report.passed, "/", report.total, report.pass_rate)
for result in report.results:
    if not result.passed:
        print(result.id, result.reasons)
```

## 诚实的边界

打分是**词面层面的，不是语义层面的**。`contains` 查子串（区分大小写），
`similarity` 是字符级的 difflib 相似度，这里没有任何东西判断答案是否
真实、有用或写得好。这是故意的：词面检查快、免费、可复现，而且能抓住
真正会发版翻车的那类退化——关键词丢了、格式坏了、禁用说法又冒出来了。
语义层面的判断请配合人工评审或大模型裁判；跑绿不等于提示词就好。

## 贡献

欢迎 issue 和 PR，见 [CONTRIBUTING.md](CONTRIBUTING.md)。
附一份能复现匹配规则异常行为的用例文件，是最有用的 bug 报告。

## 许可证

MIT，见 [LICENSE](LICENSE)。
