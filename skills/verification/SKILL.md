---
name: verification
description: Verify a scoped change or delivered asset with static checks, engine/runtime probes and reviewed visual evidence (L1-L4), including convergence of repeated fixes, and report PASS/WARN/SKIP honestly. Use for QA, acceptance and regression checks; it grants no permission to edit the asset.
---

# Verification

Read the required [foundation contract](../../docs/foundation.md).

## Instruction Priority

Use user criteria and active project contracts first. Lower-level checks never replace required runtime, visual or human-observed behavior.

## Domain constraints

- Protected: the subject under review and comparability of baseline evidence; restore temporary probe state.
- Owned edits: diagnostic setup and evidence files within scope, or a separately requested fix.
- Acceptance: every applicable criterion has a supported PASS, WARN, FAIL or SKIP with reason and a clear remaining owner.

## Evidence levels

Use the level definitions and verdict semantics in the foundation. Read
[engine probe limits](../../docs/engines.md) before L2/L3 runs and
[evidence methods](references/evidence.md) for visual, pose or performance comparisons.
For Blender, use [snapshot/capture/export tools](../../docs/blender-evidence.md):
STRUCTURAL PASS is separate from VISUAL SKIP, VISUAL REVIEW REQUIRED and VISUAL PASS.
A PNG must be inspected for the named criterion before visual acceptance.
Godot checks: [godot-runtime-evidence](../godot-runtime-evidence/SKILL.md); the log decides, not the exit code.

## Final QA receipt

For full character final acceptance, use the existing
[Blender character QA matrix](../blender-pipeline/references/qa.md)
and the task-local [QA receipt checker](../../tools/qa_gate.py).
Visual review needs opened images, reviewer observations and comparable source
evidence; a metadata checker does not prove a declared PASS. The completeness
gate blocks missing high_45/low_45 and orthographic views, relevant closeups,
user-marked red flags, protected-zone regressions or pending inspection.
Separate STATIC_VISUAL / EXPORT / RIG_READY / DEFORMATION_READY / GAME_READY,
with reasons for any SKIP/NOT_APPLICABLE.

## ARTISTIC_REVIEW

[Agent Vision](../../docs/agent-vision.md) supplies optional measured evidence.

Read the [dual verification protocol](references/dual-verification.md) before
ARTISTIC_REVIEW, freshness or corrections in existing receipts. Report technical
and artistic results separately. The QA judge compares reviewed evidence with
the stated acceptance criteria and records unresolved findings. An independent
critic is optional and must be a separate read-only agent without access to the
edit history. Otherwise record SELF_REVIEW. Preserve locked design and accepted
regions. Metadata PASS cannot establish artistic quality.

## Anti-degradation and stop

[Optional convergence](../../docs/project-review.md): manual/L4 stays open.

Skill-rule trials: [protocol](references/behavioral-tests.md). Offline PASS is not agent execution.

Use [QA profiles](../blender-pipeline/references/techniques/qa-profiles.md) for changed dependencies.
Local work does not replace final saved-file/delivery gates.

Compare the requested improvement with affected views, topology, deformation, animation, runtime stability or complexity as applicable. Keep an improvement without material regression; correct a bounded one; otherwise restore only your own attempt through the project's recovery method. Stop once the required evidence, result and open checks are reported. Test counts and exit codes alone do not establish visual or user-feel acceptance.

## Pitfalls / Lessons Learned

### VER-001
- Symptom: a better front render hides a worse profile or deformation.
- Cause: changed presentation or one-view acceptance.
- Rule: compare fixed views and affected poses; reproduce the user's actual settings.
- Automated check: V1 cannot judge visual quality; evidence remains L4.
- Verification: inspect before/after views and relevant poses explicitly.
- Added from / context: existing Blender QA/refinement procedures and ArcEngine verification reference.
- Version: 0.1.0, 2026-09-21.
