# 桌面像素宠物

一款轻量级 Windows 桌面宠物程序，支持像素动画、AI 陪伴对话与备忘录等功能。

## 功能特点

- **动画系统**：使用 `sprites/` 像素素材，支持待机、行走、开心、害羞、思考、困困、加油等动作
- **运动逻辑**：水平往复运动，智能方向识别
- **交互功能**：左键单击说话、左键双击快捷功能、拖拽、右键菜单
- **设置中心**：昵称、桌宠身份、AI 模型、人设 Prompt、气泡与记忆配置
- **AI 气泡对话**：桌宠下方输入，回复显示在气泡中
- **备忘录** 功能

## 快速开始

1. 安装 Python 3.6+
2. `pip install -r requirements.txt`
3. `python main.py` 或双击 `start_pet.bat`

首次运行会从 `config/app_settings.example.json` 复制生成 `data/app_settings.json`，并打开设置窗口。

## 目录结构

```
desktop-pet/
├── main.py                 # 入口
├── launch_pet.pyw          # Windows 无控制台启动
├── start_pet.bat
├── README.md
├── requirements.txt
├── config/                 # 示例配置（可提交）
│   └── app_settings.example.json
├── data/                   # 本地用户数据（勿提交）
├── docs/                   # 项目文档
├── sprites/                # 像素素材
└── desktop_pet/            # 源码包
    ├── pet.py
    ├── ai_chat.py
    └── ...
```

## 开源说明

| 路径 | 说明 |
|------|------|
| `config/app_settings.example.json` | 示例配置，可提交 |
| `data/app_settings.json` | 含 API Key，**勿提交** |
| `data/ai_memory.json` 等 | 用户数据，**勿提交** |

## AI 配置简述

右键 **设置** 填写昵称、桌宠身份、API Key 与人设 Prompt。  
右键 **和{桌宠身份}说话** 打开输入气泡；发送后气泡保留，AI 回复显示在桌宠气泡中。  
需要完整上下文时用 **打开聊天窗口**。

### 动画说明

- 待机：大部分时间睁眼，约 5～10 秒随机眨眼
- 行走：素材默认朝左，向右移动时自动翻转
- 安慰（COMFORT）：仅一张微笑图

### 依赖

当前仅需 `PyQt5`（见 `requirements.txt`）。

更多细节见 `docs/当前需求文档.md`。
