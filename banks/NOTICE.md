# 题库来源与许可

`local_bank.json` 是 K9（1–9 年级）本地题库，共 11,773 题，由下列上游题库包裁剪、去重、规范化字段生成；生成脚本为 `tools/build_bank.py`。`grade6_bank.json` 为其六年级子集，用于兼容旧版本。

## 来源集

| 来源集 | 覆盖 | 许可 |
| --- | --- | --- |
| `taxonomy`（中小学分科知识点题库，源自 cn-math-taxonomy） | 小学 1–6 年级数学/语文/英语/科学，初中 7–9 年级语文/数学/英语/物理/化学/生物/历史/地理/道德与法治 | CC-BY-NC-4.0 |
| `cmath`（XiaoMi/cmath 小学数学应用题） | 小学 1–6 年级数学 | CC-BY-4.0 |
| `ai-math-thinking`（AI 新编小学计算/组合/计数/数论） | 小学 3–6 年级数学 | CC-BY-NC-4.0 |
| 自建基础题（由 `tools/build_bank.py` 生成） | 小学 1–6 年级道德与法治，30 题 | CC0-1.0，个人与家庭使用 |

- 上游仓库：https://github.com/margrop/wrong-notebook-question-bank
- 原始知识点来源：https://github.com/xiaoyang111222/cn-math-taxonomy
- 数学应用题来源：https://github.com/XiaoMi/cmath

题库仅供个人及家庭学习使用，请勿商业分发。题目、答案与解析由上游整理，不保证完全准确，打印或讲解前请人工核对。`local_bank.json` 中每题均保留 `source`、`license`、`sourceUrl` 字段，便于追溯。若发现错误，应通过上游仓库的纠错渠道反馈。
