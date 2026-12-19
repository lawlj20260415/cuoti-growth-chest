# 题库数据说明

本目录中的 `*.json` 题库文件（约 15 MB）是程序的内置题库，由第三方开放题库包裁剪、清洗后生成，v2.1.3 起已随仓库一起发布。

程序读取顺序为：`data/banks/local_bank.json`（用户自定义）→ `banks/local_bank.json`（内置）→ 旧版 `grade6_bank.json`。因此本目录文件缺失时题库才会显示为空；若有自定义题库，请放入 `data/banks/` 覆盖。

如需从上游包重建题库，按以下任一方式操作：

1. 从上游仓库 <https://github.com/margrop/wrong-notebook-question-bank> 下载 `taxonomy-*`、`cmath-*`、`ai-math-thinking-*` 等题库包，按原文件名放入本目录或 `data/banks/`，然后执行：
   ```bat
   python tools\build_bank.py
   ```
   脚本会生成 `data/banks/local_bank.json`（11,773 题）与 `grade6_bank.json`，并自动清洗 LaTeX 代码痕迹。
2. 也可从本机已有的完整成品目录直接复制本目录下的全部 JSON 文件。

来源与许可见 `NOTICE.md`。题库仅供个人及家庭学习使用，请勿商业分发。
