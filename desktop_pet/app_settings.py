#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
统一应用设置。
桌宠气泡、AI 对话和设置窗口都从这里读写，避免多份配置互相覆盖。
"""

import json
import os
import shutil

from .paths import get_data_dir, get_example_settings_path
from .persona import (
    DEFAULT_PET_ROLE,
    DEFAULT_USER_NICKNAME,
    build_system_prompt,
)


DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_MODEL_PRESET = "deepseek-chat"
DEFAULT_BUBBLE_DURATION_SECONDS = 10
DEFAULT_MAX_BUBBLES = 3
DEFAULT_MEMORY_LIMIT_CHARS = 8000
DEFAULT_DOUBLE_CLICK_ACTION = "memo"
DEFAULT_PROACTIVE_MESSAGE_ENABLED = False
DEFAULT_PROACTIVE_MESSAGE_INTERVAL_SECONDS = 1800
DEFAULT_WEB_SEARCH_ENABLED = False
DEFAULT_WEB_SEARCH_MAX_RESULTS = 3
DOUBLE_CLICK_ACTIONS = [
    {"id": "memo", "label": "打开备忘录"},
    {"id": "ai_bubble", "label": "打开对话"},
    {"id": "chat_window", "label": "打开聊天窗口"},
    {"id": "settings", "label": "打开设置"},
    {"id": "speak", "label": "让它说句话"},
    {"id": "none", "label": "无操作"},
]

MODEL_PRESETS = [
    {
        "id": "deepseek-chat",
        "label": "DeepSeek Chat（deepseek-chat）",
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
    },
    {
        "id": "deepseek-reasoner",
        "label": "DeepSeek Reasoner（deepseek-reasoner）",
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-reasoner",
    },
    {
        "id": "openai-gpt-4o-mini",
        "label": "OpenAI GPT-4o mini（gpt-4o-mini）",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    {
        "id": "openai-gpt-4o",
        "label": "OpenAI GPT-4o（gpt-4o）",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o",
    },
    {
        "id": "custom",
        "label": "自定义 OpenAI 兼容接口",
        "base_url": "",
        "model": "",
    },
]


def get_settings_file():
    return os.path.join(get_data_dir(), "app_settings.json")


def get_example_settings_file():
    return get_example_settings_path()


def get_default_settings():
    return {
        "user_nickname": DEFAULT_USER_NICKNAME,
        "pet_role": DEFAULT_PET_ROLE,
        "model_preset": DEFAULT_MODEL_PRESET,
        "base_url": DEFAULT_BASE_URL,
        "model": DEFAULT_MODEL,
        "api_key": os.environ.get("OPENAI_API_KEY", ""),
        "save_api_key": bool(os.environ.get("OPENAI_API_KEY", "")),
        "system_prompt": build_system_prompt(DEFAULT_USER_NICKNAME, DEFAULT_PET_ROLE),
        "bubble_duration_seconds": DEFAULT_BUBBLE_DURATION_SECONDS,
        "max_bubbles": DEFAULT_MAX_BUBBLES,
        "memory_limit_chars": DEFAULT_MEMORY_LIMIT_CHARS,
        "double_click_action": DEFAULT_DOUBLE_CLICK_ACTION,
        "proactive_message_enabled": DEFAULT_PROACTIVE_MESSAGE_ENABLED,
        "proactive_message_interval_seconds": DEFAULT_PROACTIVE_MESSAGE_INTERVAL_SECONDS,
        "web_search_enabled": DEFAULT_WEB_SEARCH_ENABLED,
        "web_search_max_results": DEFAULT_WEB_SEARCH_MAX_RESULTS,
    }


def ensure_user_settings_file():
    """首次运行时从 example 复制或写入默认配置"""
    settings_file = get_settings_file()
    if os.path.exists(settings_file):
        return False

    example_file = get_example_settings_file()
    if os.path.exists(example_file):
        shutil.copyfile(example_file, settings_file)
        return True

    save_app_settings(get_default_settings())
    return True


def load_app_settings():
    """读取统一设置；首次运行时会自动生成 app_settings.json"""
    ensure_user_settings_file()
    settings = get_default_settings()
    settings_file = get_settings_file()

    try:
        with open(settings_file, "r", encoding="utf-8") as file:
            saved_settings = json.load(file)
        settings.update(saved_settings)
    except (json.JSONDecodeError, IOError):
        pass

    return normalize_settings(settings)


def save_app_settings(settings):
    data = normalize_settings(settings)
    data["save_api_key"] = bool(data.get("api_key"))
    if not data.get("api_key"):
        data.pop("api_key", None)

    with open(get_settings_file(), "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def normalize_settings(settings):
    data = get_default_settings()
    data.update(settings)

    data["user_nickname"] = str(data.get("user_nickname") or DEFAULT_USER_NICKNAME).strip()
    data["pet_role"] = str(data.get("pet_role") or DEFAULT_PET_ROLE).strip()
    data["base_url"] = str(data.get("base_url") or DEFAULT_BASE_URL).strip()
    data["model"] = str(data.get("model") or DEFAULT_MODEL).strip()
    data["model_preset"] = str(data.get("model_preset") or DEFAULT_MODEL_PRESET).strip()
    data["save_api_key"] = bool(data.get("save_api_key", False))
    data["api_key"] = str(data.get("api_key") or os.environ.get("OPENAI_API_KEY", "")).strip()
    if data["api_key"]:
        data["save_api_key"] = True
    data["system_prompt"] = str(data.get("system_prompt") or "").strip()
    data["bubble_duration_seconds"] = clamp_int(
        data.get("bubble_duration_seconds"),
        3,
        120,
        DEFAULT_BUBBLE_DURATION_SECONDS,
    )
    data["max_bubbles"] = clamp_int(data.get("max_bubbles"), 1, 8, DEFAULT_MAX_BUBBLES)
    data["memory_limit_chars"] = clamp_int(
        data.get("memory_limit_chars"),
        1000,
        100000,
        DEFAULT_MEMORY_LIMIT_CHARS,
    )
    data["double_click_action"] = str(data.get("double_click_action") or DEFAULT_DOUBLE_CLICK_ACTION).strip()
    if data["double_click_action"] not in {action["id"] for action in DOUBLE_CLICK_ACTIONS}:
        data["double_click_action"] = DEFAULT_DOUBLE_CLICK_ACTION
    data["proactive_message_enabled"] = bool(data.get("proactive_message_enabled", DEFAULT_PROACTIVE_MESSAGE_ENABLED))
    data["proactive_message_interval_seconds"] = clamp_int(
        data.get("proactive_message_interval_seconds"),
        60,
        86400,
        DEFAULT_PROACTIVE_MESSAGE_INTERVAL_SECONDS,
    )
    data["web_search_enabled"] = bool(data.get("web_search_enabled", DEFAULT_WEB_SEARCH_ENABLED))
    data["web_search_max_results"] = clamp_int(
        data.get("web_search_max_results"),
        1,
        5,
        DEFAULT_WEB_SEARCH_MAX_RESULTS,
    )

    if not data["system_prompt"]:
        data["system_prompt"] = build_system_prompt(data["user_nickname"], data["pet_role"])

    if not get_preset_by_id(data["model_preset"]):
        data["model_preset"] = find_matching_preset(data["base_url"], data["model"])["id"]

    allowed_keys = set(get_default_settings().keys())
    return {key: data[key] for key in allowed_keys}


def get_preset_by_id(preset_id):
    for preset in MODEL_PRESETS:
        if preset["id"] == preset_id:
            return preset
    return None


def clamp_int(value, minimum, maximum, default):
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(minimum, min(maximum, number))


def find_matching_preset(base_url, model):
    cleaned_url = base_url.strip().rstrip("/")
    cleaned_model = model.strip()
    for preset in MODEL_PRESETS:
        if preset["id"] == "custom":
            continue
        if preset["base_url"].rstrip("/") == cleaned_url and preset["model"] == cleaned_model:
            return preset
    return get_preset_by_id("custom")
