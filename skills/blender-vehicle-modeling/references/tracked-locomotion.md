# Tracked locomotion for game vehicles

Read for a vehicle whose tracks are visible in the requested view or motion. Use the approved model contract, the project scale and the intended camera. Keep the vehicle body, paint, art direction and import orientation under the existing vehicle owner. A tracked tractor, snow groomer and fictional crawler can share a motion recipe without sharing a silhouette.

## Establish the contact geometry

1. In a side view mark the ground plane, lower body clearance, drive sprocket, idler, road wheel centers and any return rollers visible in the source. Mark the inside face of the belt and its thickness separately. In front view mark the centerline of each belt and the width including any raised tread. Keep wheel centers and the vehicle origin in one coordinate system.
2. Let L be the length of the flat ground contact patch. Let B be the spacing between the center planes of the two belts. Record both at the same scale. The project brief gives L/B around 1.2–1.8 as a visual starting point when judging the apparent turning footprint. This is a comparison aid. It is not a pass criterion or a physics model. Preserve approved proportions outside that range.
3. Build one closed guide along the belt center. Offset the rolling envelope by half the belt thickness. Use tangent runs between the end arcs and guide the upper return past the rollers. Keep the lower contact face on the ground. Check upper sag in silhouette before adding a tread pattern. If only one side is visible, document what was inferred on the hidden side.
4. For separate links, measure the evaluated curve in world units after applying scale. Let p be the approved distance between consecutive link centers. Choose an integer N near the contour length divided by p. Adjust the visible return sag within the reference envelope until the contour measures N × p. If that cannot fit, revisit the guide or link count. Avoid stretching the final link or silently changing pitch. Sample distances 0 through (N − 1) × p. The closing point repeats the first position.
5. Check the local tangent and transverse axes at both end arcs. A flipped normal can put tread blocks inside the loop. Mirror the approved side, apply the intended handedness, then inspect normals and UV direction. Keep individual wheel pivots centered. Represent visible suspension arms and wheel travel with a small set of poses when requested. A deforming suspension simulation is outside this recipe.

## Choose a representation from the camera

| Representation | Geometry and draw cost | GLB and Godot handoff |
|---|---|---|
| Continuous strip with scrolling UVs | Two low-density loops with bevels where the silhouette needs them. A shared texture can reduce material changes. Tread depth will flatten at grazing angles. | Export a mesh with continuous UV distance. Recreate scrolling in the target material and check both sides. A Blender shader driver alone will not carry motion. |
| Link instances distributed along a guide | Detail cost is roughly N times the visible triangles of a link per side. Instancing can share geometry. Measure actual submissions in the target renderer. | Keep an editable source and verify what the exporter emits. If the curve or instance animation is lost, rebuild distribution in the engine or choose a baked variant. |
| Baked link transforms | Close-view silhouette survives, with more nodes, keys, draw submissions and animation data. Sample only as densely as the closest shot needs. | Bake evaluated local transforms into a looping clip. Reimport the GLB and inspect a mid-cycle pose and the loop seam in Godot. Confirm that mirrored links follow the same physical travel. |

Measure the exported triangle count, material slots and visible draw calls for the chosen variant in a comparable shot. Do not equate one material with one draw call. For distant views keep the outer contour and switch to a strip before tiny gaps shimmer. Preserve contact height and animation phase across the switch.

## Match motion and attachments

For a straight preview use the signed speed v in scene units per second. With one UV repeat covering d scene units, scroll at v / d repeats per second. Pick the sign from the UV orientation. Each roller with radius r turns at angular speed v / r radians per second. Use its own radius. Compare a marked tread to a stationary ground marker over a known time interval. The lower run should appear stationary relative to the ground during steady travel without slip. Scrub forward, pause and reverse.

Check that fenders, side skirts and covers clear the outside tread and do not intersect the upper return. Keep attachment markers and the pivot of any rotating upper assembly on the host. Pass only the agreed local transform and envelope to the separate visual module owner. Check the rest pose and two additional visible poses before handing the result to rigging.

## Manual review and recurring faults

Capture side, front, three-quarter and ground-level views at rest. Review the same views with one link marked after a short advance. Compare the left and right sag, the wheel-to-belt contact, clearance under covers and the ground line. Record occluded areas as unverified. These checks are manual until dedicated fit checks exist.

- **VEH-008.** A pattern painted on a box loses the loop silhouette. Show the end arcs, return and ground contact as geometry at the required camera distance.
- **VEH-009.** A partial link or gap at the seam indicates a mismatch between guide length and pitch. Recheck scale, count and the return curve, then inspect the closing pair.
- **VEH-010.** A sliding footprint indicates a UV period, speed or direction mismatch. Measure a single repeat in scene units and compare the marked tread against wheel travel.
