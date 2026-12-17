# Halftone 548 Web v1.0

Aplicación web estática para generar semitonos DTF. Procesa imágenes localmente en el navegador; no se envían a un servidor.

## Publicar en Vercel
1. Importa el repositorio EliasDuno/Halftone548 en Vercel.
2. En Root Directory selecciona web.
3. Framework Preset: Other.
4. Build Command: vacío.
5. Output Directory: .
6. Deploy.

No requiere variables de entorno ni dependencias de servidor.

## Funciones iniciales
- Carga local de imágenes.
- Perfiles Estándar y Serigrafía DTF.
- Modos Integrado y Eliminar fondo por color de referencia.
- Trama circular/cuadrada, tamaño variable/uniforme, contraste, tolerancia y ángulo.
- Previsualización sobre varios fondos.
- Exportación PNG transparente con bloque de resolución de 300 DPI.

## Alcance
- Procesamiento local en el navegador, sin almacenamiento ni transmisión de imágenes.
- Límite inicial de 18 megapíxeles para controlar el uso de memoria.
- La primera versión de JavaScript puede presentar pequeñas diferencias respecto del motor Python de escritorio.
- La compatibilidad con TIFF depende del navegador; se recomienda PNG, JPG o WEBP.
- La aplicación de escritorio 0.4.0 permanece intacta en main.