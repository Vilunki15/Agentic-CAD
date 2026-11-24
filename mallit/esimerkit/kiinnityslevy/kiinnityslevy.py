"""Esimerkkimalli: pyöristetty kiinnityslevy, 4 upotettua ruuvinreikää ja säätöura.

Näyttää työtilan konventiot: mitat muuttujina alussa, CadQueryn fillet/chamfer, ja DXF
(`tools/build.sh kiinnityslevy --dxf` -> levyn ääriviiva laserille / CAD:iin).
Tulostus: lappeellaan, ei tukia.
"""
import cadquery as cq

# Levy
pituus = 80.0           # levyn pituus (x)
leveys = 50.0           # levyn leveys (y)
paksuus = 5.0           # levyn paksuus
nurkka_r = 6.0          # nurkkien pyöristys
reuna_viiste = 0.8      # yläreunan viiste

# Ruuvit (M4 uppokanta)
reika = 4.4             # läpireikä
upotus = 8.6            # upotuksen halkaisija pinnassa (90°)
reika_reunasta = 8.0    # reikien keskiö levyn reunasta

# Säätöura keskellä
ura_pituus = 30.0       # uran pituus keskiöstä keskiöön
ura_leveys = 6.4        # uran leveys (M6)

dxf_z = paksuus / 2     # DXF-poikkileikkauksen korkeus

levy = (cq.Workplane("XY").box(pituus, leveys, paksuus, centered=(True, True, False))
        .edges("|Z").fillet(nurkka_r)
        .faces(">Z").edges().chamfer(reuna_viiste))

dx, dy = pituus / 2 - reika_reunasta, leveys / 2 - reika_reunasta
levy = (levy.faces(">Z").workplane(centerOption="CenterOfBoundBox")
        .pushPoints([(sx * dx, sy * dy) for sx in (-1, 1) for sy in (-1, 1)])
        .cskHole(reika, upotus, 90))
levy = levy.cut(cq.Workplane("XY").slot2D(ura_pituus + ura_leveys, ura_leveys)
                .extrude(paksuus + 2).translate((0, 0, -1)))

result = levy
