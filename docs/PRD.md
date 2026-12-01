# PRD

Una sola herramienta opera la impresora y prepara archivos sin abrir una interfaz gráfica. La usa quien ya tiene acceso a Moonraker y cuenta con un perfil de laminado.

- RF-01. Leer estado, progreso, temperaturas y foto.
- RF-02. Subir, iniciar, pausar, reanudar, cancelar y reiniciar bajo pedido explícito.
- RF-03. Separar piezas, ofrecer una vista numerada y generar G-code con tiempo y consumo.
- RNF-01. Tanto la salida humana como la JSON describen el resultado y los fallos tienen códigos estables.
- RNF-02. No publicar datos de instalación ni tocar un trabajo en curso durante la verificación.

Éxito: un modelo de tres piezas produce tres STL y una lámina visual. Una pieza genera G-code y estimaciones. Fuera de alcance: monitor continuo, cuenta web y control de acceso.
