#!/usr/bin/env python3
"""Genera el mod "Brimstone & Trisagion FPS" para el port de Android de Repentance.

Solo cambia Visible="true" -> Visible="false" en capas de animaciones (anm2).
No borra ni renombra capas ni animaciones (el port/juego las busca por nombre).

Uso: python3 build.py <carpeta-version>   (por defecto ../../1.7.9b.J835)
"""
import os, re, sys, json, shutil, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "1.7.9b.J835"))
OUT = os.path.join(HERE, "mod")

IMPACTS = [  # impactos de Brimstone / haz de luz (Trisagion) con gotas de sangre
    "resources/gfx/1000.050_brimstoneimpact.anm2",
    "resources/gfx/1000.050_shoopimpact.anm2",
    "resources-dlc3/gfx/1000.050_brimstoneimpact_big.anm2",
    "resources-dlc3/gfx/1000.050_brimstoneimpact_static.anm2",
    "resources-dlc3/gfx/1000.050_brimstoneimpact_poop.anm2",
    "resources-dlc3/gfx/1000.050_hotbrimstoneimpact.anm2",
    "resources-dlc3/gfx/1000.050_lightbeamimpact.anm2",
]
BEAMS = [  # rayos gruesos (Brimstone y variantes) y haz de luz (Trisagion)
    "resources/gfx/007.001_thick red laser.anm2",
    "resources/gfx/007.005_lightbeam.anm2",
    "resources/gfx/007.006_giant red laser.anm2",
    "resources/gfx/007.009_brimtech.anm2",
    "resources-dlc3/gfx/007.001_static laser.anm2",
    "resources-dlc3/gfx/007.011_thicker red laser.anm2",
    "resources-dlc3/gfx/007.012_thick brown laser.anm2",
    "resources-dlc3/gfx/007.014_thicker red laser tech.anm2",
    "resources-dlc3/gfx/007.015_giant red laser tech.anm2",
]
SWIRL = "resources/gfx/1000.071_brimstoneswirl.anm2"
BLOOD = "resources/gfx/1000.005_blood particle.anm2"

ANIM_RE = re.compile(r'(<Animation Name="([^"]*)".*?</Animation>)', re.S)
LAYER_RE = re.compile(r'<LayerAnimation LayerId="(\d+)" Visible="(true|false)">')


def hide(text, anims=None, layers=None):
    """Oculta las capas `layers` (ids, None = todas) en las animaciones `anims` (None = todas)."""
    count = 0

    def per_anim(m):
        nonlocal count
        block, name = m.group(1), m.group(2)
        if anims is not None and name not in anims:
            return block

        def per_layer(lm):
            nonlocal count
            if layers is not None and int(lm.group(1)) not in layers:
                return lm.group(0)
            count += lm.group(2) == "true"
            return '<LayerAnimation LayerId="%s" Visible="false">' % lm.group(1)

        return LAYER_RE.sub(per_layer, block)

    out = ANIM_RE.sub(per_anim, text)
    if count == 0:
        raise SystemExit("nada que ocultar: revisa el archivo")
    return out


def layer_id(text, name):
    m = re.search(r'<Layer (?=[^>]*Name="%s")[^>]*Id="(\d+)"' % re.escape(name), text)
    if not m:
        raise SystemExit("capa %r no encontrada" % name)
    return int(m.group(1))


def emit(dest_root, rel, fn):
    with open(os.path.join(SRC, rel), encoding="utf-8-sig", newline="") as f:
        text = f.read()
    new = fn(text)
    path = os.path.join(dest_root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(new)
    print("  ", os.path.relpath(path, OUT))


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    print("base (siempre activo): sin gotas ni salpicaduras de sangre del rayo")
    for rel in IMPACTS:
        emit(OUT, rel, lambda t: hide(t, anims={"Droplets", "Splat"}))

    ext = os.path.join(OUT, "options", "simple", "on")
    print("opción 'simple': rayos e impactos simplificados")
    for rel in BEAMS:  # sin destello en el origen del rayo (capa 'tip')
        emit(ext, rel, lambda t: hide(t, layers={layer_id(t, "tip")}))
    for rel in IMPACTS:  # sin brillo en el punto de impacto
        emit(ext, rel, lambda t: hide(t))
    emit(ext, SWIRL, lambda t: hide(t, layers={layer_id(t, "shadow"), layer_id(t, "back")}))

    gore = os.path.join(OUT, "options", "gore", "on")
    print("opción 'gore': sin partículas de sangre al dañar enemigos")
    emit(gore, BLOOD, lambda t: hide(t, anims={"BloodGib01", "BloodGib02", "BloodGib03"}))

    with open(os.path.join(HERE, "mod.json"), encoding="utf-8") as f:
        json.load(f)  # valida JSON estricto
    shutil.copy(os.path.join(HERE, "mod.json"), os.path.join(OUT, "mod.json"))

    zpath = os.path.join(HERE, "brimstone-trisagion-fps.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(OUT):
            for fn in sorted(files):
                p = os.path.join(root, fn)
                z.write(p, os.path.relpath(p, OUT))
    print("zip:", zpath)


if __name__ == "__main__":
    main()
