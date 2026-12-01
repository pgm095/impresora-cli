# Esquema de backend

Sin base de datos. TOML local: `[moonraker].url`, `[snapshot].command`, `[slicer].command`, `[slicer].display`, `[slicer].center` y `[profiles]` con `rapido` y `normal`. El comando de foto devuelve bytes de imagen por stdout.

| Método | Ruta | Uso |
| --- | --- | --- |
| GET | /printer/objects/query | webhooks, print_stats, virtual_sdcard, extruder y heater_bed |
| GET | /server/info | estado de Klipper |
| POST | /server/files/upload | archivo multipart, raíz gcodes |
| POST | /printer/print/start | filename relativo a gcodes |
| POST | /printer/print/{pause,resume,cancel} | controles explícitos |
| POST | /printer/firmware_restart | reinicio explícito o recuperación acotada |
