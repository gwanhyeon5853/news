"""설정 파일(data/config.json) 읽기·쓰기. API 키 등은 이 컴퓨터에만 저장됩니다."""

import json
import os
import threading

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PATH = os.path.join(DATA, "config.json")
_lock = threading.Lock()


def read():
    try:
        with open(PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def update(**values):
    """값이 빈 문자열/None이면 그 항목을 지웁니다."""
    with _lock:
        cfg = read()
        for k, v in values.items():
            if v:
                cfg[k] = v
            else:
                cfg.pop(k, None)
        os.makedirs(DATA, exist_ok=True)
        tmp = PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False)
        os.chmod(tmp, 0o600)
        os.replace(tmp, PATH)
        return cfg
