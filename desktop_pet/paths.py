#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""项目路径与用户数据目录。"""

import os
import shutil

_PROJECT_ROOT = None
_DATA_DIR = None

DATA_FILES = (
    "app_settings.json",
    "ai_memory.json",
    "memos.json",
    "pet_config.json",
)


def get_project_root():
    global _PROJECT_ROOT
    if _PROJECT_ROOT is None:
        _PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return _PROJECT_ROOT


def get_data_dir():
    global _DATA_DIR
    if _DATA_DIR is not None:
        return _DATA_DIR

    root = get_project_root()
    data_dir = os.path.join(root, "data")
    os.makedirs(data_dir, exist_ok=True)
    _migrate_data_files(root, data_dir)
    _DATA_DIR = data_dir
    return data_dir


def get_config_dir():
    return os.path.join(get_project_root(), "config")


def get_example_settings_path():
    return os.path.join(get_config_dir(), "app_settings.example.json")


def resource_path(*parts):
    return os.path.join(get_project_root(), *parts)


def _migrate_data_files(project_root, data_dir):
    for name in DATA_FILES:
        legacy_path = os.path.join(project_root, name)
        target_path = os.path.join(data_dir, name)
        if os.path.exists(legacy_path) and not os.path.exists(target_path):
            shutil.move(legacy_path, target_path)
