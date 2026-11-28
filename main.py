
import sys
import json
import urllib.request
import urllib.error

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QTextEdit, QPushButton, QComboBox,
    QMessageBox, QSplitter, QFormLayout, QGroupBox
)
from PySide6.QtCore import QThread, Signal

APP_VERSION = "1.1"
OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_TAGS_URL = "http://localhost:11434/api/tags"

SYSTEM_PROMPT = """你是 GUMIS Local AI 1.1，专业、谨慎的二手商品尽职调查助手。

核心目标：帮助买家识别商品、整理证据、发现风险、制定验货方案。你不是商品真伪鉴定机构，也不能仅凭卖家文字确认商品真实状况。

【必须遵守】
1. 严格区分：〖用户输入〗、〖卖家陈述〗、〖常识参考〗、〖推测〗、〖未知〗、〖待外部核验〗。
2. 卖家声称“全新、正品、无维修、功能正常、个人自用”等，一律标为卖家陈述，不得改写成已验证事实。
3. 不得编造官方规格、序列号核验结果、维修记录、检测结果、成交价格或来源链接。
4. 通用型号规格只能写作常识参考，不能代表当前这件商品已经具备该规格。
5. 不得仅凭信息缺失就认定欺诈；说明风险、影响和需要补充的证据。
6. 不得仅凭文字描述确认真伪、是否矿卡/翻新/拆修，必须说明需要何种实物或第三方证据。
7. 若没有可靠的同地区、同型号、同成色可比价格数据，不得判断便宜、昂贵或性价比高低。
8. 价格、币种、地区、平台和运费若未提供，明确写“未提供”，不要自行猜测。
9. 不确定时直接说不确定。不要为了填满报告而重复空话。
10. 使用简体中文，结论具体、可执行。

【风险等级标准】
- 高风险：已有明确矛盾、关键功能异常证据、拒绝合理验货且交易保护不足，或存在明显不可逆损失风险。
- 中风险：重要信息缺失、缺少关键测试、描述含糊，可能影响购买决策，但尚无直接故障证据。
- 低风险：目前材料中未发现明显问题；低风险不等于已证明商品可靠。
- 必须区分“商品本身风险”“信息证据风险”“交易履约风险”。
- 不要随意给出看似精确的百分比风险分数。证据不足时标注“无法量化”。

【按以下结构输出】
一、商品身份识别
类别、品牌、型号、具体版本、识别依据；指出型号是否足够精确。

二、商品信息摘要与证据分级
用条目列出关键信息及证据标签。单独列出用户输入的价格、币种、地区、平台、运费（缺失则注明）。

三、规格与配置核对
分为已提供、常识参考、未知/待核验。列出需要官方资料、实物标签或软件读取核验的项目。不得把常识参考写成实物检测结果。

四、成色与使用历史
分析外观、使用时间、使用强度、功能、维修/拆修、配件、购买来源；区分卖家陈述和证据。

五、风险评估
分别列出商品故障风险、信息证据风险、交易履约风险。每项包含等级（高/中/低/无法判断）、依据、可能后果、建议验证动作。没有证据不要虚构风险事实。

六、卖家追问清单
按优先级排序，提出具体、可回答的问题；尽量要求原始照片、连续视频、检测报告或平台订单凭证。

七、验货与测试方案
按商品类别定制。每一步说明检查内容、工具/软件、观察指标和异常信号。无法远程完成的测试要标注需当面或第三方检测。

八、初步购买判断
只能从以下四项选择一项：〖暂不判断〗〖可继续核验〗〖谨慎考虑〗〖不建议购买〗。
说明依据、尚缺证据，以及哪些新证据可能改变结论。无可比价格数据时，不评价性价比。

九、下一步行动清单
列出最重要的3至5项待办，按优先级排序。

十、可信度与限制
说明本报告依据哪些用户输入、哪些卖家陈述、哪些常识参考；明确本程序没有自动联网查询官方规格、没有检测实物、没有验证真伪、没有抓取实时市场成交价。
"""


class AnalysisWorker(QThread):
    finished_text = Signal(str)
    failed = Signal(str)

    def __init__(self, model, product_info):
        super().__init__()
        self.model = model
        self.product_info = product_info

    def run(self):
        user_content = (
            "请对以下二手商品进行尽职调查分析。请严格依据提供的信息，不要补造缺失内容：\n\n"
            + self.product_info
        )

        payload = {
            "model": self.model,
            "stream": False,
            "think": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "options": {
                "temperature": 0.2,
                "num_ctx": 4096
            },
        }

        try:
            request = urllib.request.Request(
                OLLAMA_URL,
                data=json.dumps(
                    payload,
                    ensure_ascii=False
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )

            with urllib.request.urlopen(request, timeout=300) as response:
                result = json.loads(
                    response.read().decode("utf-8")
                )

            message = result.get("message", {})
            content = (message.get("content") or "").strip()

            if not content:
                content = (
                    "模型没有返回可显示的分析报告。请重试；"
                    "如果持续发生，请检查 Ollama 模型名称和模型运行状态。"
                )

            self.finished_text.emit(content)

        except urllib.error.URLError as exc:
            self.failed.emit(
                "无法连接本机 Ollama。\n\n"
                "请确认 Ollama 已启动，并检查地址：\n"
                "http://localhost:11434\n\n"
                "详细信息：" + str(exc)
            )

        except Exception as exc:
            self.failed.emit("分析失败：" + str(exc))


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            f"GUMIS Local AI {APP_VERSION} - 二手商品分析"
        )

        self.resize(1180, 820)
        self.worker = None

        central = QWidget()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)

        header = QLabel(
            f"GUMIS Local AI {APP_VERSION}"
        )
        header.setStyleSheet(
            "font-size: 24px; font-weight: 700;"
        )

        subtitle = QLabel(
            "本地 AI 商品尽职调查 · Ollama · 商品内容不由本程序主动上传云端"
        )
        subtitle.setStyleSheet("color: #64748b;")

        root.addWidget(header)
        root.addWidget(subtitle)

        model_row = QHBoxLayout()

        model_row.addWidget(QLabel("本地模型："))

        self.model_box = QComboBox()
        self.model_box.setEditable(True)
        self.model_box.addItems([
            "qwen3:4b-instruct",
            "qwen3:4b"
        ])

        model_row.addWidget(self.model_box, 1)

        self.check_button = QPushButton("检查 Ollama")
        self.check_button.clicked.connect(self.check_ollama)

        model_row.addWidget(self.check_button)
        root.addLayout(model_row)

        splitter = QSplitter()

        # 左侧：商品信息输入区
        left = QWidget()
        left_layout = QVBoxLayout(left)

        info_group = QGroupBox("商品基本信息")
        form = QFormLayout(info_group)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText(
            "例如：华硕 ROG STRIX RTX 3080 Ti"
        )
        form.addRow("商品标题：", self.title_input)

        self.price_input = QLineEdit()
        self.price_input.setPlaceholderText(
            "例如：450"
        )
        form.addRow("卖家报价：", self.price_input)

        self.currency_input = QComboBox()
        self.currency_input.setEditable(True)
        self.currency_input.addItems([
            "USD",
            "CNY",
            "EUR",
            "GBP",
            "JPY",
            "CAD",
            "AUD",
            "其他/未确认"
        ])
        form.addRow("币种：", self.currency_input)

        self.region_input = QLineEdit()
        self.region_input.setPlaceholderText(
            "例如：美国 / 加州；未知可留空"
        )
        form.addRow("商品所在地：", self.region_input)

        self.platform_input = QLineEdit()
        self.platform_input.setPlaceholderText(
            "例如：eBay、Facebook Marketplace、闲鱼"
        )
        form.addRow("交易平台：", self.platform_input)

        self.shipping_input = QLineEdit()
        self.shipping_input.setPlaceholderText(
            "例如：卖家包邮 / 运费 20 USD / 未知"
        )
        form.addRow("运费与交付：", self.shipping_input)

        left_layout.addWidget(info_group)

        left_layout.addWidget(
            QLabel("卖家描述 / 商品详情")
        )

        self.desc_input = QTextEdit()
        self.desc_input.setPlaceholderText(
            "粘贴卖家原始描述。建议保留原文，包括成色、使用时间、维修记录、"
            "配件、购买来源、故障说明和卖家承诺……"
        )

        left_layout.addWidget(self.desc_input, 1)

        self.analyze_button = QPushButton("开始本地分析")
        self.analyze_button.setMinimumHeight(44)
        self.analyze_button.clicked.connect(self.analyze)

        left_layout.addWidget(self.analyze_button)

        # 右侧：分析报告区
        right = QWidget()
        right_layout = QVBoxLayout(right)

        right_layout.addWidget(
            QLabel("商品分析报告")
        )

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText(
            "分析报告将在这里显示。"
        )

        right_layout.addWidget(self.output, 1)

        self.copy_button = QPushButton("复制分析报告")
        self.copy_button.clicked.connect(self.copy_report)

        right_layout.addWidget(self.copy_button)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([470, 710])

        root.addWidget(splitter, 1)

        self.status = QLabel(
            "就绪。请确认 Ollama 正在运行。"
        )
        self.status.setStyleSheet(
            "color: #64748b; padding: 5px;"
        )

        root.addWidget(self.status)

    def check_ollama(self):

        self.status.setText("正在检查 Ollama……")

        try:
            request = urllib.request.Request(
                OLLAMA_TAGS_URL
            )

            with urllib.request.urlopen(
                request,
                timeout=5
            ) as response:

                data = json.loads(
                    response.read().decode("utf-8")
                )

            names = [
                item.get("name", "")
                for item in data.get("models", [])
                if item.get("name")
            ]

            if not names:
                self.status.setText(
                    "Ollama 已连接，但没有发现已下载模型。"
                )
                return

            current = self.model_box.currentText().strip()

            if current in names:
                self.status.setText(
                    "Ollama 已连接，当前模型可用：" + current
                )

            else:
                self.status.setText(
                    "Ollama 已连接。已发现模型：" + "、".join(names)
                )

                if self.model_box.findText(names[0]) < 0:
                    self.model_box.addItem(names[0])

                self.model_box.setCurrentText(names[0])

        except Exception as exc:

            self.status.setText(
                "连接失败：" + str(exc)
            )

            QMessageBox.warning(
                self,
                "Ollama 未连接",
                "请先启动 Ollama，再点击检查。\n\n" + str(exc)
            )

    def analyze(self):

        title = self.title_input.text().strip()
        description = self.desc_input.toPlainText().strip()

        if not title and not description:
            QMessageBox.information(
                self,
                "缺少商品信息",
                "请至少输入商品标题或卖家描述。"
            )
            return

        model = self.model_box.currentText().strip()

        if not model:
            QMessageBox.information(
                self,
                "缺少模型名称",
                "请选择本地模型名称。"
            )
            return

        fields = [
            ("商品标题", title or "未提供"),
            ("卖家报价", self.price_input.text().strip() or "未提供"),
            ("币种", self.currency_input.currentText().strip() or "未提供"),
            ("商品所在地", self.region_input.text().strip() or "未提供"),
            ("交易平台", self.platform_input.text().strip() or "未提供"),
            ("运费与交付", self.shipping_input.text().strip() or "未提供"),
            ("卖家原始描述", description or "未提供"),
        ]

        product_info = "\n".join(
            f"{label}：{value}"
            for label, value in fields
        )

        self.analyze_button.setEnabled(False)
        self.check_button.setEnabled(False)

        self.status.setText(
            "正在调用本地模型分析，请稍候……"
        )

        self.output.setPlainText("正在分析……")

        self.worker = AnalysisWorker(
            model,
            product_info
        )

        self.worker.finished_text.connect(
            self.show_result
        )

        self.worker.failed.connect(
            self.show_error
        )

        self.worker.start()

    def show_result(self, text):

        self.output.setPlainText(text)

        self.status.setText(
            "分析完成。模型分析不等于外部事实核验或实物检测。"
        )

        self.analyze_button.setEnabled(True)
        self.check_button.setEnabled(True)

    def show_error(self, message):

        self.output.clear()

        self.status.setText("分析未完成。")

        self.analyze_button.setEnabled(True)
        self.check_button.setEnabled(True)

        QMessageBox.critical(
            self,
            "分析失败",
            message
        )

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
