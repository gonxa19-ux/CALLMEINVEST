"""Permite correr os testes do motor mesmo sem as dependências pesadas instaladas."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import pydantic_settings  # noqa: F401
except ImportError:  # stub mínimo só para os testes
    from pydantic import BaseModel
    m = types.ModuleType("pydantic_settings")

    class BaseSettings(BaseModel):
        pass

    m.BaseSettings = BaseSettings
    m.SettingsConfigDict = dict
    sys.modules["pydantic_settings"] = m

for mod in ("httpx",):
    try:
        __import__(mod)
    except ImportError:
        sys.modules[mod] = types.ModuleType(mod)
