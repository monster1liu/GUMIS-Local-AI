# GUMIS Local AI 1.0

这是 GUMIS 1.2 的独立本地 AI 商品分析测试程序。它通过本机 Ollama API 调用模型，商品文本不会被此程序主动上传到云端。

## 当前功能
- 输入商品标题和卖家描述
- 调用 Ollama 本地模型
- 输出商品识别、规格、成色、风险、追问清单和初步结论
- 复制分析报告
- 检查 Ollama 是否运行

## 你的电脑运行条件
- Windows 10
- Ollama 已安装并运行
- 已下载 `qwen3:4b-instruct`（或 `qwen3:4b`）
- Ollama 默认 API 地址：`http://localhost:11434`

## 生成 Windows EXE（不要求你本机安装 Python）
1. 将整个文件夹上传到一个 GitHub 仓库。
2. 打开仓库的 **Actions** 页面。
3. 选择 **Build GUMIS Local AI EXE**。
4. 点击 **Run workflow**，等待任务完成。
5. 打开完成的任务，在 Artifacts 中下载 `GUMIS-Local-AI-Windows`。
6. 解压后运行 `GUMIS-Local-AI.exe`。

## 本地开发运行（可选）
安装 Python 3.11 后，在此目录执行：
```powershell
py -3.11 -m pip install -r requirements.txt
py -3.11 main.py
```

## 重要说明
- 当前版本是本地 AI 分析原型，不包含全球网站搜索、自动价格抓取或真伪鉴定。
- 模型可能会犯错；未知信息会要求标注为未知，但仍需人工核验。
- 不要仅凭 AI 报告付款。商品真实性、官方规格、市场价格需要独立证据。
