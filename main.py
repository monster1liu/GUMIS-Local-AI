
import sys
import json
import urllib.request
import urllib.error
import os
import base64
import urllib.parse

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QLineEdit, QTextEdit,
    QPushButton, QComboBox, QMessageBox,
    QSplitter, QFormLayout, QGroupBox,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView
)
from PySide6.QtCore import QThread, Signal, Qt, QUrl
from PySide6.QtGui import QDesktopServices

APP_VERSION = "1.3"
OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_TAGS_URL = "http://localhost:11434/api/tags"


SYSTEM_PROMPT = """
你是 GUMIS Local AI 1.3，专业的二手商品分析助手。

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




EBAY_TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
EBAY_SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
EBAY_SCOPE = "https://api.ebay.com/oauth/api_scope"


class EbaySearchWorker(QThread):
    succeeded = Signal(list, str)
    failed = Signal(str)

    def __init__(self, query, marketplace):
        super().__init__()
        self.query = query
        self.marketplace = marketplace

    def run(self):
        try:
            client_id = os.environ.get("GUMIS_EBAY_CLIENT_ID", "").strip()
            client_secret = os.environ.get("GUMIS_EBAY_CLIENT_SECRET", "").strip()
            if not client_id or not client_secret:
                raise RuntimeError(
                    "尚未配置 eBay API 凭证。请在 eBay 开发者账户审核通过后，"
                    "取得 Production App ID 和 Cert ID，并设置系统环境变量："
                    "GUMIS_EBAY_CLIENT_ID、GUMIS_EBAY_CLIENT_SECRET。"
                    "目前不会显示虚构商品；本地商品分析仍可正常使用。"
                )

            basic = base64.b64encode(
                (client_id + ":" + client_secret).encode("utf-8")
            ).decode("ascii")
            token_req = urllib.request.Request(
                EBAY_TOKEN_URL,
                data=urllib.parse.urlencode({
                    "grant_type": "client_credentials",
                    "scope": EBAY_SCOPE
                }).encode("ascii"),
                headers={
                    "Authorization": "Basic " + basic,
                    "Content-Type": "application/x-www-form-urlencoded"
                },
                method="POST"
            )
            with urllib.request.urlopen(token_req, timeout=30) as response:
                token_payload = json.loads(response.read().decode("utf-8"))

            token = token_payload.get("access_token")
            if not token:
                raise RuntimeError("eBay OAuth 未返回 access_token。")

            params = urllib.parse.urlencode({"q": self.query, "limit": "30"})
            search_req = urllib.request.Request(
                EBAY_SEARCH_URL + "?" + params,
                headers={
                    "Authorization": "Bearer " + token,
                    "X-EBAY-C-MARKETPLACE-ID": self.marketplace,
                    "Accept": "application/json"
                }
            )
            with urllib.request.urlopen(search_req, timeout=45) as response:
                payload = json.loads(response.read().decode("utf-8"))

            results = []
            for item in payload.get("itemSummaries", []):
                price = item.get("price") or {}
                location = item.get("itemLocation") or {}
                seller = item.get("seller") or {}
                shipping = item.get("shippingOptions") or []
                shipping_text = "未返回"
                if shipping:
                    cost = shipping[0].get("shippingCost") or {}
                    if cost.get("value") is not None:
                        shipping_text = "{} {}".format(
                            cost.get("value"), cost.get("currency", "")
                        )
                results.append({
                    "title": item.get("title", "未提供"),
                    "price": price.get("value"),
                    "currency": price.get("currency"),
                    "condition": item.get("condition", "未知"),
                    "location": ", ".join(
                        x for x in (
                            location.get("city"),
                            location.get("stateOrProvince"),
                            location.get("country")
                        ) if x
                    ) or "未提供",
                    "seller": seller.get("username", "未提供"),
                    "feedback": seller.get("feedbackPercentage"),
                    "shipping": shipping_text,
                    "url": item.get("itemWebUrl", ""),
                    "item_id": item.get("itemId", ""),
                    "marketplace": self.marketplace,
                    "source": "eBay Browse API"
                })
            self.succeeded.emit(results, self.marketplace)

        except urllib.error.HTTPError as exc:
            try:
                detail = exc.read().decode("utf-8", errors="replace")
            except Exception:
                detail = ""
            self.failed.emit(
                "eBay API 返回 HTTP {}。\\n{}\\n请检查账户审核状态、Production 凭证、"
                "API 权限及市场代码。".format(exc.code, detail[:1500])
            )
        except Exception as exc:
            self.failed.emit(str(exc))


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

        # GUMIS 1.3：全球商品搜索区。无 API 凭证时明确提示，不伪造结果。
        search_group = QGroupBox("全球商品搜索（首个官方数据源：eBay）")
        search_layout = QVBoxLayout(search_group)
        search_row = QHBoxLayout()
        self.global_search_input = QLineEdit()
        self.global_search_input.setPlaceholderText(
            "输入商品关键词，例如 ASUS RTX 3080 Ti"
        )
        self.global_search_input.returnPressed.connect(self.search_ebay)
        search_row.addWidget(self.global_search_input, 1)

        self.marketplace_box = QComboBox()
        self.marketplace_box.addItem("美国 eBay", "EBAY_US")
        self.marketplace_box.addItem("英国 eBay", "EBAY_GB")
        self.marketplace_box.addItem("德国 eBay", "EBAY_DE")
        self.marketplace_box.addItem("加拿大 eBay", "EBAY_CA")
        self.marketplace_box.addItem("澳大利亚 eBay", "EBAY_AU")
        search_row.addWidget(self.marketplace_box)

        self.search_button = QPushButton("搜索商品")
        self.search_button.clicked.connect(self.search_ebay)
        search_row.addWidget(self.search_button)
        search_layout.addLayout(search_row)

        self.search_table = QTableWidget(0, 6)
        self.search_table.setHorizontalHeaderLabels(
            ["商品标题", "报价", "成色", "所在地", "运费", "卖家"]
        )
        self.search_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.search_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.search_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.search_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.Stretch
        )
        for column in range(1, 6):
            self.search_table.horizontalHeader().setSectionResizeMode(
                column, QHeaderView.ResizeToContents
            )
        search_layout.addWidget(self.search_table)

        search_actions = QHBoxLayout()
        self.open_listing_button = QPushButton("打开选中商品网页")
        self.open_listing_button.clicked.connect(self.open_selected_listing)
        search_actions.addWidget(self.open_listing_button)
        self.load_listing_button = QPushButton("载入左侧分析")
        self.load_listing_button.clicked.connect(self.load_selected_listing)
        search_actions.addWidget(self.load_listing_button)
        search_layout.addLayout(search_actions)

        search_note = QLabel(
            "说明：搜索报价是平台当前返回的在售报价，不是历史成交价或最终成交价。"
            "请打开商品页面核实库存、运费、税费和交易条件。"
        )
        search_note.setWordWrap(True)
        search_note.setStyleSheet("color: #64748b;")
        search_layout.addWidget(search_note)
        root.addWidget(search_group)
        self.ebay_results = []
        self.ebay_worker = None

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

    def search_ebay(self):
        query = self.global_search_input.text().strip()
        if not query:
            QMessageBox.information(self, "缺少关键词", "请输入商品搜索关键词。")
            return
        self.search_button.setEnabled(False)
        self.status.setText("正在连接 eBay 搜索……")
        self.ebay_worker = EbaySearchWorker(
            query, self.marketplace_box.currentData()
        )
        self.ebay_worker.succeeded.connect(self.show_ebay_results)
        self.ebay_worker.failed.connect(self.ebay_search_failed)
        self.ebay_worker.start()

    def show_ebay_results(self, results, marketplace):
        self.ebay_results = results
        self.search_table.setRowCount(0)
        for result in results:
            row = self.search_table.rowCount()
            self.search_table.insertRow(row)
            price_text = "未返回"
            if result.get("price") is not None:
                price_text = "{} {}".format(
                    result.get("price"), result.get("currency") or ""
                ).strip()
            seller_text = result.get("seller", "未提供")
            if result.get("feedback") is not None:
                seller_text += "（反馈率 {}%）".format(result["feedback"])
            values = [
                result.get("title", ""),
                price_text,
                result.get("condition", "未知"),
                result.get("location", "未提供"),
                result.get("shipping", "未返回"),
                seller_text
            ]
            for col, value in enumerate(values):
                self.search_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.search_button.setEnabled(True)
        self.status.setText(
            "eBay 搜索完成：{} 条结果；市场：{}".format(len(results), marketplace)
        )

    def ebay_search_failed(self, message):
        self.search_button.setEnabled(True)
        self.status.setText("eBay 搜索未完成。")
        QMessageBox.warning(self, "eBay 搜索提示", message)

    def get_selected_ebay_result(self):
        row = self.search_table.currentRow()
        if row < 0 or row >= len(self.ebay_results):
            return None
        return self.ebay_results[row]

    def open_selected_listing(self):
        item = self.get_selected_ebay_result()
        if not item:
            QMessageBox.information(self, "未选择商品", "请先选择一条搜索结果。")
            return
        url = item.get("url", "")
        if not url:
            QMessageBox.warning(self, "链接缺失", "该结果没有返回商品网页链接。")
            return
        QDesktopServices.openUrl(QUrl(url))

    def load_selected_listing(self):
        item = self.get_selected_ebay_result()
        if not item:
            QMessageBox.information(self, "未选择商品", "请先选择一条搜索结果。")
            return
        self.title_input.setText(item.get("title", ""))
        if item.get("price") is not None:
            self.price_input.setText(str(item["price"]))
        if item.get("currency"):
            self.currency_input.setCurrentText(item["currency"])
        self.region_input.setText(item.get("location", ""))
        self.platform_input.setText("eBay ({})".format(item.get("marketplace", "")))
        self.shipping_input.setText(item.get("shipping", "未返回"))
        self.desc_input.setPlainText(
            "平台搜索结果摘要（不是卖家完整描述）：\\n"
            "成色：{}\\n卖家：{}\\n卖家反馈率：{}\\n"
            "商品 ID：{}\\n商品链接：{}\\n数据来源：{}\\n"
            "注意：平台返回字段仍需打开商品页面核验。".format(
                item.get("condition", "未知"),
                item.get("seller", "未提供"),
                item.get("feedback", "未提供"),
                item.get("item_id", ""),
                item.get("url", ""),
                item.get("source", "")
            )
        )
        self.status.setText("已将所选 eBay 商品载入左侧分析表单。")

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
