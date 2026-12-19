"""Render canonical procedural context for a legacy Blender skill name."""
import argparse
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validation_core import ROOT, catalog, existing


# Keep legacy names stable; these descriptions decide discovery at the old entrypoints.
ROUTE_DESCRIPTIONS = {
    "Blender_Character_Pipeline_Core": "Route a Blender character task to the relevant canonical procedure and scope its acceptance checks. Use for multi-stage work or an unclear Blender workflow.",
    "Blender_Reference_Reconstruction_SKILL": "Route images or a text design brief to visual-reference-reconstruction PASS 0: source analysis or canonical concept selection/Identity Lock, then reviewed auxiliary views before complex 3D modeling.",
    "Blender_Organic_Sculpting_SKILL": "Route organic or hard-surface sculpting, bounded form corrections and sculpted damage to canonical blender-sculpting. Use for sculpt execution, not final retopology or weight repair.",
    "Blender_Retopology_Deformation_SKILL": "Retopologize a Blender mesh or repair edge flow for required deformation. Use when topology is the diagnosed owner.",
    "Blender_Character_QA_SKILL": "Review a Blender character's geometry, reference match, deformation, animation or export with evidence. Use for validation, not unrequested edits.",
    "Blender_Animal_Anthropomorphic_Modeling_SKILL": "Model or substantially revise animals, creatures, quadrupeds, stylized pets or anthropomorphic animal characters when body-plan anatomy and animal/human feature integration are central.",
    "Blender_Iterative_Refinement_SKILL": "Iterate on a measured defect in an existing Blender asset using comparable before and after evidence. Use for repeated correction, not routine creation.",
    "Blender_Character_Rigging_Animation_Godot_SKILL": "Route legacy requests to separate rigging-skinning, animation, export-validation and Godot-asset-integration owners. Load only the stage relevant to the task.",
}

ROUTE_TECHNIQUES = {
    "Blender_Reference_Reconstruction_SKILL": "reference-registration.md",
    "Blender_Organic_Sculpting_SKILL": "sculpt-operations.md",
    "Blender_Retopology_Deformation_SKILL": "deformation-checks.md",
    "Blender_Character_QA_SKILL": "qa-evidence.md",
    "Blender_Iterative_Refinement_SKILL": "refinement-diagnostics.md",
    "Blender_Character_Rigging_Animation_Godot_SKILL": "animation-export.md",
}

SPECIALISTS = ("blender-rigging-skinning", "blender-animation",
               "blender-export-validation", "godot-asset-integration")
FORM_OWNERS = {"blender-character-modeling", "blender-anime-character-modeling",
               "blender-architecture-environment", "blender-environment-assets",
               "blender-props", "blender-vegetation"}


def document_paths(root, alias, *, task=""):
    """Ordered canonical document identities, independent of context transport."""
    return _paths_from_manifest(catalog(root), alias, task=task)


def _paths_from_manifest(manifest, alias, *, task=""):
    """Share one validated catalog within a delivery call, never across calls."""
    canonical = {s["id"]: s["path"] for s in manifest["skills"]}
    if alias not in manifest["blender_aliases"] and alias not in canonical:
        raise ValueError(f"Unknown Blender skill alias: {alias}")
    if alias in canonical and (alias in {'project-audit', 'contracts-lint', 'godot-project', 'godot-gameplay-implementation', 'godot-runtime-evidence'} or alias.startswith('production-')):
        paths = ['docs/foundation.md', canonical[alias]]
        if alias == 'contracts-lint': paths.extend(['docs/contracts.md', 'skills/contracts-lint/references/rule-lifecycle.md'])
        if alias == 'godot-project': paths.append('skills/godot-project/references/scene-ownership.md')
        if alias == 'godot-gameplay-implementation': paths.append('skills/godot-gameplay-implementation/references/editing.md')
        if alias == 'godot-runtime-evidence': paths.extend(f'skills/godot-runtime-evidence/references/{n}.md' for n in ('scenario-format', 'procedures', 'mcp-and-editor'))
        return paths
    paths = ["docs/foundation.md", "docs/blender-evidence.md", "skills/blender-pipeline/SKILL.md",
             "skills/blender-pipeline/references/core.md",
             canonical[alias] if alias in canonical else manifest["blender_aliases"][alias]["reference"],
             "skills/verification/SKILL.md"]
    if paths[4] in {canonical[s] for s in FORM_OWNERS}:
        paths.append("skills/blender-pipeline/references/techniques/form-development.md")
    if alias == "Blender_Character_Rigging_Animation_Godot_SKILL":
        paths.extend(canonical[s] for s in SPECIALISTS)
        paths.append("skills/blender-animation/references/motion.md")
    elif alias == "blender-vehicle-modeling" and task:
        import re
        # The context builder supplies positive clauses. Direct legacy reads remain bounded.
        clean = re.sub(r"\b(?:race|racing|animation|audio|sound|camera|wheel|music) tracks?\b|\btrack (?:width|day)\b",
                       "", task, flags=re.I)
        if re.search(r"\b(?:tanks?|tracked|tracks?)\b|\b(?:гусениц|гусенич|танк|бронетехник|вездеход)", clean, re.I):
            paths.append("skills/blender-vehicle-modeling/references/tracked-locomotion.md")
    elif alias == "blender-animation":
        paths.append("skills/blender-animation/references/motion.md")
    elif alias == "blender-destruction-assets":
        paths.append("skills/blender-destruction-assets/references/physics-and-verification.md")
    elif alias == "blender-imported-asset-recovery":
        paths.append("skills/blender-imported-asset-recovery/references/inspection.md")
    elif alias == "blender-reference-surface-transfer":
        paths.extend(["skills/blender-reference-surface-transfer/references/workflow.md",
                      "skills/blender-reference-surface-transfer/references/record.md",
                      "skills/blender-pipeline/references/surfaces.md"])
    elif alias == "blender-posteffects-polishing":
        paths.append("skills/blender-posteffects-polishing/references/finishing-techniques.md")
    elif alias == "blender-anime-character-modeling":
        paths.append("skills/blender-character-modeling/SKILL.md")
        paths.extend(f"skills/blender-anime-character-modeling/references/profile-{p}.md"
                     for p in ("body", "face", "hair", "look"))
    elif alias == "Blender_Reference_Reconstruction_SKILL":
        paths.append("skills/visual-reference-reconstruction/SKILL.md")
    elif alias == "blender-weapon-module":
        paths.extend(["skills/blender-weapon-module/references/functional-detail.md",
                      "skills/blender-weapon-module/references/module-interface.md"])
    elif alias == "blender-assembly-fit":
        paths.extend(["skills/blender-assembly-fit/references/diagnostic-protocol.md",
                      "skills/blender-assembly-fit/references/domain-cues.md"])
    elif alias == "blender-robot-mechanism-modeling":
        paths.extend(["skills/visual-reference-reconstruction/SKILL.md",
                      "skills/blender-pipeline/references/techniques/form-development.md"])
    if alias in {"visual-reference-reconstruction", "Blender_Reference_Reconstruction_SKILL", "blender-robot-mechanism-modeling"}:
        paths.append("skills/visual-reference-reconstruction/references/model-contract.md")
    if alias in {"blender-character-modeling", "blender-anime-character-modeling"} or paths[4] == canonical['blender-character-modeling']:
        paths.append("skills/blender-character-modeling/references/workflow-gates.md")
    if alias == 'verification':
        paths.append('skills/verification/references/dual-verification.md')
    if alias in ROUTE_TECHNIQUES:
        paths.append("skills/blender-pipeline/references/techniques/" + ROUTE_TECHNIQUES[alias])
    return list(dict.fromkeys(paths))


def render(root, alias):
    return "\n\n".join(f"SOURCE: {p}\n\n{existing(root, p).read_text(encoding='utf-8')}"
                        for p in document_paths(root, alias))


def router(root, alias):
    if alias == "Blender_Character_Modeling_SKILL":
        frontmatter = existing(root, "skills/blender-character-modeling/SKILL.md").read_text(
            encoding="utf-8").split("---", 2)[1]
        description = next(line.removeprefix("description: ") for line in frontmatter.splitlines()
                           if line.startswith("description: "))
    else:
        description = ROUTE_DESCRIPTIONS.get(
            alias, f"Compatibility route to the canonical Tools_C Blender procedures for {alias}.")
    return f'''---
name: {alias.lower().replace('_', '-')}
description: {description}
---
<!-- tools-c-router -->
<!-- tools-c-context-sha256: {hashlib.sha256(render(root, alias).encode()).hexdigest()} -->
# Tools_C compatibility entrypoint

This file contains no canonical production rules. Read the complete central context
before editing. Local agents: run `python "{root.as_posix()}/tools/read_blender_skill.py" {alias}`.
The default path is generated from installation configuration; TOOLS_C_ROOT overrides it.

For an MCP-only client, run this read-only snippet through Blender execute_python:

```python
import os, runpy
from pathlib import Path
tools_c = Path(os.environ.get("TOOLS_C_ROOT", {str(root)!r})).resolve()
reader = runpy.run_path(str(tools_c / "tools/read_blender_skill.py"))
context = reader["render"](tools_c, {alias!r})
print(context)
_result = {{"skill": {alias!r}, "content": context}}
```

If the central folder is unavailable, report SKIP with its missing path. Do not use
an obsolete project profile as a fallback. Load the active project's profile explicitly.
For an isolated machine, generate a materialized package with Tools_C
`tools/sync_blender.py --bundle NEW_DIRECTORY`; generated copies are not editable sources.
'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("alias")
    args = parser.parse_args()
    print(render(ROOT, args.alias))
