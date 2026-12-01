# impresora-cli

Prepara archivos STL con PrusaSlicer y opera una impresora Klipper por Moonraker.

```sh
uv tool install .
mkdir -p ~/.config/impresora
cp config.example.toml ~/.config/impresora/config.toml
```

Edita la configuración de ejemplo con tu URL, captura y perfiles. Las rutas relativas de perfiles se resuelven desde el TOML. Puedes seleccionar otro archivo con `IMPRESORA_CONFIG`. Los comandos del TOML son listas de argumentos, sin expansión de shell. La captura entrega JPEG o PNG por stdout. Para una instalación nativa, usa `command = ["prusa-slicer"]` y omite `display` si tu entorno no lo necesita. En Flatpak se conceden permisos de carpeta automáticamente para los archivos de entrada y salida.

```sh
impresora estado --json
impresora foto -o cama.jpg
impresora separar juego.stl -o piezas
impresora vista piezas/pieza_1.stl
impresora laminar piezas/pieza_1.stl --perfil rapido --capa 0.16 --sin-soportes
impresora subir piezas/pieza_1.gcode
impresora imprimir piezas/pieza_1.gcode --esperar-encendida 5
impresora imprimir pieza_1.gcode
```

`separar` admite STL binario. Agrupa por vértices compartidos, deduplicados a cuatro decimales, y escribe una lámina frontal sombreada. `laminar` admite `--brim N` y muestra tiempo estimado, consumo en metros y masa calculada para PLA de 1,75 mm y 1,24 g/cm³. Imprimir un archivo local lo sube primero. Si el nombre no existe localmente, se interpreta como nombre remoto relativo a la raíz de G-code.

`pausar`, `reanudar`, `cancelar` y `reiniciar` actúan de inmediato. Con `--esperar-encendida`, el inicio espera que Klipper esté listo y solicita un reinicio de firmware cada 20 s como máximo mientras Klipper esté desconectado, en error o apagado. Sin esa opción no hay reinicio automático. Revisa la cama antes de iniciar.

Todos los comandos admiten `--json` antes o después del subcomando. Códigos de salida: 0 éxito, 1 fallo operativo, 2 argumentos o configuración inválidos, 3 espera vencida, 130 interrupción.

Pruebas locales: `uv run pytest`. [Contratos y decisiones](docs/00-DECISIONS.md).
