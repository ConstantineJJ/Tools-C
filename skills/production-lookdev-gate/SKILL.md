---
name: production-lookdev-gate
description: Establish a representative visual slice and evaluate it before mass asset production. Use before building environments, buildings, vehicles, vegetation, props, UI, lighting, or effects at scale, and after art direction changes.
---

# Production Lookdev Gate

Read the required [foundation contract](../../docs/foundation.md).

## Decide what must read

Before scaling production, name the focal idea, the costly uncertainty and what must survive. Use approved references, art bible and platform limits. Derive only missing essentials. Declare Blender still/scene, export or engine delivery. Use the intended renderer. A still needs no runtime.

## Prove it in context

Build the smallest useful slice: hero, environment sample, prop, scale cue, representative surfaces, camera, light and post. Include character or HUD if relevant. Before repeating a costly treatment, finish one difficult junction in context and check its most revealing angle. A local trial on one asset alone does not reopen production approval.

Inspect at intended screen size. Check silhouette, proportions, bevels, thickness and detail density. Check palette, roughness/metalness, texel density, normals and emission. Check key/fill, contrast, exposure, mood and readability at target distance, FOV or ortho scale and framing. Do categories cohere, respect the reference and preserve the focal point? For engine delivery verify import, shaders/materials, gameplay readability and performance budget.

## Compare and decide

Keep production (gameplay if applicable), hero detail and wide context captures. Add material or lighting diagnostics as needed. Before a change record REQUESTED IMPROVEMENT, MUST PRESERVE and KNOWN GOOD CAPTURES. Compare equivalent views, lighting, resolution and target settings. Check the intended gain against readability, other views, materials, cost and reference drift. Keep only a net gain.

Use OPEN, PASS, PASS WITH RECORDED LIMITATIONS, REWORK or BLOCKED. Passing requires the intended look, compatible categories, documented limits, no unresolved primary-form or lighting conflict and, where requested, verified engine appearance. Missing required evidence stays open or blocked. A local trial cannot clear a category.

Use these handoff fields. On approval pass the versioned baseline to downstream owners.

```text
LOOKDEV VERSION:
REFERENCE SET:
PALETTE:
SHAPE RULES:
MATERIAL RULES:
LIGHTING RULES:
CAMERA RULES:
DETAIL DENSITY:
RUNTIME LIMITS:
NEVER / AVOID:
APPROVED CAPTURES:

STATUS:
APPROVED VISUAL BASELINE:
PRODUCTION RULES:
RUNTIME RULES:
KNOWN LIMITATIONS:
ASSET CATEGORIES CLEARED FOR MASS PRODUCTION:
CATEGORIES STILL REQUIRING THEIR OWN TEST:
```

Stop once this guides production. Build a full level only on request.

## Pitfalls / Lessons Learned

Reopen on material changes to direction, camera requirements, renderer or platform constraints, incompatible new categories or repeated local failures pointing to a bad baseline. Skip routine prop churn. Preserve comparable views and engine settings.
