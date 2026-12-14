# Tools_C 4.5.0 · Godot Fix

This release candidate keeps the 34 canonical skill IDs and nine Blender aliases. Tools_C
and Constantine-Hub ship separately. The Godot adapter and project add-on still need
their own integration and live acceptance.

## Changes for existing users

- Scenarios require integer frames, one assertion type per record and at least one check.
  Split mixed records before running older fixtures. A successful result accounts for
  every declared step and assertion. A tap releases on the following tick.
- Use `--require-l3` for jobs that need runtime evidence. Schema checks run without
  launching Godot. Missing resources fail the parse gate. A valid relocated UID
  produces a stale path entry. Logs retain their own paths and SHA-256 digests.
- A known Godot error needs an explicit pattern and reason. Accepted lines remain in
  the report. Leave this option off for add-on import acceptance.
- Godot-only tasks receive a smaller document set. Empty routes can suggest owners
  while retaining `ok=false`. The catalog digest covers Markdown, skill scripts,
  the manifest and the router sources. Clear old receipts after updating.
- Tracked vehicles use recipe D under vehicle modeling. Their motion guide loads on
  relevant requests. Mixed geometry requests keep the host first after any required
  reference stage. QA review and export requests keep their own scopes.
- Capture verification checks PNG structure and declared resolution. The GLB inspector
  covers more camera, material and light properties. The atlas helper now uses one
  configured job per bake. See [the bake procedure](../skills/blender-pipeline/references/techniques/game-atlas-bake.md).

## Packaging and acceptance

Run `python -B tools/build_plugin.py --target claude --out ../packages` or select
`--target codex` for the thin router. Both use the committed Git tree. Only the optional
private Codex build reads `.local/.app.json`. Keep that package outside the checkout.
The two distributions serve different hosts. Do not install either over a live adapter.

Before tagging, check the test matrix, the companion adapter against 4.4.5 and the
candidate commit, and the installed version after merge. Confirm all five Godot entries,
direct reads, combined context delivery and an import with the editor open. A passing
fixture does not certify the owner's installation, visual quality or gameplay feel.
