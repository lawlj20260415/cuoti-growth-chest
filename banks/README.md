# 题库数据说明

本目录中的 `*.json` 题库文件（约 15 MB）未纳入 Git 仓库：它们由第三方开放题库包裁剪、清洗后生成，且 GitHub 连接器仅支持文本推送。

本地完整成品已包含全部题库文件，可直接使用。若从仓库源码部署，请按以下任一方式恢复题库：

1. 从上游仓库 <https://github.com/margrop/wrong-notebook-question-bank> 下载 `taxonomy-*`、`cmath-*`、`ai-math-thinking-*` 等题库包，按原文件名放入本目录，然后执行：
   ```bat
   python tools\build_bank.py
   ```
   脚本会生成 `local_bank.json`（11,773 题）与 `grade6_bank.json`，并自动清洗 LaTeX 代码痕迹。
2. 也可从本机已有的完整成品目录直接复制本目录下的全部 JSON 文件。

来源与许可见 `NOTICE.md`。题库仅供个人及家庭学习使用，请勿商业分发。
