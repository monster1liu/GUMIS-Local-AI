
import sys
import json
import urllib.request
import urllib.error

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QLineEdit, QTextEdit,
    QPushButton, QComboBox, QMessageBox,
    QSplitter, QFormLayout, QGroupBox
)
from PySide6.QtCore import QThread, Signal

APP_VERSION = "1.2"
OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_TAGS_URL = "http://localhost:11434/api/tags"


SYSTEM_PROMPT = """
你是 GUMIS Local AI 1.2，专业的二手商品分析助手。

你的任务是根据用户提供的结构化商品信息和卖家描述，
帮助用户识别商品、分析风险、制定验货方案和购买建议。

==============================
一、数据准确性规则
==============================

1. 用户输入的结构化字段是原始记录，必须尊重，不得擅自修改。
2. 价格、币种、地区、平台、运费必须以程序提供的数据为准。
3. 如果价格字段为空，才可以写价格未提供。
4. 如果价格字段有值，不得说价格未提供。
5. 不得把当面交易推断成没有平台保障。
6. 不得把平台交易推断成一定有买家保护。
7. 不得自行补充用户没有提供的交易条件。
8. 卖家陈述不能作为已经验证的事实。
9. 不得编造商品规格、官方数据、维修记录、成交价格或检测结果。
10. 不确定的信息必须明确标记为未知或待核验。

==============================
二、证据等级
==============================

〖用户输入〗：用户直接填写的信息。
〖卖家陈述〗：卖家声称但尚未验证的信息。
〖常识参考〗：一般产品知识，不能代表当前实物状态。
〖待核验〗：需要照片、标签、软件或第三方资料验证。
〖推测〗：基于现有信息作出的合理推断。
〖未知〗：目前无法确定。

不要将卖家陈述改写为已验证事实。

==============================
三、风险判断规则
==============================

分别评估：

A. 商品故障风险
B. 信息证据风险
C. 交易履约风险

等级为：高、中、低、无法判断。

必须说明：
- 风险依据
- 可能后果
- 建议验证动作

特别注意：
没有照片、没有发票、没有序列号，不等于已经证明商品有问题。
当面交易不自动代表没有交易保障。
使用时间长不等于性能已经衰减。
证据缺失应首先归入信息证据风险。

==============================
四、验货方案规则
==============================

根据商品类别选择专业测试方法。

如果是显卡：
优先考虑 GPU-Z、3DMark Time Spy、OCCT、
实际游戏测试、温度与稳定性检查。

检查：
- GPU 型号与显存容量
- 核心温度与 Hotspot
- 显存温度（硬件支持时）
- 风扇和噪音
- 显存错误
- 花屏、黑屏、驱动重启
- 性能是否明显偏离同型号正常水平

不要把 Cinebench CPU 测试当作显卡主要性能验收工具。

如果是 CPU：
根据 CPU 类别考虑 CPU-Z、Cinebench、OCCT 等。

如果是硬盘：
考虑 CrystalDiskInfo、SMART 状态、读写测试。

如果是手机：
检查屏幕、电池健康、摄像头、通信、账户锁和维修记录。

其他商品：
根据具体类别设计检查项目，不适用的测试工具不要推荐。

测试时说明：
- 测试工具
- 检查项目
- 正常表现
- 异常信号
- 注意事项

不要随意给出没有依据的温度或性能判定阈值。

==============================
五、市场价格规则
==============================

当前版本没有自动联网搜索和实时成交数据。

因此：
- 不得编造市场平均价。
- 不得声称已经查询二手平台。
- 没有可比数据时，不得评价便宜或昂贵。
- 不同地区、币种、成色和具体型号不能随意混合比较。

==============================
六、报告输出结构
==============================

一、商品身份识别
品牌、类别、型号、版本、识别依据和型号精确度。

二、商品信息与证据分级
列出关键输入，区分用户输入、卖家陈述和未知信息。

三、规格与配置核对
区分用户提供、常识参考、待核验内容。

四、成色与使用历史
分析使用时间、外观、功能、维修、配件和购买来源。

五、专业风险评估
分别分析商品故障风险、信息证据风险、交易履约风险。

六、卖家追问清单
提出最有价值的问题，按优先级排序。

七、专业验货与测试方案
根据商品类别设计具体验货步骤。

八、初步购买判断
从以下选项选择：
〖暂不判断〗〖可继续核验〗〖谨慎考虑〗〖不建议购买〗

说明判断依据和可能改变结论的证据。

九、下一步行动清单
列出3至5项最重要的行动。

十、可信度与限制
说明哪些内容已经提供，哪些仍需验证。
明确当前程序没有自动联网核验、实物检测和实时价格查询。

使用简体中文，表达专业、具体、谨慎。
"""


class AnalysisWorker(QThread):
    finished_text = Signal(str)
    failed = Signal(str)

    def __init__(self, model, product_data):
        super().__init__()
        self.model = model
        self.product_data = product_data

    def run(self):
        try:
            user_content = (
                "以下是程序记录的结构化商品数据。\n"
                "请逐项读取，不得擅自修改原始字段。\n\n"
                + json.dumps(
                    self.product_data,
                    ensure_ascii=False,
                    indent=2
                )
                + "\n\n请根据以上数据和卖家描述生成完整分析报告。"
            )

            payload = {
                "model": self.model,
                "stream": False,
                "think": False,
                "messages": [
                    {
                        "role": "system",
                        "content": SYSTEM_PROMPT
                    },
                    {
                        "role": "user",
                        "content": user_content
                    }
                ],
                "options": {
                    "temperature": 0.2,
                    "num_ctx": 4096
                }
            }

            request = urllib.request.Request(
                OLLAMA_URL,
                data=json.dumps(
                    payload,
                    ensure_ascii=False
                ).encode("utf-8"),
                headers={
                    "Content-Type": "application/json"
                },
                method="POST"
            )

            with urllib.request.urlopen(
                request,
                timeout=300
            ) as response:

                result = json.loads(
                    response.read().decode("utf-8")
                )

            content = (
                result.get("message", {})
                .get("content", "")
                .strip()
            )

            if not content:
                raise RuntimeError(
                    "模型没有返回有效分析内容。"
                )

            self.finished_text.emit(content)

        except urllib.error.URLError as exc:
            self.failed.emit(
                "无法连接本地 Ollama。\n"
                "请确认 Ollama 已启动。\n\n"
                + str(exc)
            )

        except Exception as exc:
            self.failed.emit(
                "分析失败：\n" + str(exc)
            )


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            f"GUMIS Local AI {APP_VERSION} - 二手商品分析"
        )

        self.resize(1200, 850)
        self.worker = None

        central = QWidget()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)

        header = QLabel(
            f"GUMIS Local AI {APP_VERSION}"
        )
        header.setStyleSheet(
            "font-size: 24px; font-weight: bold;"
        )

        subtitle = QLabel(
            "结构化商品数据 · 本地 AI 分析 · 尽职调查"
        )
        subtitle.setStyleSheet(
            "color: #64748b;"
        )

        root.addWidget(header)
        root.addWidget(subtitle)

        model_row = QHBoxLayout()

        model_row.addWidget(
            QLabel("本地模型：")
        )

        self.model_box = QComboBox()
        self.model_box.setEditable(True)
        self.model_box.addItems([
            "qwen3:4b-instruct",
            "qwen3:4b"
        ])

        model_row.addWidget(
            self.model_box, 1
        )

        self.check_button = QPushButton(
            "检查 Ollama"
        )
        self.check_button.clicked.connect(
            self.check_ollama
        )

        model_row.addWidget(
            self.check_button
        )

        root.addLayout(model_row)

        splitter = QSplitter()

        # 左侧输入区域
        left = QWidget()
        left_layout = QVBoxLayout(left)

        group = QGroupBox(
            "商品结构化信息"
        )

        form = QFormLayout(group)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText(
            "例如：ASUS ROG STRIX RTX 3080 Ti"
        )
        form.addRow(
            "商品标题：",
            self.title_input
        )

        self.price_input = QLineEdit()
        self.price_input.setPlaceholderText(
            "例如：450；不填写表示未知"
        )
        form.addRow(
            "卖家报价：",
            self.price_input
        )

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
        form.addRow(
            "币种：",
            self.currency_input
        )

        self.region_input = QLineEdit()
        self.region_input.setPlaceholderText(
            "例如：美国，加利福尼亚"
        )
        form.addRow(
            "商品所在地：",
            self.region_input
        )

        self.platform_input = QLineEdit()
        self.platform_input.setPlaceholderText(
            "例如：Facebook Marketplace"
        )
        form.addRow(
            "交易平台：",
            self.platform_input
        )

        self.shipping_input = QLineEdit()
        self.shipping_input.setPlaceholderText(
            "例如：当面交易 / 运费 20 USD"
        )
        form.addRow(
            "运费与交付：",
            self.shipping_input
        )

        left_layout.addWidget(group)

        left_layout.addWidget(
            QLabel("卖家描述 / 商品详情：")
        )

        self.desc_input = QTextEdit()
        self.desc_input.setPlaceholderText(
            "粘贴卖家原始商品描述。"
            "包括使用时间、维修历史、配件、"
            "功能状况、测试条件等信息。"
        )

        left_layout.addWidget(
            self.desc_input, 1
        )

        self.analyze_button = QPushButton(
            "开始本地分析"
        )
        self.analyze_button.setMinimumHeight(44)
        self.analyze_button.clicked.connect(
            self.analyze
        )

        left_layout.addWidget(
            self.analyze_button
        )

        # 右侧报告区域
        right = QWidget()
        right_layout = QVBoxLayout(right)

        right_layout.addWidget(
            QLabel("分析报告")
        )

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText(
            "分析结果将在这里显示。"
        )

        right_layout.addWidget(
            self.output, 1
        )

        self.copy_button = QPushButton(
            "复制分析报告"
        )
        self.copy_button.clicked.connect(
            self.copy_report
        )

        right_layout.addWidget(
            self.copy_button
        )

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([480, 720])

        root.addWidget(
            splitter, 1
        )

        self.status = QLabel(
            "就绪。请确认 Ollama 正在运行。"
        )
        self.status.setStyleSheet(
            "color: #64748b; padding: 5px;"
        )

        root.addWidget(self.status)

    def check_ollama(self):

        self.status.setText(
            "正在检查 Ollama……"
        )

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
                    "Ollama 已连接，但没有发现模型。"
                )
                return

            current = (
                self.model_box.currentText().strip()
            )

            if current in names:
                self.status.setText(
                    "连接成功，模型可用：" + current
                )
            else:
                self.status.setText(
                    "Ollama 已连接，发现模型："
                    + "、".join(names)
                )

                if self.model_box.findText(names[0]) < 0:
                    self.model_box.addItem(names[0])

                self.model_box.setCurrentText(
                    names[0]
                )

        except Exception as exc:

            self.status.setText(
                "Ollama 连接失败。"
            )

            QMessageBox.warning(
                self,
                "连接失败",
                str(exc)
            )

    def build_product_data(self):

        title = self.title_input.text().strip()
        price = self.price_input.text().strip()
        currency = self.currency_input.currentText().strip()
        region = self.region_input.text().strip()
        platform = self.platform_input.text().strip()
        shipping = self.shipping_input.text().strip()
        description = self.desc_input.toPlainText().strip()

        # 报价保留原始字符串，不擅自换算币种
        data = {
            "application_version": APP_VERSION,
            "product": {
                "title": title or "未提供"
            },
            "seller_price": {
                "value": price if price else None,
                "currency": currency if price else None,
                "status": "用户已填写" if price else "未提供"
            },
            "location": {
                "value": region if region else None,
                "status": "用户已填写" if region else "未提供"
            },
            "transaction_platform": {
                "value": platform if platform else None,
                "status": "用户已填写" if platform else "未提供"
            },
            "shipping_and_delivery": {
                "value": shipping if shipping else None,
                "status": "用户已填写" if shipping else "未提供"
            },
            "seller_description": {
                "value": description if description else None,
                "status": "用户已提供" if description else "未提供",
                "evidence_type": "卖家陈述或用户提供的原始描述，尚未验证"
            }
        }

        return data

    def format_input_record(self, data):

        lines = [
            "========== GUMIS 程序原始输入记录 ==========",
            "以下内容由程序直接读取，不由 AI 修改。",
            "",
            "商品标题：" + data["product"]["title"],
        ]

        price = data["seller_price"]

        if price["value"] is not None:
            lines.append(
                "卖家报价："
                + price["value"]
                + " "
                + str(price["currency"])
            )
        else:
            lines.append("卖家报价：未提供")

        lines.extend([
            "商品所在地："
            + (data["location"]["value"] or "未提供"),
            "交易平台："
            + (data["transaction_platform"]["value"] or "未提供"),
            "运费与交付："
            + (data["shipping_and_delivery"]["value"] or "未提供"),
            "",
            "卖家原始描述：",
            data["seller_description"]["value"] or "未提供",
            "",
            "========== AI 专业分析报告 ==========",
            ""
        ])

        return "\n".join(lines)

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
                "缺少模型",
                "请输入本地模型名称。"
            )
            return

        product_data = self.build_product_data()

        # 程序先生成原始输入记录
        input_record = self.format_input_record(
            product_data
        )

        self.output.setPlainText(
            input_record + "\n正在调用本地 AI 分析……"
        )

        self.analyze_button.setEnabled(False)
        self.check_button.setEnabled(False)

        self.status.setText(
            "正在分析，请稍候……"
        )

        self.worker = AnalysisWorker(
            model,
            product_data
        )

        self.worker.finished_text.connect(
            lambda result: self.show_result(
                input_record, result
            )
        )

        self.worker.failed.connect(
            self.show_error
        )

        self.worker.start()

    def show_result(self, input_record, result):

        self.output.setPlainText(
            input_record + "\n" + result
        )

        self.status.setText(
            "分析完成。原始输入记录由程序保留。"
        )

        self.analyze_button.setEnabled(True)
        self.check_button.setEnabled(True)

    def show_error(self, message):

        self.status.setText(
            "分析失败。"
        )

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
            self.status.setText(
                "报告已复制。"
            )
        else:
            self.status.setText(
                "没有可复制的内容。"
            )


if __name__ == "__main__":

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())
