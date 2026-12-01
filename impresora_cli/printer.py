import subprocess
import time
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

import httpx

from .config import ConfigurationError


class PrinterError(Exception):
    pass


class WaitExpired(PrinterError):
    pass


class Moonraker:
    def __init__(self, config):
        url = config.get("moonraker", "url", required=True)
        if not isinstance(url, str):
            raise ConfigurationError("[moonraker].url debe ser una URL HTTP(S)")
        parts = urlsplit(url)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.query or parts.fragment:
            raise ConfigurationError("[moonraker].url debe ser una URL base HTTP(S)")
        self.client = httpx.Client(base_url=url, timeout=30)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.client.close()

    def call(self, method, path, **kwargs):
        try:
            response = self.client.request(method, path, **kwargs)
            data = response.json()
            if not response.is_success or "result" not in data:
                error = data.get("error")
                message = error.get("message") if isinstance(error, dict) else error
                raise PrinterError(f"Moonraker {path}: {message or response.status_code}")
            return data["result"]
        except (httpx.HTTPError, ValueError) as exc:
            raise PrinterError(f"Moonraker {path}: {type(exc).__name__}") from exc

    def info(self, **kwargs):
        return self.call("GET", "/server/info", **kwargs)

    def status(self):
        state = self.info().get("klippy_state")
        values = {}
        if state == "ready":
            values = self.call("GET", "/printer/objects/query", params={
                obj: "" for obj in ("webhooks", "print_stats", "virtual_sdcard", "extruder", "heater_bed")
            })["status"]
        stats = values.get("print_stats", {})
        return {
            "klipper": values.get("webhooks", {}).get("state", state),
            "trabajo": stats.get("state"),
            "archivo": stats.get("filename") or None,
            "progreso": values.get("virtual_sdcard", {}).get("progress"),
            "temperaturas": {
                name: {"actual_c": values[obj]["temperature"], "objetivo_c": values[obj]["target"]}
                for name, obj in (("extrusor", "extruder"), ("cama", "heater_bed")) if obj in values
            },
        }

    def upload(self, path):
        if not path.is_file():
            raise PrinterError(f"No existe el G-code: {path}")
        with path.open("rb") as stream:
            data = self.call("POST", "/server/files/upload", data={"root": "gcodes"},
                             files={"file": (path.name, stream, "application/octet-stream")}, timeout=180)
        return data["item"]["path"]

    def wait_ready(self, minutes):
        deadline = time.monotonic() + minutes * 60
        next_restart = time.monotonic()
        last = "desconocido"
        while (remaining := deadline - time.monotonic()) > 0:
            try:
                last = self.info(timeout=min(5, remaining)).get("klippy_state")
                if last == "ready":
                    return
                remaining = deadline - time.monotonic()
                if last in {"disconnected", "shutdown", "error"} and remaining > 0 and time.monotonic() >= next_restart:
                    next_restart = time.monotonic() + 20
                    self.call("POST", "/printer/firmware_restart", timeout=min(5, remaining))
            except PrinterError as exc:
                last = str(exc)
            time.sleep(max(0, min(2, deadline - time.monotonic())))
        raise WaitExpired(f"Klipper no quedó listo en {minutes:g} min ({last})")

    def start(self, value, minutes):
        local = Path(value).expanduser()
        if local.exists() and not local.is_file():
            raise PrinterError(f"No es un archivo: {local}")
        name = PurePosixPath(value)
        if not local.is_file() and (name.is_absolute() or ".." in name.parts or not name.name):
            raise PrinterError("G-code local inexistente o nombre remoto inválido")
        if minutes is not None:
            self.wait_ready(minutes)
        elif self.info().get("klippy_state") != "ready":
            raise PrinterError("Klipper no está listo. Usa --esperar-encendida si corresponde.")
        remote = self.upload(local) if local.is_file() else str(name)
        self.call("POST", "/printer/print/start", params={"filename": remote})
        return {"archivo": remote}


def snapshot(config, output):
    run = subprocess.run(config.command("snapshot"), capture_output=True, timeout=30)
    if run.returncode:
        raise PrinterError(f"La captura falló (salida {run.returncode})")
    if run.stdout.startswith(b"\xff\xd8\xff"):
        kind, extension = "jpeg", ".jpg"
    elif run.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
        kind, extension = "png", ".png"
    else:
        raise PrinterError("La captura no devolvió un JPEG ni un PNG")
    path = Path(output or f"foto{extension}").expanduser()
    path.write_bytes(run.stdout)
    return {"archivo": str(path), "formato": kind, "bytes": len(run.stdout)}
