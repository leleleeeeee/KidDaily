"""运行配置：路径、端口与家长密码。"""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Config:
    data_dir: str
    db_path: str
    frontend_dir: str
    parent_pin: str = "1234"
    host: str = "0.0.0.0"
    port: int = 8080

    @classmethod
    def from_env(cls):
        data_dir = os.environ.get("DATA_DIR") or str(ROOT / "data")
        frontend_dir = os.environ.get("FRONTEND_DIR") or str(ROOT / "frontend")
        return cls(
            data_dir=data_dir,
            db_path=os.path.join(data_dir, "kiddaily.db"),
            frontend_dir=frontend_dir,
            parent_pin=os.environ.get("PARENT_PIN", "1234"),
            host=os.environ.get("HOST", "0.0.0.0"),
            port=int(os.environ.get("PORT", "8080")),
        )
