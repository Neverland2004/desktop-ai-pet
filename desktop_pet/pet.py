#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
桌面宠物核心逻辑模块
实现了动画播放、运动逻辑和交互功能
"""

import json
import os
import random
import time
from PyQt5.QtCore import Qt, QTimer, QPoint, QRect, pyqtSignal
from PyQt5.QtGui import QPixmap, QPainter, QTransform, QColor, QFont, QFontMetrics, QPen
from PyQt5.QtWidgets import (QWidget, QMenu, QAction, QDesktopWidget, 
                            QLabel, QApplication)
from .app_settings import load_app_settings
from .ai_chat import AIChatWindow
from .memo import MemoWindow
from .paths import get_data_dir, resource_path as project_resource_path
from .persona import build_speech_messages, build_welcome_message
from .settings_window import SettingsWindow


SPRITE_FRAME_MAP = {
    "IDLE": ["01_idle_standing.png", "02_blink_soft_smile.png"],
    "HAPPY": ["03_happy_smile.png"],
    "WAVE": ["04_wave_hello.png"],
    "SHY": ["05_shy_gentle_look.png"],
    "THINKING": ["06_thinking.png"],
    "SLEEP": ["07_sleepy_yawn.png"],
    "CHEER": ["08_cheering.png"],
    "DRINK": ["09_holding_mug.png"],
    "SIT": ["10_sitting_relaxed.png"],
    "STRETCH": ["11_stretch.png"],
    "WALK": [
        "12_walking_01.png",
        "13_walking_02.png",
        "14_walking_03.png",
        "15_walking_04.png",
    ],
    "COMFORT": ["03_happy_smile.png"],
}

STATE_LABELS = {
    "IDLE": "待机",
    "WALK": "行走",
    "HAPPY": "开心",
    "WAVE": "挥手",
    "SHY": "害羞",
    "THINKING": "思考",
    "SLEEP": "困困",
    "CHEER": "加油",
    "DRINK": "喝水",
    "SIT": "坐着",
    "STRETCH": "伸懒腰",
    "COMFORT": "安慰",
}

class PixelSpeechBubble(QWidget):
    """像素风说话气泡"""

    size_changed = pyqtSignal()
    clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._text = ""
        self._full_text = ""
        self._text_index = 0
        self._display_duration = 10000
        self.is_persistent = False
        self.max_width = 380
        self.min_width = 170
        self.shadow_offset = 5
        self.outer_padding = 16
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFont(QFont("Microsoft YaHei", 11))
        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.close)
        self.type_timer = QTimer(self)
        self.type_timer.timeout.connect(self.update_typewriter_text)
        self.hide()

    def setText(self, text):
        self._text = text
        self.update_size()
        self.update()

    def text(self):
        return self._text

    def adjustSize(self):
        self.update_size()
    
    def show_message(self, text, duration):
        self.hide_timer.stop()
        self.type_timer.stop()
        self._full_text = text
        self._text_index = 0
        self._display_duration = duration
        self.is_persistent = duration == 0
        self.setText("")
        self.show()
        if text:
            self.type_timer.start(35)
        else:
            self.start_hide_timer_if_needed()
    
    def update_typewriter_text(self):
        if self._text_index >= len(self._full_text):
            self.type_timer.stop()
            self.start_hide_timer_if_needed()
            return
        
        self._text_index += 1
        self.setText(self._full_text[:self._text_index])
    
    def start_hide_timer_if_needed(self):
        if self._display_duration and self._display_duration > 0:
            self.hide_timer.start(self._display_duration)

    def closeEvent(self, event):
        self.hide_timer.stop()
        self.type_timer.stop()
        event.accept()
    
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def update_size(self):
        metrics = QFontMetrics(self.font())
        max_text_width = self.max_width - self.outer_padding * 2 - self.shadow_offset
        old_size = self.size()
        text_rect = metrics.boundingRect(
            QRect(0, 0, max_text_width, 1200),
            Qt.TextWordWrap | Qt.TextWrapAnywhere | Qt.AlignLeft,
            self._text or " ",
        )
        width = min(
            self.max_width,
            max(self.min_width, text_rect.width() + self.outer_padding * 2 + self.shadow_offset),
        )
        height = text_rect.height() + self.outer_padding * 2 + self.shadow_offset + 8
        self.setFixedSize(width, height)
        if self.size() != old_size:
            self.size_changed.emit()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)

        shadow_rect = QRect(
            self.shadow_offset,
            self.shadow_offset,
            self.width() - self.shadow_offset - 1,
            self.height() - self.shadow_offset - 1,
        )
        bubble_rect = QRect(0, 0, self.width() - self.shadow_offset - 1, self.height() - self.shadow_offset - 1)
        inner_rect = bubble_rect.adjusted(5, 5, -5, -5)
        text_rect = bubble_rect.adjusted(
            self.outer_padding,
            self.outer_padding - 2,
            -self.outer_padding,
            -self.outer_padding,
        )

        # 硬阴影：不使用柔光，保持像素风块状阴影。
        painter.fillRect(shadow_rect, QColor("#3B2A1D"))

        painter.setBrush(QColor("#FFF4D6"))
        painter.setPen(QPen(QColor("#3B2A1D"), 3))
        painter.drawRoundedRect(bubble_rect, 4, 4)

        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor("#C89B5A"), 2))
        painter.drawRoundedRect(inner_rect, 2, 2)

        painter.setFont(self.font())
        painter.setPen(QColor("#2B2118"))
        painter.drawText(text_rect, Qt.TextWordWrap | Qt.TextWrapAnywhere | Qt.AlignLeft | Qt.AlignTop, self._text)


class DesktopPet(QWidget):
    """桌面宠物主类"""
    
    def __init__(self):
        super().__init__()
        
        self.data_dir = get_data_dir()
        self.config_file = os.path.join(self.data_dir, "pet_config.json")
        self.first_run = not os.path.exists(os.path.join(self.data_dir, "app_settings.json"))
        self.app_settings = load_app_settings()
        
        # 属性初始化
        self.state = "IDLE"  # 初始状态：待机
        self.direction = random.choice([1, -1])   # 初始方向随机
        self.frame_index = 0  # 当前帧索引
        self.scale_factor = 1
        self.fps = 15
        self.speed = 4
        self.is_dragging = False
        self.skip_next_click_speech = False # 双击后跳过随后的单击说话
        self.drag_offset = QPoint() # 拖拽偏移量
        self.position_y = 0    # 当前Y坐标，用于保持垂直位置
        self.position_x = 0    # 当前X坐标，用于保持水平位置
        self.first_move = True  # 标记是否第一次移动，用于初始化位置
        self.saved_position = None  # 上次关闭时保存的位置
        self.speech_messages = self.build_speech_messages_from_settings()
        self.state_before_temporary = None
        self.idle_blink_frames_left = 0
        self.idle_next_blink_at = time.time() + random.uniform(5, 10)
        
        # 动画帧资源
        self.frames = {state: [] for state in SPRITE_FRAME_MAP}
        
        # 加载用户设置
        self.load_config()
        
        # 加载资源
        self.load_frames()
        
        # 窗口设置
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        # 初始位置：优先恢复上次位置，否则放到屏幕右下角
        self.restore_position()
        
        # 动画计时器 - 提高帧率
        self.animation_timer = QTimer(self)
        self.animation_timer.timeout.connect(self.update_animation)
        self.animation_timer.start(1000 // self.fps)
        
        self.temporary_state_timer = QTimer(self)
        self.temporary_state_timer.setSingleShot(True)
        self.temporary_state_timer.timeout.connect(self.restore_temporary_state)
        
        # 说话气泡
        self.speech_bubbles = []
        self.pending_active_message = ""
        
        self.active_message_timer = QTimer(self)
        self.active_message_timer.timeout.connect(self.request_active_ai_message)
        self.update_active_message_timer()
        
        # 初始化子窗口
        self.settings_window = None
        self.ai_chat_window = None
        self.memo_window = None
        
        # 连接应用退出信号
        QApplication.instance().aboutToQuit.connect(self.cleanup)
        QTimer.singleShot(
            800,
            lambda: self.show_speech(self.build_welcome_message_from_settings()),
        )
        if self.first_run:
            QTimer.singleShot(1200, self.open_settings)
    
    def resource_path(self, *parts):
        """获取项目内资源路径，避免从其他目录启动时找不到文件"""
        return project_resource_path(*parts)
    
    def load_config(self):
        """加载用户设置"""
        if not os.path.exists(self.config_file):
            return
        
        try:
            with open(self.config_file, "r", encoding="utf-8") as file:
                config = json.load(file)
        except (json.JSONDecodeError, IOError):
            return
        
        self.scale_factor = int(config.get("scale_factor", self.scale_factor))
        self.scale_factor = max(1, min(2, self.scale_factor))
        self.fps = int(config.get("fps", self.fps))
        self.fps = max(6, min(30, self.fps))
        self.speed = int(config.get("speed", self.speed))
        self.speed = max(1, min(12, self.speed))
        self.state = config.get("state", self.state)
        if self.state not in STATE_LABELS:
            self.state = "IDLE"
        
        position = config.get("position")
        if isinstance(position, dict):
            self.saved_position = QPoint(int(position.get("x", 0)), int(position.get("y", 0)))
    
    def save_config(self):
        """保存用户设置"""
        state_to_save = self.state_before_temporary or self.state
        config = {
            "scale_factor": self.scale_factor,
            "fps": self.fps,
            "speed": self.speed,
            "state": state_to_save,
            "position": {
                "x": int(self.position_x),
                "y": int(self.position_y),
            },
        }
        
        try:
            with open(self.config_file, "w", encoding="utf-8") as file:
                json.dump(config, file, ensure_ascii=False, indent=2)
        except IOError:
            print("无法保存桌宠设置")
    
    def restore_position(self):
        """恢复窗口位置，避免保存的位置跑出屏幕外"""
        screen_geo = QDesktopWidget().availableGeometry()
        
        if self.saved_position:
            x = max(0, min(self.saved_position.x(), screen_geo.width() - self.width()))
            y = max(0, min(self.saved_position.y(), screen_geo.height() - self.height()))
        else:
            x = screen_geo.width() - self.width() - 50
            y = screen_geo.height() - self.height() - 50
        
        self.move(x, y)
    
    def load_frames(self):
        """加载 sprites 动画帧资源"""
        if not self.load_sprite_frames():
            print("错误: 无法加载 sprites/ 目录中的必要动画素材！")
            QApplication.instance().quit()
            return

        if self.state not in self.frames or not self.frames.get(self.state):
            self.state = "IDLE"
        if self.scale_factor > 2:
            self.scale_factor = 1
        self.update_size()
    
    def load_sprite_frames(self):
        """加载 sprites 目录中的桌宠素材"""
        sprite_dir = self.resource_path("sprites")
        if not os.path.isdir(sprite_dir):
            return False
        
        loaded_frames = {state: [] for state in SPRITE_FRAME_MAP}
        for state, filenames in SPRITE_FRAME_MAP.items():
            for filename in filenames:
                path = self.resource_path("sprites", filename)
                pixmap = QPixmap(path)
                if pixmap.isNull():
                    print(f"警告: 无法加载图像: {path}")
                    continue
                loaded_frames[state].append(pixmap)
        
        if not loaded_frames["IDLE"] or not loaded_frames["WALK"]:
            print("错误: sprites 缺少待机或行走素材")
            return False
        
        self.frames = loaded_frames
        return True
    
    def update_size(self):
        """更新窗口尺寸"""
        if not self.frames["IDLE"]:
            return
            
        # 根据放大因子调整窗口大小，确保使用整数倍缩放
        orig_size = self.frames["IDLE"][0].size()
        scaled_width = orig_size.width() * self.scale_factor
        scaled_height = orig_size.height() * self.scale_factor
        
        # 设置窗口大小为整数像素值
        self.setFixedSize(int(scaled_width), int(scaled_height))
    
    def update_animation(self):
        """更新动画帧和位置"""
        if self.state == "IDLE":
            self.update_idle_animation()
        else:
            frames = self.frames.get(self.state) or self.frames.get("IDLE", [])
            if not frames:
                return
            self.frame_index = (self.frame_index + 1) % len(frames)
        
        # 如果是行走状态，更新位置
        if self.state == "WALK":
            self.move_pet()
        
        # 触发重绘
        self.update()
        
        if self.speech_bubbles:
            self.update_speech_positions()

    def update_idle_animation(self):
        """待机时大部分时间睁眼，偶尔短暂眨眼"""
        idle_frames = self.frames.get("IDLE", [])
        if not idle_frames:
            return

        if self.idle_blink_frames_left > 0:
            self.idle_blink_frames_left -= 1
            self.frame_index = 1 if len(idle_frames) > 1 else 0
            if self.idle_blink_frames_left == 0:
                self.frame_index = 0
            return

        self.frame_index = 0
        if len(idle_frames) > 1 and time.time() >= self.idle_next_blink_at:
            self.idle_blink_frames_left = 2
            self.frame_index = 1
            self.idle_next_blink_at = time.time() + random.uniform(5, 10)
    
    def play_temporary_state(self, state, duration=2600):
        """短暂播放一个情绪/动作贴图，结束后回到原状态"""
        if not self.has_state(state):
            return False
        
        if not self.temporary_state_timer.isActive():
            self.state_before_temporary = self.state
        
        self.state = state
        self.frame_index = 0
        self.temporary_state_timer.start(max(500, int(duration)))
        self.update()
        return True
    
    def restore_temporary_state(self):
        """临时动作结束后恢复原状态"""
        fallback_state = self.state_before_temporary or "IDLE"
        if not self.has_state(fallback_state):
            fallback_state = "IDLE"
        self.state = fallback_state
        self.state_before_temporary = None
        self.frame_index = 0
        self.update()
    
    def has_state(self, state):
        return bool(self.frames.get(state))
    
    def react_to_ai_emotion(self, emotion):
        """根据 AI 判断的情绪标签切换临时动作贴图"""
        state = str(emotion or "").strip().upper()
        if not state or state == "IDLE":
            return False
        if state not in STATE_LABELS or not self.has_state(state):
            return False
        return self.play_temporary_state(state, 3200)
    
    def react_to_ai_error(self):
        self.play_temporary_state("COMFORT", 2800)
    
    def move(self, x, y):
        """重写move方法，在移动时保存当前位置"""
        super().move(x, y)
        # 保存当前位置
        self.position_x = x
        self.position_y = y
    
    def move_pet(self):
        """移动宠物位置"""
        # 如果是第一次移动，初始化位置
        if self.first_move:
            pos = self.pos()
            self.position_x = pos.x()
            self.position_y = pos.y()
            self.first_move = False
            
        # 计算移动距离，确保为整数像素
        distance = int(self.speed * self.direction)
        
        # 计算新的X坐标
        new_x = self.position_x + distance
        
        # 检查边界碰撞
        screen_geo = QDesktopWidget().availableGeometry()
        if new_x <= 0:
            # 碰到左边界，改变方向
            new_x = 0
            self.direction = 1  # 确保方向值为1，代表向右
            self.frame_index = 0
        elif new_x + self.width() >= screen_geo.width():
            # 碰到右边界，改变方向
            new_x = screen_geo.width() - self.width()
            self.direction = -1  # 确保方向值为-1，代表向左
            self.frame_index = 0
        
        # 更新位置，使用当前保存的Y坐标
        super().move(int(new_x), int(self.position_y))
        self.position_x = new_x  # 更新保存的X坐标
    
    def show_speech(self, text=None, duration=None, on_click=None):
        """显示桌宠说话气泡"""
        if text is None:
            text = random.choice(self.speech_messages)
        
        display_duration = self.get_bubble_duration_ms() if duration is None else duration
        self.cleanup_speech_bubbles()
        self.close_old_bubbles_if_needed()
        
        bubble = PixelSpeechBubble()
        bubble.size_changed.connect(self.update_speech_positions)
        if on_click:
            bubble.clicked.connect(bubble.close)
            bubble.clicked.connect(on_click)
        bubble.show_message(text, display_duration)
        self.speech_bubbles.append(bubble)
        self.update_speech_positions()
    
    def hide_speech(self):
        """隐藏所有说话气泡"""
        for bubble in self.speech_bubbles:
            bubble.close()
        self.speech_bubbles.clear()
    
    def update_speech_positions(self):
        """让多个气泡跟着桌宠移动，并按时间顺序堆叠"""
        self.cleanup_speech_bubbles()
        visible_bubbles = [bubble for bubble in self.speech_bubbles if bubble.isVisible()]
        if not visible_bubbles:
            return
        
        screen_geo = QDesktopWidget().availableGeometry()
        gap = 8
        total_height = sum(bubble.height() for bubble in visible_bubbles) + gap * (len(visible_bubbles) - 1)
        y = self.y() - total_height - gap
        
        if y < screen_geo.top():
            y = self.y() + self.height() + gap
        
        for bubble in visible_bubbles:
            x = self.x() + self.width() // 2 - bubble.width() // 2
            x = max(screen_geo.left(), min(x, screen_geo.right() - bubble.width()))
            y = max(screen_geo.top(), min(y, screen_geo.bottom() - bubble.height()))
            bubble.move(x, y)
            y += bubble.height() + gap
    
    def cleanup_speech_bubbles(self):
        self.speech_bubbles = [bubble for bubble in self.speech_bubbles if bubble.isVisible()]
    
    def close_old_bubbles_if_needed(self):
        max_bubbles = self.get_max_bubbles()
        while len(self.speech_bubbles) >= max_bubbles:
            removable_index = next(
                (
                    index
                    for index, bubble in enumerate(self.speech_bubbles)
                    if not getattr(bubble, "is_persistent", False)
                ),
                None,
            )
            if removable_index is None:
                break
            old_bubble = self.speech_bubbles.pop(removable_index)
            old_bubble.close()
    
    def get_bubble_duration_ms(self):
        return int(self.app_settings.get("bubble_duration_seconds", 10)) * 1000
    
    def get_max_bubbles(self):
        return max(1, int(self.app_settings.get("max_bubbles", 3)))
    
    def get_active_message_interval_ms(self):
        return int(self.app_settings.get("proactive_message_interval_seconds", 1800)) * 1000
    
    def update_active_message_timer(self):
        if self.app_settings.get("proactive_message_enabled", False):
            self.active_message_timer.start(self.get_active_message_interval_ms())
        else:
            self.active_message_timer.stop()
    
    def request_active_ai_message(self):
        """定时静默请求 AI 主动消息"""
        self.active_message_timer.start(self.get_active_message_interval_ms())
        if self.pending_active_message or self.is_dragging:
            return
        
        if not self.ai_chat_window:
            self.ai_chat_window = AIChatWindow(self)
        
        self.ai_chat_window.request_active_message(self.handle_active_ai_message)
    
    def handle_active_ai_message(self, text):
        self.pending_active_message = text
        self.show_speech(
            "好像有话想说…",
            duration=0,
            on_click=self.reveal_active_ai_message,
        )
    
    def reveal_active_ai_message(self):
        if not self.pending_active_message:
            return
        
        text = self.pending_active_message
        self.pending_active_message = ""
        if self.ai_chat_window:
            text = self.ai_chat_window.build_bubble_reply(text)
        self.show_speech(text)
        self.open_ai_chat()
    
    def paintEvent(self, event):
        """绘制事件"""
        painter = QPainter(self)
        # 禁用平滑渲染，保持像素风格的清晰度
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
        
        # 获取当前帧
        frames = self.frames.get(self.state) or self.frames.get("IDLE", [])
        if not frames or self.frame_index >= len(frames):
            return
            
        # 获取当前帧图像
        pixmap = frames[self.frame_index]
        
        # 素材默认朝左，往右走时水平翻转
        if self.direction == 1:
            transform = QTransform().scale(-1, 1)
            pixmap = pixmap.transformed(transform, Qt.FastTransformation)
        
        # 计算源矩形和目标矩形
        src_rect = QRect(0, 0, pixmap.width(), pixmap.height())
        dest_rect = QRect(0, 0, self.width(), self.height())
        
        # 绘制图像，确保像素保持清晰
        painter.drawPixmap(dest_rect, pixmap, src_rect)
    
    def mousePressEvent(self, event):
        """鼠标按下事件"""
        if event.button() == Qt.LeftButton:
            # 记录拖拽偏移量
            self.is_dragging = True
            self.drag_offset = event.pos()
    
    def mouseReleaseEvent(self, event):
        """鼠标释放事件"""
        if event.button() == Qt.LeftButton:
            # 记录是否是拖拽操作
            was_dragging = self.is_dragging and self.drag_offset != event.pos()
            
            # 结束拖拽状态
            self.is_dragging = False
            
            # 如果是拖拽操作，更新位置
            if was_dragging:
                current_pos = self.pos()
                self.position_x = current_pos.x()
                self.position_y = current_pos.y()
                self.save_config()
            else:
                # 如果是点击而非拖拽，只让桌宠说一句话
                if self.skip_next_click_speech:
                    self.skip_next_click_speech = False
                else:
                    self.show_speech()
    
    def mouseDoubleClickEvent(self, event):
        """鼠标双击事件"""
        if event.button() == Qt.LeftButton:
            self.skip_next_click_speech = True
            self.run_double_click_action()
    
    def run_double_click_action(self):
        """根据设置执行双击快捷功能"""
        action = self.app_settings.get("double_click_action", "memo")
        if action == "memo":
            self.open_memo()
        elif action == "ai_bubble":
            self.open_ai_chat()
        elif action == "chat_window":
            self.open_ai_chat_window()
        elif action == "settings":
            self.open_settings()
        elif action == "speak":
            self.show_speech()
    
    def mouseMoveEvent(self, event):
        """鼠标移动事件"""
        if not self.is_dragging:
            return

        new_pos = event.globalPos() - self.drag_offset
        super().move(new_pos.x(), new_pos.y())
        self.position_x = new_pos.x()
        self.position_y = new_pos.y()
        self.first_move = False
        if self.speech_bubbles:
            self.update_speech_positions()
    
    def contextMenuEvent(self, event):
        """右键菜单事件"""
        menu = QMenu(self)
        
        # 备忘录菜单项
        memo_action = QAction("打开备忘录", self)
        memo_action.triggered.connect(self.open_memo)
        menu.addAction(memo_action)
        
        ai_chat_action = QAction(f"和{self.app_settings.get('pet_role', '桌宠')}说话", self)
        ai_chat_action.triggered.connect(self.open_ai_chat)
        menu.addAction(ai_chat_action)
        
        chat_window_action = QAction("打开聊天窗口", self)
        chat_window_action.triggered.connect(self.open_ai_chat_window)
        menu.addAction(chat_window_action)
        
        settings_action = QAction("设置", self)
        settings_action.triggered.connect(self.open_settings)
        menu.addAction(settings_action)
        
        speak_action = QAction("让它说句话", self)
        speak_action.triggered.connect(lambda: self.show_speech())
        menu.addAction(speak_action)
        
        menu.addSeparator()
        
        # 状态切换菜单项
        action_menu = menu.addMenu("切换动作")
        for state, label in STATE_LABELS.items():
            if not self.has_state(state):
                continue
            state_action = QAction(label, self)
            state_action.setCheckable(True)
            state_action.setChecked(self.state == state)
            state_action.triggered.connect(lambda _checked=False, value=state: self.set_state(value))
            action_menu.addAction(state_action)
        
        menu.addSeparator()
        
        # 尺寸调整菜单
        size_menu = menu.addMenu("显示尺寸")
        
        increase_size = QAction("放大显示", self)
        increase_size.triggered.connect(self.increase_size)
        size_menu.addAction(increase_size)
        
        decrease_size = QAction("缩小显示", self)
        decrease_size.triggered.connect(self.decrease_size)
        size_menu.addAction(decrease_size)
        
        # 速度调整菜单
        speed_menu = menu.addMenu("动画速度")
        
        increase_fps = QAction("加快速度", self)
        increase_fps.triggered.connect(self.increase_fps)
        speed_menu.addAction(increase_fps)
        
        decrease_fps = QAction("减慢速度", self)
        decrease_fps.triggered.connect(self.decrease_fps)
        speed_menu.addAction(decrease_fps)
        
        # 移动速度调整菜单
        move_speed_menu = menu.addMenu("移动速度")
        
        increase_move_speed = QAction("走快一点", self)
        increase_move_speed.triggered.connect(self.increase_move_speed)
        move_speed_menu.addAction(increase_move_speed)
        
        decrease_move_speed = QAction("走慢一点", self)
        decrease_move_speed.triggered.connect(self.decrease_move_speed)
        move_speed_menu.addAction(decrease_move_speed)
        
        menu.addSeparator()
        
        # 退出菜单项
        exit_action = QAction("退出", self)
        exit_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(exit_action)
        
        # 显示菜单
        menu.exec_(event.globalPos())
    
    def set_state(self, state):
        """设置宠物状态"""
        if not self.has_state(state):
            self.show_speech("这个动作素材还没准备好。", 2200)
            return
        
        self.temporary_state_timer.stop()
        self.state_before_temporary = None
        self.state = state
        self.frame_index = 0
        self.show_speech(self.get_state_message(state), 2200)
        self.save_config()
        self.update()
    
    def get_state_message(self, state):
        pet_role = self.app_settings.get("pet_role", "桌宠")
        nickname = self.app_settings.get("user_nickname", "用户")
        messages = {
            "IDLE": "我乖乖待着。",
            "WALK": "我开始走走啦。",
            "HAPPY": f"嘿嘿，{pet_role}很开心。",
            "WAVE": f"{nickname}，我在这里。",
            "SHY": f"这样看着{pet_role}，{pet_role}会害羞的。",
            "THINKING": f"{pet_role}想一想。",
            "SLEEP": f"{pet_role}有点困困的。",
            "CHEER": f"{pet_role}给你加油。",
            "DRINK": "先喝口水，好不好？",
            "SIT": f"{pet_role}坐下来陪你。",
            "STRETCH": "伸个懒腰，放松一下。",
            "COMFORT": f"别急，{pet_role}陪着你。",
        }
        return messages.get(state, f"{pet_role}换个动作。")

    def build_speech_messages_from_settings(self):
        return build_speech_messages(
            self.app_settings.get("user_nickname", "用户"),
            self.app_settings.get("pet_role", "桌宠"),
        )

    def build_welcome_message_from_settings(self):
        return build_welcome_message(
            self.app_settings.get("user_nickname", "用户"),
            self.app_settings.get("pet_role", "桌宠"),
        )
    
    def increase_size(self):
        """增加显示尺寸"""
        if self.scale_factor < 2:
            self.scale_factor += 1
            self.update_size()
            self.update_speech_positions()
            self.save_config()
    
    def decrease_size(self):
        """减小显示尺寸"""
        if self.scale_factor > 1:
            self.scale_factor -= 1
            self.update_size()
            self.update_speech_positions()
            self.save_config()
    
    def increase_fps(self):
        """增加动画帧率"""
        if self.fps < 30:
            self.fps += 5  # 增加加速幅度
            self.animation_timer.setInterval(1000 // self.fps)
            self.save_config()
    
    def decrease_fps(self):
        """减小动画帧率"""
        if self.fps > 6:
            self.fps -= 5  # 增加减速幅度
            self.animation_timer.setInterval(1000 // self.fps)
            self.save_config()
    
    def increase_move_speed(self):
        """增加移动速度"""
        if self.speed < 12:
            self.speed += 1
            self.show_speech("我走快一点！", 2000)
            self.save_config()
    
    def decrease_move_speed(self):
        """减小移动速度"""
        if self.speed > 1:
            self.speed -= 1
            self.show_speech("我慢慢走。", 2000)
            self.save_config()
    
    def open_memo(self):
        """打开备忘录"""
        if not self.memo_window:
            self.memo_window = MemoWindow(self)
        
        self.memo_window.show()
        self.memo_window.raise_()
        self.memo_window.activateWindow()
    
    def open_ai_chat(self):
        """打开桌宠旁边的 AI 输入气泡"""
        if not self.ai_chat_window:
            self.ai_chat_window = AIChatWindow(self)
        
        self.ai_chat_window.show()
        self.ai_chat_window.raise_()
        self.ai_chat_window.activateWindow()
    
    def open_ai_chat_window(self):
        """打开完整聊天窗口"""
        if not self.ai_chat_window:
            self.ai_chat_window = AIChatWindow(self)
        self.ai_chat_window.open_chat_window()
    
    def open_settings(self):
        """打开设置窗口"""
        if not self.settings_window:
            self.settings_window = SettingsWindow(
                on_saved=lambda settings: self.apply_app_settings(settings, announce=True),
                parent=self,
            )
        
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()
    
    def apply_app_settings(self, settings=None, announce=False):
        """应用统一设置，让桌宠和 AI 对话保持同步"""
        self.app_settings = settings or load_app_settings()
        self.speech_messages = self.build_speech_messages_from_settings()
        self.update_active_message_timer()
        self.cleanup_speech_bubbles()
        while len(self.speech_bubbles) > self.get_max_bubbles():
            removable_index = next(
                (
                    index
                    for index, bubble in enumerate(self.speech_bubbles)
                    if not getattr(bubble, "is_persistent", False)
                ),
                None,
            )
            if removable_index is None:
                break
            old_bubble = self.speech_bubbles.pop(removable_index)
            old_bubble.close()
        self.update_speech_positions()
        
        if self.ai_chat_window:
            self.ai_chat_window.reload_settings()
        
        if announce:
            pet_role = self.app_settings.get("pet_role", "桌宠")
            self.show_speech(f"{self.app_settings['user_nickname']}，{pet_role}的设置已经同步啦。", 2400)
    
    def cleanup(self):
        """清理资源"""
        self.save_config()
        
        # 关闭所有计时器
        self.animation_timer.stop()
        self.active_message_timer.stop()
        self.hide_speech()
        
        # 关闭所有子窗口
        if self.settings_window:
            self.settings_window.close()
        
        if self.ai_chat_window:
            self.ai_chat_window.close()
        
        if self.memo_window:
            self.memo_window.close()