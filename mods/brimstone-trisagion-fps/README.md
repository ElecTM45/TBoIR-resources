# Brimstone y Trisagion FPS (port de Android de Repentance)

Mod de recursos para reducir los sprites que se dibujan al disparar **Brimstone** y **Trisagion**.
Solo marca capas de animación como invisibles (`Visible="false"`); no borra ni renombra capas ni animaciones.

## Instalar
Menú principal → **Mods → + Add mod** → `brimstone-trisagion-fps.zip` → reiniciar el juego.

## Qué cambia
| Parte | Siempre | Ajuste "Rayos simplificados" | Ajuste "Sin trozos de sangre" |
|---|---|---|---|
| Gotas y salpicaduras de sangre que suelta el rayo (Blood Drop / Splat) | ocultas | | |
| Brillo en el punto de impacto del rayo (Brimstone, Trisagion, variantes) | | oculto | |
| Destello en el origen del rayo (capa `tip`) | | oculto | |
| Sombra y fondo del remolino de carga de Brimstone | | ocultos | |
| Trozos de sangre al dañar enemigos (`BloodGib01-03`, afecta a todas las armas) | | | ocultos |

Los ajustes se activan en la página del mod (Mods → flecha del mod) y requieren reiniciar.

## Regenerar
`python3 build.py ../../1.7.9b.J835` (o la carpeta de otra versión). Si quieres máxima compatibilidad,
exporta los archivos del juego (Mods → Export game files) y pasa esa carpeta descomprimida.
