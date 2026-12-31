# External STEP conformance samples

Downloaded from `jijinbei/solidcraft` `tests/step-conformance` (commit
`c23bc3dd96257eefcf9653137890aed7d826edb0`), dedicated to the public domain
under CC0 1.0. Files are unmodified; used for regression checks of generated
analytic geometry, unit conversion, placement, repeated occurrences, and
single-boundary full-circle fan/cap cases.

Files included here:

- `cylinder_inch.step` — AP214 cylinder exported in inches
- `cylinder_placed.step` — cylinder placed via representation relationship
- `cylinder_twice.step` — same cylinder occurrence referenced twice
- `cone_point.step` — cone side with circular base boundary (apex fan)
- `dome.step` — spherical cap with circular boundary (latitude grid)
- `cylinder.step` — unit cylinder (multi-bound cylindrical face)
- `sheet_disc.step` — large sheet disc (radius 1800, thickness 19)
- `cylinder_nurbs.step` — NURBS cylinder (B-spline side face without pcurves)
- `dome_nurbs.step` — rational B-spline hemisphere (single closed boundary, no pcurves)
- `grooved_shaft.step` — large multi-face grooved shaft (753 faces / ~48k triangles)
- `cone_point_vertex.step` — cone side with circular base plus VERTEX_LOOP apex
- `cylinder_seam.step` — cylinder with split seam edges
- `far_cylinder.step` — cylinder translated far from origin (100000 mm)
- `plate_100_holes.step` — rounded plate with 100 circular holes (110 faces)
- `tiny_pin.step` — tiny cylinder (0.01 scale, small volume)
- `torus_ring_nurbs.step` — half-torus ring as rational B-spline surface
- `washer.step` — hollow washer with planar annular faces and two cylindrical walls
