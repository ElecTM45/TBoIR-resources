#!/usr/bin/env python3
"""Convierte "BETTER ACTIVES, POOLS, ROOMS, CHARACTERS AND MORE!" al formato patch/ del port.

Uso: python3 build.py <zip original V0.5> <carpeta de versión PC, p.ej. ../../1.7.9b.J835> <salida>

- Las tablas (items, items_metadata, players, itempools, bosspools, entities2) pasan a patch/:
  solo se escriben los registros y atributos que el mod cambia respecto al juego.
- Las salas (.stb) siguen siendo archivos completos (el port no admite patch para ellas).
- locusts.xml es un archivo completo (sin patch en el port), sin las langostas de Repentance+.
- Correcciones de la V0.5.1: ver CHANGELOG.txt.
"""
import collections, os, re, shutil, sys, tempfile, zipfile
from lxml import etree as E

SRC_ZIP, PC, OUT = sys.argv[1], os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
BASE = os.path.join(PC, "resources-dlc3")

# ---------------------------------------------------------------- decisiones V0.5.1
# Cambios sin documentar que se quitan (vuelven al valor del juego)
REVERT_ITEMS = {631, 483, 643, 655}            # Meat Cleaver, Mama Mega, Revelation, Spin to Win
REVERT_PLAYERS = {11: {"items"}, 39: {"items", "trinket"}}  # Lazarus Risen, Tainted Jacob fantasma
REVERT_ENTITIES = {("5", "10", "2"), ("821", "0", None)}     # corazón recogible "campeón", Blaster
# Valores que se fijan (lo que dice la lista o lo que faltaba)
ITEM_SET = {
    312: {"soulhearts": "2"},              # Maggy's Bow +1 Soul Heart
    642: {"maxcharges": "3"},              # Magic Skin 6 -> 3
    687: {"maxcharges": "3"},              # Friend Finder 4 -> 3
    158: {"maxcharges": "4"},              # Crystal Ball 6 -> 4
    721: {"shopprice": "15"},              # TMTRAINER 15 monedas
    352: {"maxcharges": "60"},             # Glass Cannon 2 s
    323: {"maxcharges": "8"},              # Isaac's Tears 0.25 s
    111: {"maxcharges": "120", "chargetype": "timed"},  # The Bean 4 s (Repentance+)
    421: {"maxcharges": "120", "chargetype": "timed"},  # Kidney Bean 4 s (Repentance+)
    294: {"maxcharges": "5"},              # Butter Bean 0.16 s
    604: {"maxcharges": "8"},              # Mom's Bracelet 0.25 s
    326: {"maxcharges": "90"},             # Breath of Life 3 s
    56:  {"maxcharges": "45"},             # Lemon Mishap 1.5 s
    219: {"hearts": "1", "blackhearts": "2"},  # Old Bandage (línea rota en V0.5)
    554: {"cache": "color firedelay shotspeed"},
    643: {"unset": "soulhearts"},          # Revelation sin los 2 corazones de alma (Repentance+)  # 2Spooky: recalcular cadencia y vel. de disparo (bono en el mod nativo)
}
# Etiquetas de items_metadata.xml (Repentance+): (tipo, id) -> (agregar, quitar)
MM = "monstermanual"
META_TAGS = {
    # Birthright de The Lost
    ("item", 33): ("nolostbr", ""), ("item", 282): ("nolostbr", ""), ("item", 138): ("nolostbr", ""),
    ("item", 549): ("", "nolostbr"), ("item", 115): ("", "nolostbr"), ("item", 72): ("", "nolostbr"),
    ("item", 292): ("", "nolostbr"), ("item", 13): ("", "nolostbr"),
    # Fuera de Greed: D7, Goat Head, Poke Go, Voodoo Head; trinkets Black Lipstick, Bible Tract, Child's Heart
    ("item", 437): ("nogreed", ""), ("item", 215): ("nogreed", ""), ("item", 599): ("nogreed", ""),
    ("item", 505): ("nogreed,summonable", ""),        # Poke Go: también sale en Lemegeton
    ("trinket", 17): ("nogreed", ""), ("trinket", 18): ("nogreed", ""), ("trinket", 34): ("nogreed", ""),
    ("trinket", 28): ("nochallenge", ""),              # Broken Ankh no sale en desafíos
    ("item", 482): ("", "nodaily"),                    # Clicker en desafíos diarios
    # Transformaciones
    ("item", 725): ("poop", ""),                       # IBS -> Oh Crap
    ("item", 148): ("fly", ""),                        # Infestation -> Beelzebub
    ("item", 519): ("baby", ""),                       # Lil Delirium -> Conjoined
    ("item", 390): ("angel", ""),                      # Seraphim -> Seraphim
    # Efecto compartido entre Tainted Lazarus y su forma muerta
    ("item", 602): ("lazarussharedglobal", ""),        # Member Card
    ("item", 692): ("lazarussharedglobal", ""),        # Sanguine Bond
    # Lemegeton: nuevas wisps
    ("item", 616): ("summonable", ""),                 # Bird's Eye
    ("item", 565): ("summonable," + MM, ""),           # Blood Puppy (+ Monster Manual)
    ("item", 652): ("summonable," + MM, ""),           # Cube Baby (+ Monster Manual)
    # Monster Manual
    ("item", 526): (MM, ""), ("item", 188): (MM, ""), ("item", 518): (MM, ""), ("item", 170): (MM, ""),
    ("item", 615): (MM, ""), ("item", 431): (MM, ""), ("item", 426): (MM, ""), ("item", 281): (MM, ""),
    ("item", 174): (MM, ""), ("item", 682): (MM, ""),
    ("item", 10): ("", MM),                            # Halo of Flies ya no
}
POOL_ADD = {"treasure": [("710", "1", "1", "0.1")],          # Bag of Crafting
            "planetarium": [("677", "0.8", "1", "0.1"),      # Astral Projection
                            ("700", "0.5", "1", "0.1")]}     # Echo Chamber
POOL_SKIP = {("planetarium", "694")}                          # Heartbreak (no estaba en la lista)
ENTITY_SET = {("80", "0", None): {"champion": "1"}}           # Moter campeón
TEXT = {"name", "description", "gfx", "achievement", "tags"}  # textos/etiquetas: no se tocan
LOCUST_SKIP = {9,12,19,48,52,53,62,63,64,68,69,71,73,74,89,95,99,100,106,108,110,112,114,116,125,140,144,150,154,162,165,168,169,172,176,178,180,182,183,187,190,191,194,200,201,202,207,209,210,213,214,220,228,230,231,232,236,237,242,243,244,247,248,250,254,256,258,259,262,264,265,266,267,269,272,273,276,277,278,279,280,281,300,302,303,306,308,309,310,313,314,315,317,321,330,331,335,336,337,342,350,353,356,363,367,371,372,375,378,379,385,387,388,391,393,395,398,399,401,402,403,404,405,408,409,415,417,418,420,423,425,429,432,436,443,446,447,448,449,450,453,457,459,460,462,463,466,469,473,491,495,497,498,502,503,506,508,511,514,517,519,520,524,525,533,541,542,543,544,546,548,549,554,560,561,563,570,574,575,576,581,583,591,592,593,594,596,597,598,603,606,608,614,615,617,618,629,637,643,645,646,647,663,679,689}
ANM2_NAMES = {  # nombre en el mod V0.5 -> nombre que pide el juego
    "006.002_blood_donation_machine.anm2": "006.002_blood donation machine.anm2",
    "006.005_devil_beggar.anm2": "006.005_devil beggar.anm2",
    "006.006_shell_game.anm2": "006.006_shell game.anm2",
    "006.007_key_master_1.anm2": "006.007_key master.anm2",
    "006.009_bomb_bum.anm2": "006.009_bomb bum.anm2",
}

# Textos al recoger el objeto (patch/stringtable.sta), en inglés y español
BK, SH = ("HP up + black heart", "+ Vida, + corazón negro"), ("HP up + soul heart", "+ Vida, + corazón de alma")
PICKUP_TEXT = {
    "2SPOOKY_DESCRIPTION": ("4me + tears up + shot speed up", "4me + cadencia, + vel. de disparo"),
    "RAW_LIVER_DESCRIPTION": ("HP up + soul heart + black heart", "+ Vida, + corazón de alma y negro"),
    "LUNCH_DESCRIPTION": BK, "DINNER_DESCRIPTION": BK, "DESSERT_DESCRIPTION": BK,
    "ROTTEN_MEAT_DESCRIPTION": BK, "BUCKET_OF_LARD_DESCRIPTION": BK, "SUPPER_DESCRIPTION": BK,
    "OLD_BANDAGE_DESCRIPTION": BK,
    "BREAKFAST_DESCRIPTION": SH, "A_SNACK_DESCRIPTION": SH, "MIDNIGHT_SNACK_DESCRIPTION": SH,
    "STEM_CELLS_DESCRIPTION": SH,
    "THE_NAIL_DESCRIPTION": ("Temporary demon form, no speed down", "Forma demoníaca (temporal), sin perder velocidad"),
    "IV_BAG_DESCRIPTION": ("Portable blood bank + HP up", "Banco de sangre portátil, + Vida"),
    "STIGMATA_DESCRIPTION": ("DMG + HP up x2", "+ Daño, + Vida x2"),
    "PLACENTA_DESCRIPTION": ("Regeneration + HP up x2 + black heart", "+ Regeneración, + Vida x2, + corazón negro"),
    "MAGIC_SCAB_DESCRIPTION": ("HP + luck up + black heart", "+ Vida, + Suerte, + corazón negro"),
    "CONVERTER_DESCRIPTION": ("Convert your soul + black heart", "Convierte tu alma, + corazón negro"),
    "MAGGYS_BOW_DESCRIPTION": ("HP up + soul heart + you feel healthy", "+ Vida, + corazón de alma; te sientes en plena forma"),
    "THUNDER_THIGHS_DESCRIPTION": ("HP up + black heart + speed down", "+ Vida, + corazón negro, - Velocidad"),
    "THE_BODY_DESCRIPTION": ("I feel all + full health", "Lo siento todo; salud completa"),
    "GLASS_CANNON_DESCRIPTION": ("Be gentle... + HP up", "Con cuidado... + Vida"),
    "JUPITER_DESCRIPTION": ("You're a gas giant! + heals", "¡Eres una enorme bola de gas! + cura"),
}

def load(path):
    t = open(path, encoding="utf-8-sig", errors="replace").read()
    t = t.replace('hearts="1 "maxhearts', 'hearts="1" maxhearts')  # error de la V0.5
    t = re.sub(r"&(?!(amp|lt|gt|quot|apos|#\d+);)", "&amp;", t)
    return E.fromstring(t.encode(), E.XMLParser(recover=True, remove_comments=True))

def elems(root, tags=None):
    return [e for e in root.iter() if isinstance(e.tag, str) and e is not root and (tags is None or e.tag in tags)]

def nums(s):
    return [x.strip() for x in (s or "").replace(" ", "").split(",") if x.strip()]

def write(path, root):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    E.indent(root, space="    ")
    open(path, "wb").write(E.tostring(root, encoding="utf-8", xml_declaration=False, pretty_print=True))

def node(parent, tag, attrs):
    e = E.SubElement(parent, tag)
    for k, v in attrs.items():
        e.set(k, v)
    return e

def main():
    tmp = tempfile.mkdtemp()
    with zipfile.ZipFile(SRC_ZIP) as z:
        z.extractall(tmp)
    top = next(os.path.join(tmp, d) for d in os.listdir(tmp))
    MR = os.path.join(top, "resources")
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    log = []

    # -------- items.xml
    base, mod = load(f"{BASE}/items.xml"), load(f"{MR}/items.xml")
    bi = {(e.tag, e.get("id")): e for e in elems(base)}
    root = E.Element("items")
    done = set()
    for m in elems(mod, {"passive", "active", "familiar", "trinket", "null"}):
        b = bi.get((m.tag, m.get("id")))
        if b is None:
            continue
        iid = int(m.get("id"))
        isitem = m.tag != "trinket" and m.tag != "null"
        if isitem and iid in REVERT_ITEMS:
            continue
        sets = {k: v.strip() for k, v in m.attrib.items() if k not in TEXT and b.get(k) != v}
        unset = [k for k in b.attrib if k not in m.attrib and k not in TEXT]
        if isitem and iid in ITEM_SET:
            sets.update(ITEM_SET[iid]); done.add(iid)
            unset = [k for k in unset if k not in sets]
        if iid == 219 and isitem:
            unset = []
        if sets or unset:
            a = {"id": m.get("id")}
            if unset: a["unset"] = " ".join(unset)
            a.update(sets)
            node(root, m.tag, a)
    for iid in set(ITEM_SET) - done:
        b = next(e for (t, i), e in bi.items() if i == str(iid) and t not in ("trinket", "null"))
        node(root, b.tag, {"id": str(iid), **ITEM_SET[iid]})
    write(f"{OUT}/patch/items.xml", root); log.append(f"items.xml: {len(root)} registros")

    # -------- items_metadata.xml
    base, mod = load(f"{BASE}/items_metadata.xml"), load(f"{MR}/items_metadata.xml")
    bi = {(e.tag, e.get("id")): e for e in elems(base)}
    root = E.Element("items")
    for m in elems(mod):
        b = bi.get((m.tag, m.get("id")))
        if b is not None and m.get("quality") != b.get("quality"):
            node(root, m.tag, {"id": m.get("id"), "quality": m.get("quality")})
    for (kind, iid), (add, rem) in META_TAGS.items():
        assert (kind, str(iid)) in bi, (kind, iid)
        a = {"id": str(iid)}
        if rem: a["tags-remove"] = rem
        if add: a["tags-add"] = add
        node(root, kind, a)
    write(f"{OUT}/patch/items_metadata.xml", root); log.append(f"items_metadata.xml: {len(root)} registros (calidades y etiquetas)")

    # -------- players.xml
    base, mod = load(f"{BASE}/players.xml"), load(f"{MR}/players.xml")
    bi = {e.get("id"): e for e in elems(base, {"player"})}
    root = E.Element("players")
    for m in elems(mod, {"player"}):
        b = bi.get(m.get("id")); pid = int(m.get("id"))
        a = {"id": m.get("id")}
        skip = REVERT_PLAYERS.get(pid, set()) | TEXT
        unset = [k for k in b.attrib if k not in m.attrib and k not in skip and k != "items"]
        if unset: a["unset"] = " ".join(unset)
        for k, v in m.attrib.items():
            if k in skip or b.get(k) == v:
                continue
            if k == "items":
                bm, mm = collections.Counter(nums(b.get(k))), collections.Counter(nums(v))
                add, rem = list((mm - bm).elements()), list((bm - mm).elements())
                if add: a["items-add"] = ",".join(add)
                if rem: a["items-remove"] = ",".join(rem)
            else:
                a[k] = v
        if "items" in b.attrib and "items" not in m.attrib and "items" not in skip:
            a["items-remove"] = ",".join(nums(b.get("items")))
        if len(a) > 1:
            node(root, "player", a)
    write(f"{OUT}/patch/players.xml", root); log.append(f"players.xml: {len(root)} personajes")

    # -------- itempools.xml
    base, mod = load(f"{BASE}/itempools.xml"), load(f"{MR}/itempools.xml")
    pb = {p.get("Name"): {i.get("Id"): i for i in elems(p)} for p in elems(base, {"Pool"})}
    root = E.Element("ItemPools"); n = 0
    for p in elems(mod, {"Pool"}):
        name = p.get("Name"); pe = None
        def put(attrs):
            nonlocal pe, n
            if pe is None: pe = node(root, "Pool", {"Name": name})
            node(pe, "Item", attrs); n += 1
        mi = {i.get("Id"): i for i in elems(p)}
        for iid, i in mi.items():
            if (name, iid) in POOL_SKIP: continue
            b = pb[name].get(iid)
            if b is None or dict(b.attrib) != dict(i.attrib):
                put(dict(i.attrib))
        for iid in pb[name]:
            if iid not in mi: put({"Id": iid, "remove": "true"})
        for iid, w, d, r in POOL_ADD.get(name, []):
            put({"Id": iid, "Weight": w, "DecreaseBy": d, "RemoveOn": r})
    write(f"{OUT}/patch/itempools.xml", root); log.append(f"itempools.xml: {n} entradas")

    # -------- bosspools.xml
    base, mod = load(f"{BASE}/bosspools.xml"), load(f"{MR}/bosspools.xml")
    pb = {p.get("name"): {b.get("id"): b for b in elems(p)} for p in elems(base, {"pool"})}
    root = E.Element("bosspools"); n = 0
    for p in elems(mod, {"pool"}):
        pe = None
        for b in elems(p, {"boss"}):
            o = pb.get(p.get("name"), {}).get(b.get("id"))
            if o is None or o.get("weight") != b.get("weight"):
                if pe is None: pe = node(root, "pool", {"name": p.get("name")})
                node(pe, "boss", {"id": b.get("id"), "weight": b.get("weight")}); n += 1
    write(f"{OUT}/patch/bosspools.xml", root); log.append(f"bosspools.xml: {n} jefes")

    # -------- entities2.xml
    base, mod = load(f"{BASE}/entities2.xml"), load(f"{MR}/entities2.xml")
    key = lambda e: (e.get("id"), e.get("variant", "0"), e.get("subtype"))
    bi = {key(e): e for e in elems(base, {"entity"})}
    root = E.Element("entities", anm2root="gfx/", version="5"); n = 0
    changes = {}
    for m in elems(mod, {"entity"}):
        b = bi.get(key(m))
        if b is None or key(m) in REVERT_ENTITIES: continue
        ch = {k: v for k, v in m.attrib.items() if k not in TEXT and k != "anm2path" and b.get(k) != v}
        if ch: changes[key(m)] = ch
    for k, v in ENTITY_SET.items(): changes.setdefault(k, {}).update(v)
    for (i, var, sub), ch in changes.items():
        a = {"id": i, "variant": var}
        if sub is not None: a["subtype"] = sub
        a.update(ch); node(root, "entity", a); n += 1
    write(f"{OUT}/patch/entities2.xml", root); log.append(f"entities2.xml: {n} enemigos")

    # -------- stringtable.sta (textos al recoger los objetos)
    root = E.Element("stringtable"); cat = node(root, "category", {"name": "Items"})
    for k, (en, es) in PICKUP_TEXT.items():
        ke = node(cat, "key", {"name": k})
        node(ke, "string", {"lang": "English"}).text = en
        node(ke, "string", {"lang": "Spanish"}).text = es
    write(f"{OUT}/patch/stringtable.sta", root); log.append(f"stringtable.sta: {len(PICKUP_TEXT)} textos")

    # -------- archivos completos: salas, langostas, animaciones
    for f in sorted(os.listdir(f"{MR}/rooms")):
        os.makedirs(f"{OUT}/resources/rooms", exist_ok=True)
        shutil.copy(f"{MR}/rooms/{f}", f"{OUT}/resources/rooms/{f}")
    # -------- locusts.xml: archivo completo (el port no acepta patch/ para esta tabla).
    # Números normales en vez de "&#49;.&#53;", y sin las langostas de Repentance+ (LOCUST_SKIP),
    # que el juego no tiene y el port deja fuera.
    loc = open(f"{MR}/locusts.xml", encoding="utf-8-sig").read()
    loc = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))), loc)
    loc = re.sub(r'<locust id="(\d+)"[^>]*/>',
                 lambda m: "<!--" + m.group(0) + "-->" if int(m.group(1)) in LOCUST_SKIP else m.group(0), loc)
    os.makedirs(f"{OUT}/resources", exist_ok=True)
    open(f"{OUT}/resources/locusts.xml", "w", encoding="utf-8").write(loc)
    log.append("locusts.xml: %d langostas activas" % sum(1 for l in loc.splitlines() if l.lstrip().startswith("<locust ")))
    os.makedirs(f"{OUT}/resources/gfx")
    for f in sorted(os.listdir(f"{MR}/gfx")):
        shutil.copy(f"{MR}/gfx/{f}", f"{OUT}/resources/gfx/{ANM2_NAMES.get(f, f)}")
    donation = os.path.join(PC, "resources/gfx/006.008_donationmachine.anm2")
    open(f"{OUT}/resources/gfx/006.008_donationmachine.anm2", "w", encoding="utf-8").write(
        speed_up(open(donation, encoding="utf-8-sig").read(), 2))
    log.append("salas, locusts.xml y 9 animaciones como archivos completos")

    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mod.json"), f"{OUT}/mod.json")
    shutil.rmtree(tmp)
    print("\n".join(log))

def speed_up(text, k):
    """Acelera un anm2 k veces: comprime la línea de tiempo y quita los fotogramas que caen juntos."""
    def frames(block):
        out, t = [], 0
        for fm in re.finditer(r"<Frame [^>]*/>", block):
            d = int(re.search(r'Delay="(\d+)"', fm.group(0)).group(1))
            out.append((t, fm.group(0))); t += d
        return out, t
    def squash(block, total_new):
        fr, _ = frames(block)
        kept = []
        for t, f in fr:
            nt = t // k
            if not kept or kept[-1][0] != nt:
                kept.append((nt, f))
        res = []
        for j, (nt, f) in enumerate(kept):
            end = kept[j + 1][0] if j + 1 < len(kept) else max(total_new, nt + 1)
            res.append(re.sub(r'Delay="\d+"', f'Delay="{max(1, end - nt)}"', f))
        return res
    def anim(m):
        a = m.group(0)
        fn = int(re.search(r'FrameNum="(\d+)"', a).group(1))
        if fn <= 1:
            return a
        new = max(1, -(-fn // k))
        a = re.sub(r'FrameNum="\d+"', f'FrameNum="{new}"', a, count=1)
        def track(tm):
            body = tm.group(2)
            fr = squash(body, new)
            if not fr:
                return tm.group(0)
            ind = re.match(r"\s*", body).group(0)
            tail = re.search(r"\s*$", body).group(0)
            return tm.group(1) + ind + ind.join(fr) + tail + tm.group(3)
        a = re.sub(r"(<(?:RootAnimation|LayerAnimation|NullAnimation)\b[^>]*>)(.*?)(</(?:RootAnimation|LayerAnimation|NullAnimation)>)", track, a, flags=re.S)
        a = re.sub(r'AtFrame="(\d+)"', lambda t: f'AtFrame="{min(new - 1, int(t.group(1)) // k)}"', a)
        return a
    return re.sub(r"<Animation [^>]*>.*?</Animation>", anim, text, flags=re.S)

if __name__ == "__main__":
    main()
