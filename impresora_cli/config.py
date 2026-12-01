import os
import tomllib
from pathlib import Path


class ConfigurationError(Exception):
    pass


class Config:
    def __init__(self):
        default = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        self.path = Path(os.environ.get("IMPRESORA_CONFIG") or default / "impresora/config.toml").expanduser()
        try:
            self.data = tomllib.loads(self.path.read_text())
        except (OSError, ValueError) as exc:
            raise ConfigurationError(f"No se pudo leer {self.path}: {exc}") from exc

    def get(self, section, key, default=None, *, required=False):
        table = self.data.get(section, {})
        if not isinstance(table, dict):
            raise ConfigurationError(f"[{section}] debe ser una tabla")
        value = table.get(key, default)
        if required and value is None:
            raise ConfigurationError(f"Falta [{section}].{key}")
        return value

    def command(self, section):
        command = self.get(section, "command", required=True)
        if not isinstance(command, list) or not command or not all(isinstance(x, str) and x for x in command):
            raise ConfigurationError(f"[{section}].command debe ser una lista no vacía de argumentos")
        return command

    def profile(self, name):
        value = self.get("profiles", name, required=True)
        if not isinstance(value, str) or not value:
            raise ConfigurationError(f"[profiles].{name} debe ser una ruta")
        path = (self.path.parent / Path(value).expanduser()).resolve()
        if not path.is_file():
            raise ConfigurationError(f"No existe el perfil: {path}")
        return path
