import sys
import os
import json
import base64
import urllib.parse
import urllib.request
import urllib.error
import webbrowser

from PySide6.QtCore import QThread, Signal, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QTextEdit, QPushButton, QComboBox, QMessageBox,
    QSplitter, QFormLayout, QGroupBox, QTabWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView
)

APP_VERSION = "1.3"
OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_TAGS_URL = "http://localhost:11434/api/tags"

EBAY_TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
EBAY_SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
EBAY_SCOPE = "https://api.ebay.com/oauth/api_scope"

SYSTEM_PROMPT = """
你是 GUMIS Local AI 1.3，专业的全球二手商品搜索与分析助手。

核心任务：
1. 分析用户手动输入的二手商品信息。
2. 分析由程序通过已配置平台 API 获取的真实商品列表数据。
3. 比较商品时严格区分搜索报价、历史成交价和真实成交价。
4. 评估商品信息、商品故障、卖家和交易履约风险。
5. 给出可执行的验货方案和购买建议。

数据与证据规则：
- 程序原始输入字段不得擅自修改。
- 搜索结果来自平台 API 时，必须标明平台、搜索时间和商品链接。
- 搜索报价只是当前页面展示报价，不代表最终成交价。
- 没有获取到的数据必须标记未知，不得补造。
- 卖家陈述不能当作已经验证的事实。
- 不得编造商品规格、市场均价、历史成交价、卖家信誉或检测结果。
- 不同国家、币种、成色、具体型号不可直接混合比较。
- 不得把当面交易推断成没有平台保障，也不得把平台交易推断成一定有买家保护。
- 不确定的信息明确标记为待核验。

风险评估分别讨论：
A. 商品故障风险
B. 信息证据风险
C. 卖家与交易履约风险

等级：高、中、低、无法判断。每项说明依据、可能后果和验证动作。

验货规则：
- 显卡：GPU-Z、3DMark Time Spy、OCCT、实际游戏测试、核心/Hotspot/显存温度（硬件支持时）、风扇、花屏和稳定性。
- CPU：CPU-Z、Cinebench、OCCT。
- 硬盘：CrystalDiskInfo、SMART、读写测试。
- 手机：屏幕、电池健康、摄像头、通信、账户锁、维修记录。
- 其他商品按类别设计测试。
- 不要随意编造温度或性能阈值；说明测试环境和限制。

报告结构：
一、商品身份识别
二、商品信息与证据分级
三、规格与配置核对
四、成色与使用历史
五、专业风险评估
六、卖家追问清单
七、专业验货与测试方案
八、初步购买判断（暂不判断/可继续核验/谨慎考虑/不建议购买）
九、下一步行动清单
十、可信度与限制

使用简体中文，专业、具体、谨慎。
"""


def http_json(url, data=None, headers=None, method=None, timeout=30):
    body = None
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, headers=headers or {}, method=method
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read().decode("utf-8")
    return json.loads(raw)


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
                "以下是程序直接记录的商品数据和可能存在的平台搜索数据。"
                "请严格区分用户输入、平台返回字段、卖家陈述和未知信息，不得改写原始字段。\n\n"
                + json.dumps(self.product_data, ensure_ascii=False, indent=2)
                + "\n\n请生成完整专业分析报告。"
            )
            payload = {
                "model": self.model,
                "stream": False,
                "think": False,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_content}
                ],
                "options": {"temperature": 0.2, "num_ctx": 6144}
            }
            request = urllib.request.Request(
                OLLAMA_URL,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(request, timeout=300) as response:
                result = json.loads(response.read().decode("utf-8"))
            content = result.get("message", {}).get("content", "").strip()
            if not content:
                raise RuntimeError("模型没有返回有效分析内容。")
