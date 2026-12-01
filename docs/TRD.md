# TRD

Python 3.12+, uv y argparse. El comando despacha a tres módulos: cliente Moonraker y captura, geometría local y adaptador PrusaSlicer. Configuración TOML con rutas relativas al directorio del archivo y argv sin shell.

La geometría deduplica vértices exactos en bloques, une triángulos que comparten vértice, conserva el registro binario del STL y rasteriza una proyección frontal sombreada. Las dependencias científicas solo se cargan para geometría.

PrusaSlicer recibe el perfil, opciones solicitadas y permisos de carpeta para Flatpak. El G-code se lee en streaming. Moonraker y el comando de foto tienen timeouts. No se reintentan peticiones de inicio.
