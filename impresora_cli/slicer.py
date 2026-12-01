import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

from .config import ConfigurationError


PRINT_TIME = re.compile(r"^;\s*estimated printing time \(normal mode\)\s*=\s*(.*)$")
FILAMENT = re.compile(r"^;\s*filament used \[mm\]\s*=\s*(.*)$")


def estimates(lines):
    duration = length = None
    for line in lines:
        if not line.startswith(";"):
            continue
        if match := PRINT_TIME.match(line):
            duration = match[1].strip()
        if match := FILAMENT.match(line):
            length = sum(float(value.strip()) for value in match[1].split(","))
    if not duration or length is None or not math.isfinite(length) or length < 0:
        raise ValueError("El G-code no contiene tiempo estimado y consumo en mm de PrusaSlicer")
    grams = math.pi * (1.75 / 2) ** 2 * length / 1000 * 1.24
    return {"tiempo": duration, "filamento_m": round(length / 1000, 3), "filamento_g": round(grams, 2)}


def slicer_command(config, profile, source, staging, output_parent, layer, no_support, brim):
    command = list(config.command("slicer"))
    if Path(command[0]).name == "flatpak" and command[1:2] == ["run"]:
        dirs = sorted({profile.parent, source.parent, staging.parent, output_parent})
        command[2:2] = [f"--filesystem={path}" for path in dirs]
    center = config.get("slicer", "center", [117.5, 117.5])
    if not isinstance(center, list) or len(center) != 2 or not all(
            type(v) in (int, float) and math.isfinite(v) for v in center):
        raise ConfigurationError("[slicer].center debe ser una lista de dos coordenadas")
    command += ["--load", str(profile), "--export-gcode", "--no-binary-gcode",
                "--center", ",".join(map(str, center)), "--output", str(staging)]
    if layer is not None:
        command += ["--layer-height", str(layer)]
    if no_support:
        command += ["--no-support-material"]
    if brim is not None:
        command += ["--brim-width", str(brim)]
    return command + [str(source)]


def slice_stl(config, source, output, profile_name, layer, no_support, brim):
    source, output = source.resolve(), output.resolve()
    if not source.is_file() or source.suffix.lower() != ".stl":
        raise ValueError("La entrada debe ser un archivo STL")
    if output == source or output.suffix.lower() != ".gcode":
        raise ValueError("La salida debe ser un archivo .gcode distinto del STL")
    profile = config.profile(profile_name)
    env = os.environ.copy()
    display = config.get("slicer", "display")
    if display is not None:
        if not isinstance(display, str) or not display:
            raise ConfigurationError("[slicer].display debe ser texto no vacío")
        env["DISPLAY"] = display
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".impresora-", dir=output.parent) as tmp:
        staging = Path(tmp) / output.name
        command = slicer_command(config, profile, source, staging, output.parent, layer, no_support, brim)
        result = subprocess.run(command, env=env, capture_output=True, text=True, errors="replace")
        if result.returncode or not staging.is_file():
            message = (result.stderr.strip() or result.stdout.strip())[-800:]
            raise ValueError(f"PrusaSlicer no generó G-code ({result.returncode}): {message}")
        with staging.open(encoding="utf-8", errors="replace") as stream:
            data = estimates(stream)
        staging.replace(output)
    return {"archivo": str(output), **data}
