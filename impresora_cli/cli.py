import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from .config import Config, ConfigurationError
from .printer import Moonraker, PrinterError, WaitExpired, snapshot


CONTROLS = {
    "pausar": "/printer/print/pause",
    "reanudar": "/printer/print/resume",
    "cancelar": "/printer/print/cancel",
    "reiniciar": "/printer/firmware_restart",
}


def decimal(value, *, allow_zero=False):
    try:
        n = float(value)
    except ValueError:
        n = math.nan
    if not math.isfinite(n) or n < 0 or (not allow_zero and not n):
        raise argparse.ArgumentTypeError("se requiere un número no negativo" if allow_zero else "se requiere un número positivo")
    return n


def parser():
    p = argparse.ArgumentParser(prog="impresora", description="Controla Klipper y prepara archivos STL.")
    p.add_argument("--json", action="store_true", help="salida legible por máquinas")
    sub = p.add_subparsers(dest="comando", required=True)

    def add(name, help):
        cmd = sub.add_parser(name, help=help)
        cmd.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="salida legible por máquinas")
        return cmd

    add("estado", "consulta trabajo, progreso y temperaturas")
    add("foto", "captura una foto de la cama").add_argument("-o", "--output")
    add("subir", "sube un G-code").add_argument("gcode")
    start = add("imprimir", "inicia un G-code local o remoto")
    start.add_argument("gcode")
    start.add_argument("--esperar-encendida", type=decimal, metavar="MIN")
    for name in CONTROLS:
        add(name, f"{name} la impresora o el trabajo")
    for name, help in (("separar", "separa un STL binario"), ("vista", "genera un PNG frontal"), ("laminar", "genera G-code con PrusaSlicer")):
        cmd = add(name, help)
        cmd.add_argument("stl", type=Path)
        cmd.add_argument("-o", "--output", type=Path, help="directorio para separar, archivo para vista o laminar")
    cmd.add_argument("--perfil", choices=["rapido", "normal"], required=True)
    cmd.add_argument("--capa", type=decimal)
    cmd.add_argument("--sin-soportes", action="store_true")
    cmd.add_argument("--brim", type=lambda value: decimal(value, allow_zero=True))
    return p


def run(a):
    cmd = a.comando
    if cmd in {"separar", "vista"}:
        from . import mesh
        source = a.stl.expanduser()
        if cmd == "separar":
            return mesh.separate(source, (a.output or source.with_name(source.stem + "-piezas")).expanduser())
        output = (a.output or source.with_suffix(".png")).expanduser()
        if output.resolve() == source.resolve():
            raise ValueError("La vista debe tener una ruta distinta del STL")
        return mesh.view(source, output)
    config = Config()
    if cmd == "laminar":
        from .slicer import slice_stl
        source = a.stl.expanduser()
        return slice_stl(config, source, (a.output or source.with_suffix(".gcode")).expanduser(),
                         a.perfil, a.capa, a.sin_soportes, a.brim)
    if cmd == "foto":
        return snapshot(config, a.output)
    with Moonraker(config) as printer:
        if cmd == "estado":
            return printer.status()
        if cmd == "subir":
            return {"archivo": printer.upload(Path(a.gcode).expanduser())}
        if cmd == "imprimir":
            return printer.start(a.gcode, a.esperar_encendida)
        return {"resultado": printer.call("POST", CONTROLS[cmd])}


def human(data):
    if "klipper" in data:
        print(f"Klipper: {data['klipper'] or '—'}")
        progress = data["progreso"]
        suffix = f" · {progress:.1%}" if progress is not None else ""
        print(f"Trabajo: {data['trabajo'] or '—'} · {data['archivo'] or '—'}{suffix}")
        for name, reading in data["temperaturas"].items():
            print(f"{name.capitalize()}: {reading['actual_c']:g} / {reading['objetivo_c']:g} °C")
    elif "tiempo" in data:
        print(f"{data['archivo']}\nTiempo estimado: {data['tiempo']}\n"
              f"Filamento: {data['filamento_m']:.3f} m · {data['filamento_g']:.2f} g (PLA)")
    else:
        for key, value in data.items():
            if isinstance(value, list):
                print(f"{key.capitalize()} ({len(value)}):")
                for item in value:
                    print(f"  {item}")
            else:
                print(f"{key.capitalize()}: {value}")


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        data = run(a)
    except (ConfigurationError, WaitExpired, PrinterError, OSError, ValueError,
            subprocess.SubprocessError, KeyboardInterrupt) as exc:
        code = 2 if isinstance(exc, ConfigurationError) else 3 if isinstance(exc, WaitExpired) else 130 if isinstance(exc, KeyboardInterrupt) else 1
        message = str(exc) or "Interrumpido"
        print(json.dumps({"error": message, "codigo": code}, ensure_ascii=False)
              if a.json else f"Error: {message}", file=sys.stderr)
        return code
    if a.json:
        print(json.dumps(data, ensure_ascii=False))
    else:
        human(data)
    return 0
