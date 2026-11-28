import sys, json, urllib.request, urllib.error
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QTextEdit, QPushButton, QComboBox, QMessageBox, QGroupBox,
    QSplitter, QProgressBar
)
from PySide6.QtCore import QThread, Signal

OLLAMA_URL = "http://localhost:11434/api/chat"

SYSTEM_PROMPT = """你是 GUMIS 二手商品分析助手。你必须只依据用户提供的商品信息进行分析。
不得把推测写成事实；未知字段写“未提供”或“无法确认”。不得凭空编造官方规格、市场成交价、
商品真伪或卖家信用。将卖家陈述与可验证事实区分开。请用简体中文输出，结构清晰。
请按以下结构给出报告：
一、商品识别（类别、品牌、型号、可能的版本；不确定时说明）
二、规格与配置（逐项列出；区分已提供/推测/未知）
三、成色与使用情况
四、配件、维修与历史
五、风险检查（信息缺失、描述矛盾、常见风险；不能仅凭描述断定欺诈）
六、需要向卖家追问的问题（按重要性排序）
七、初步结论（优点、缺点、待核验事项）
八、可信度说明（哪些来自卖家描述，哪些只是推断）
不要在缺少价格和可比成交数据时给出确定估值或“值得购买”的结论。"""

class Worker(QThread):
    finished_text = Signal(str)
    failed = Signal(str)

    def __init__(self, model, title, description):
        super().__init__()
        self.model, self.title, self.description = model, title, description

    def run(self):
        payload = {
            "model": self.model,
            "stream": False,
            "think": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content":
                    "请分析以下二手商品信息：\n商品标题：" + self.title +
                    "\n卖家描述：" + self.description}
            ],
            "options": {"temperature": 0.2, "num_ctx": 4096}
        }
        try:
            req = urllib.request.Request(
                OLLAMA_URL,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=300) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            content = data.get("message", {}).get("content", "").strip()
            if not content:
                thinking = data.get("message", {}).get("thinking", "")
                if thinking:
                    content = "模型返回了思考内容，但没有生成可显示的报告。请重试，或检查模型输出设置。"
                else:
                    content = "模型没有返回报告内容，请检查 Ollama 和模型状态。"
            self.finished_text.emit(content)
        except urllib.error.URLError as e:
            self.failed.emit("无法连接 Ollama。\n请确认 Ollama 已启动，并在浏览器或 PowerShell 中确认本机服务地址：\nhttp://localhost:11434\n\n详细信息：" + str(e))
        except Exception as e:
            self.failed.emit("分析失败：" + str(e))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GUMIS Local AI 1.0 - 二手商品分析")
        self.resize(1100, 780)
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        header = QLabel("GUMIS Local AI 1.0")
        header.setStyleSheet("font-size: 24px; font-weight: 700;")
        subtitle = QLabel("本地 AI 商品分析 · Ollama · 不上传商品内容")
        subtitle.setStyleSheet("color: #64748b;")
        layout.addWidget(header)
        layout.addWidget(subtitle)

        model_row = QHBoxLayout()
        model_row.addWidget(QLabel("本地模型："))
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItems(["qwen3:4b-instruct", "qwen3:4b"])
        model_row.addWidget(self.model, 1)
        self.check_btn = QPushButton("检查 Ollama")
        self.check_btn.clicked.connect(self.check_ollama)
        model_row.addWidget(self.check_btn)
        layout.addLayout(model_row)

        splitter = QSplitter()
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(QLabel("商品标题"))
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("例如：NVIDIA RTX 3090 24GB 显卡")
        left_layout.addWidget(self.title_input)
        left_layout.addWidget(QLabel("卖家描述 / 商品详情"))
        self.desc_input = QTextEdit()
        self.desc_input.setPlaceholderText("粘贴卖家描述、成色、维修记录、配件、价格等信息……")
        left_layout.addWidget(self.desc_input, 1)
        self.analyze_btn = QPushButton("开始本地分析")
        self.analyze_btn.setMinimumHeight(42)
        self.analyze_btn.clicked.connect(self.analyze)
        left_layout.addWidget(self.analyze_btn)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(QLabel("商品分析报告"))
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("分析报告将在这里显示。")
        right_layout.addWidget(self.output, 1)
        self.copy_btn = QPushButton("复制分析报告")
        self.copy_btn.clicked.connect(self.copy_report)
        right_layout.addWidget(self.copy_btn)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([430, 650])
        layout.addWidget(splitter, 1)

        self.status = QLabel("就绪。请确认 Ollama 正在运行。")
        self.status.setStyleSheet("color: #64748b; padding: 5px;")
        layout.addWidget(self.status)
        self.worker = None

    def check_ollama(self):
        self.status.setText("正在检查 Ollama……")
        try:
            req = urllib.request.Request("http://localhost:11434/api/tags")
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            names = [m.get("name", "") for m in data.get("models", [])]
            if names:
                self.status.setText("Ollama 已连接。已发现模型：" + "、".join(names))
                current = self.model.currentText().strip()
                if current not in names:
                    self.status.setText("Ollama 已连接，但当前选定模型未在列表中。可从模型列表选择：" + "、".join(names))
            else:
                self.status.setText("Ollama 已连接，但没有发现已下载模型。")
        except Exception as e:
            self.status.setText("连接失败：" + str(e))
            QMessageBox.warning(self, "Ollama 未连接",
                "请先启动 Ollama，再点击检查。\n\n" + str(e))

    def analyze(self):
        title = self.title_input.text().strip()
        desc = self.desc_input.toPlainText().strip()
        if not title and not desc:
            QMessageBox.information(self, "缺少商品信息", "请至少输入商品标题或卖家描述。")
            return
        model = self.model.currentText().strip()
        if not model:
            QMessageBox.information(self, "缺少模型名称", "请选择本地模型名称。")
            return
        self.analyze_btn.setEnabled(False)
        self.status.setText("正在调用本地模型分析，请稍候……")
        self.output.setPlainText("正在分析……")
        self.worker = Worker(model, title or "未提供", desc or "未提供")
        self.worker.finished_text.connect(self.show_result)
        self.worker.failed.connect(self.show_error)
        self.worker.start()

    def show_result(self, text):
        self.output.setPlainText(text)
        self.status.setText("分析完成。请注意：模型推断不等于事实核验。")
        self.analyze_btn.setEnabled(True)

    def show_error(self, message):
        self.output.setPlainText("")
        self.status.setText("分析未完成。")
        self.analyze_btn.setEnabled(True)
        QMessageBox.critical(self, "分析失败", message)

    def copy_report(self):
        text = self.output.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            self.status.setText("分析报告已复制。")
        else:
            self.status.setText("当前没有可复制的报告。")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
