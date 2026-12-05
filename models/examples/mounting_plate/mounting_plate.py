"""Example model: rounded mounting plate with 4 countersunk screw holes and an adjustment slot.

Shows the workspace conventions: dimensions as variables at the top, CadQuery fillet/chamfer,
and DXF (`tools/build.sh mounting_plate --dxf` -> the plate outline for a laser / CAD).
Print: flat, no supports.
"""
import cadquery as cq

# Plate
length = 80.0           # plate length (x)
width = 50.0            # plate width (y)
thickness = 5.0         # plate thickness
corner_r = 6.0          # corner rounding
edge_chamfer = 0.8      # top edge chamfer

# Screws (M4 countersunk)
hole = 4.4              # clearance hole
countersink = 8.6       # countersink diameter at the surface (90°)
hole_inset = 8.0        # hole centres from the plate edge

# Adjustment slot in the middle
slot_length = 30.0      # slot length centre to centre
slot_width = 6.4        # slot width (M6)

dxf_z = thickness / 2   # height of the DXF section

plate = (cq.Workplane("XY").box(length, width, thickness, centered=(True, True, False))
         .edges("|Z").fillet(corner_r)
         .faces(">Z").edges().chamfer(edge_chamfer))

dx, dy = length / 2 - hole_inset, width / 2 - hole_inset
plate = (plate.faces(">Z").workplane(centerOption="CenterOfBoundBox")
         .pushPoints([(sx * dx, sy * dy) for sx in (-1, 1) for sy in (-1, 1)])
         .cskHole(hole, countersink, 90))
plate = plate.cut(cq.Workplane("XY").slot2D(slot_length + slot_width, slot_width)
                  .extrude(thickness + 2).translate((0, 0, -1)))

result = plate
