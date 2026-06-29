#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
设置中心。
先覆盖当前最容易冲突的人设和 AI 配置，后续可继续扩展桌宠尺寸、提醒等设置。
"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QTextEdit,
    QPushButton,
    QComboBox,
    QScrollArea,
)

from .app_settings import (
    DEFAULT_BASE_URL,
    DEFAULT_BUBBLE_DURATION_SECONDS,
    DEFAULT_DOUBLE_CLICK_ACTION,
    DEFAULT_MAX_BUBBLES,
    DEFAULT_MEMORY_LIMIT_CHARS,
    DEFAULT_MODEL,
    DEFAULT_PET_ROLE,
    DEFAULT_PROACTIVE_MESSAGE_ENABLED,
    DEFAULT_PROACTIVE_MESSAGE_INTERVAL_SECONDS,
    DEFAULT_USER_NICKNAME,
    DEFAULT_WEB_SEARCH_ENABLED,
    DEFAULT_WEB_SEARCH_MAX_RESULTS,
    DOUBLE_CLICK_ACTIONS,
    MODEL_PRESETS,
    find_matching_preset,
    get_preset_by_id,
    load_app_settings,
    save_app_settings,
)
from .persona import build_system_prompt


class SettingsWindow(QWidget):
    """统一设置窗口"""

    def __init__(self, on_saved=None, parent=None):
        super().__init__(parent)
        self.on_saved = on_saved

        self.setWindowTitle("桌宠设置")
        self.setMinimumSize(560, 720)
        self.setWindowFlags(Qt.Window | Qt.WindowStaysOnTopHint)

        self.init_ui()
        self.load_settings()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        title_label = QLabel("桌宠设置", self)
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #2B2118;")
        main_layout.addWidget(title_label)

        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QScrollArea.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        form_container = QWidget(self)
        form_layout = QFormLayout(form_container)
        form_layout.setContentsMargins(4, 4, 8, 4)
        form_layout.setVerticalSpacing(8)
        form_layout.setHorizontalSpacing(12)

        self.nickname_edit = QLineEdit(self)
        self.nickname_edit.setPlaceholderText("例如：小明")
        form_layout.addRow("用户昵称：", self.nickname_edit)

        self.role_edit = QLineEdit(self)
        self.role_edit.setPlaceholderText("例如：小狐狸、AI 助手")
        form_layout.addRow("桌宠身份：", self.role_edit)
        
        self.double_click_action_combo = QComboBox(self)
        for action in DOUBLE_CLICK_ACTIONS:
            self.double_click_action_combo.addItem(action["label"], action["id"])
        form_layout.addRow("双击快捷功能：", self.double_click_action_combo)
        
        self.bubble_duration_spin = QSpinBox(self)
        self.bubble_duration_spin.setRange(3, 120)
        self.bubble_duration_spin.setSuffix(" 秒")
        form_layout.addRow("气泡停留时间：", self.bubble_duration_spin)
        
        self.max_bubbles_spin = QSpinBox(self)
        self.max_bubbles_spin.setRange(1, 8)
        self.max_bubbles_spin.setSuffix(" 个")
        form_layout.addRow("最多保留气泡：", self.max_bubbles_spin)
        
        self.memory_limit_spin = QSpinBox(self)
        self.memory_limit_spin.setRange(1000, 100000)
        self.memory_limit_spin.setSingleStep(1000)
        self.memory_limit_spin.setSuffix(" 字")
        form_layout.addRow("本地记忆上限：", self.memory_limit_spin)
        
        self.proactive_message_enabled_combo = QComboBox(self)
        self.proactive_message_enabled_combo.addItem("关闭", False)
        self.proactive_message_enabled_combo.addItem("开启", True)
        form_layout.addRow("AI 主动消息：", self.proactive_message_enabled_combo)
        
        self.proactive_message_interval_spin = QSpinBox(self)
        self.proactive_message_interval_spin.setRange(60, 86400)
        self.proactive_message_interval_spin.setSingleStep(60)
        self.proactive_message_interval_spin.setSuffix(" 秒")
        form_layout.addRow("主动消息间隔：", self.proactive_message_interval_spin)
        
        self.web_search_enabled_combo = QComboBox(self)
        self.web_search_enabled_combo.addItem("关闭", False)
        self.web_search_enabled_combo.addItem("开启", True)
        form_layout.addRow("联网搜索：", self.web_search_enabled_combo)
        
        self.web_search_max_results_spin = QSpinBox(self)
        self.web_search_max_results_spin.setRange(1, 5)
        self.web_search_max_results_spin.setSuffix(" 条")
        form_layout.addRow("搜索结果数量：", self.web_search_max_results_spin)

        self.preset_combo = QComboBox(self)
        for preset in MODEL_PRESETS:
            self.preset_combo.addItem(preset["label"], preset["id"])
        self.preset_combo.currentIndexChanged.connect(self.apply_model_preset)
        form_layout.addRow("模型预设：", self.preset_combo)

        self.base_url_edit = QLineEdit(self)
        self.base_url_edit.setPlaceholderText("例如：https://api.deepseek.com")
        form_layout.addRow("接口地址：", self.base_url_edit)

        self.model_edit = QLineEdit(self)
        self.model_edit.setPlaceholderText("例如：deepseek-chat")
        form_layout.addRow("模型：", self.model_edit)

        self.api_key_edit = QLineEdit(self)
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.api_key_edit.setPlaceholderText("填你的 API Key；保存后下次会自动带上")
        form_layout.addRow("API Key：", self.api_key_edit)

        self.prompt_edit = QTextEdit(self)
        self.prompt_edit.setFixedHeight(155)
        self.prompt_edit.setPlaceholderText("这里写真正发送给 AI 的人设 Prompt")
        form_layout.addRow("人设 Prompt：", self.prompt_edit)

        scroll_area.setWidget(form_container)
        main_layout.addWidget(scroll_area, 1)

        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)

        self.rebuild_prompt_button = QPushButton("按昵称/身份重生人设", self)
        self.rebuild_prompt_button.clicked.connect(self.rebuild_prompt)
        button_layout.addWidget(self.rebuild_prompt_button)

        self.save_button = QPushButton("保存并同步", self)
        self.save_button.clicked.connect(self.save_settings)
        button_layout.addWidget(self.save_button)

        main_layout.addLayout(button_layout)

        self.tip_label = QLabel("", self)
        self.tip_label.setWordWrap(True)
        self.tip_label.setStyleSheet("color: #6B4B2A;")
        main_layout.addWidget(self.tip_label)

        self.setStyleSheet("""
            QWidget {
                background-color: #FFF4D6;
                color: #2B2118;
                font-family: 'Microsoft YaHei', 'Courier New';
            }
            QLineEdit, QTextEdit, QComboBox, QSpinBox {
                background-color: #FFF8E8;
                color: #2B2118;
                border: 2px solid #C89B5A;
                padding: 7px;
                selection-background-color: #C89B5A;
            }
            QPushButton {
                background-color: #C89B5A;
                color: #2B2118;
                border: 3px solid #3B2A1D;
                padding: 7px 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #D9AD6B;
            }
            QPushButton:pressed {
                background-color: #B98445;
            }
            QComboBox::drop-down {
                border-left: 2px solid #C89B5A;
                width: 22px;
            }
            QScrollArea {
                background-color: #FFF4D6;
                border: none;
            }
            QScrollBar:vertical {
                background-color: #FFF8E8;
                border: 2px solid #C89B5A;
                width: 16px;
            }
            QScrollBar::handle:vertical {
                background-color: #C89B5A;
                min-height: 24px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

    def load_settings(self):
        settings = load_app_settings()

        self.nickname_edit.setText(settings.get("user_nickname", DEFAULT_USER_NICKNAME))
        self.role_edit.setText(settings.get("pet_role", DEFAULT_PET_ROLE))
        self.bubble_duration_spin.setValue(settings.get("bubble_duration_seconds", DEFAULT_BUBBLE_DURATION_SECONDS))
        self.max_bubbles_spin.setValue(settings.get("max_bubbles", DEFAULT_MAX_BUBBLES))
        self.memory_limit_spin.setValue(settings.get("memory_limit_chars", DEFAULT_MEMORY_LIMIT_CHARS))
        proactive_enabled = bool(settings.get("proactive_message_enabled", DEFAULT_PROACTIVE_MESSAGE_ENABLED))
        self.proactive_message_enabled_combo.setCurrentIndex(1 if proactive_enabled else 0)
        self.proactive_message_interval_spin.setValue(
            settings.get("proactive_message_interval_seconds", DEFAULT_PROACTIVE_MESSAGE_INTERVAL_SECONDS)
        )
        web_search_enabled = bool(settings.get("web_search_enabled", DEFAULT_WEB_SEARCH_ENABLED))
        self.web_search_enabled_combo.setCurrentIndex(1 if web_search_enabled else 0)
        self.web_search_max_results_spin.setValue(
            settings.get("web_search_max_results", DEFAULT_WEB_SEARCH_MAX_RESULTS)
        )
        double_click_index = self.double_click_action_combo.findData(
            settings.get("double_click_action", DEFAULT_DOUBLE_CLICK_ACTION)
        )
        self.double_click_action_combo.setCurrentIndex(max(0, double_click_index))
        self.base_url_edit.setText(settings.get("base_url", DEFAULT_BASE_URL))
        self.model_edit.setText(settings.get("model", DEFAULT_MODEL))
        self.api_key_edit.setText(settings.get("api_key", ""))
        self.prompt_edit.setPlainText(settings.get("system_prompt", ""))
        self.select_model_preset(
            settings.get("model_preset"),
            settings.get("base_url", ""),
            settings.get("model", ""),
        )

    def apply_model_preset(self, _index=None):
        preset = get_preset_by_id(self.preset_combo.currentData())
        if not preset or preset["id"] == "custom":
            return

        self.base_url_edit.setText(preset["base_url"])
        self.model_edit.setText(preset["model"])

    def select_model_preset(self, preset_id, base_url, model):
        matched_preset = get_preset_by_id(preset_id)
        if not matched_preset:
            matched_preset = find_matching_preset(base_url, model)

        index = self.preset_combo.findData(matched_preset["id"] if matched_preset else "custom")
        if index < 0:
            index = self.preset_combo.findData("custom")

        self.preset_combo.blockSignals(True)
        self.preset_combo.setCurrentIndex(index)
        self.preset_combo.blockSignals(False)

    def rebuild_prompt(self):
        nickname = self.nickname_edit.text().strip() or DEFAULT_USER_NICKNAME
        role = self.role_edit.text().strip() or DEFAULT_PET_ROLE
        self.prompt_edit.setPlainText(build_system_prompt(nickname, role))
        self.tip_label.setText("已按当前昵称和身份重新生成人设 Prompt，记得点击“保存并同步”。")

    def save_settings(self):
        settings = load_app_settings()
        settings.update({
            "user_nickname": self.nickname_edit.text().strip() or DEFAULT_USER_NICKNAME,
            "pet_role": self.role_edit.text().strip() or DEFAULT_PET_ROLE,
            "bubble_duration_seconds": self.bubble_duration_spin.value(),
            "max_bubbles": self.max_bubbles_spin.value(),
            "memory_limit_chars": self.memory_limit_spin.value(),
            "double_click_action": self.double_click_action_combo.currentData() or DEFAULT_DOUBLE_CLICK_ACTION,
            "proactive_message_enabled": bool(self.proactive_message_enabled_combo.currentData()),
            "proactive_message_interval_seconds": self.proactive_message_interval_spin.value(),
            "web_search_enabled": bool(self.web_search_enabled_combo.currentData()),
            "web_search_max_results": self.web_search_max_results_spin.value(),
            "model_preset": self.preset_combo.currentData() or "custom",
            "base_url": self.base_url_edit.text().strip() or DEFAULT_BASE_URL,
            "model": self.model_edit.text().strip() or DEFAULT_MODEL,
            "api_key": self.api_key_edit.text().strip(),
            "save_api_key": bool(self.api_key_edit.text().strip()),
            "system_prompt": self.prompt_edit.toPlainText().strip(),
        })

        try:
            save_app_settings(settings)
        except IOError:
            self.tip_label.setText("设置保存失败，请检查文件权限。")
            return

        saved_settings = load_app_settings()
        if self.on_saved:
            self.on_saved(saved_settings)

        self.tip_label.setText("设置已保存并同步。AI 对话窗口和桌宠气泡会使用这份配置。")
