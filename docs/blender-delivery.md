# Tools_C 4.5.8 · Blender delivery audit

Base v4.5.2, 15 December 2026. The review found two different gaps. The capture
API lacked a general named target. Export, verification and observability each
had useful checks but no shared handoff for these cases. No hub change is required.

## Installation

Apply the Tools-C commit on v4.5.2. In the separate Blender MCP project with
the 4.5.2 guard already installed, run git apply --check and then git apply with
the absolute path to [the incremental adapter](../adapters/blender-mcp-4.5.8.patch).
From Tools_C run `python tools/sync_blender.py --project <Blender-MCP-Co>`.
Restart that bridge when idle and refresh its client catalog. Check deployment_info,
the target enum and the optional save flag. A workspace plugin alone cannot do this.
The 34 canonical owners and nine compatibility aliases remain unchanged.

## TC-01 · Named targets

Use `capture_viewport(target="asset", object_names=["Panel"])`. The prop and
character scopes use the same explicit unique names. Active, selected and scene
retain their original scope. A missing object never falls back to the full scene.

## TC-02 · Artifact transfer

ConHub 0.8.1 Local Files already supplies paginated file_hash and file_read.
For a shared filesystem use `python tools/artifact_transfer.py source.glb new.glb`
with an optional `--sha256` from the sender. For two environments run on the receiver
with Tools_C/tools on the Python path and an authorized MCP ClientSession.

```python
from artifact_transfer import pull
receipt = await pull(session, remote_path, new_local_path, expected_sha256=sender_digest)
```

Return only the receipt. The client follows cursors, decodes 16 KiB ranges in
memory and checks revision, length, SHA-256 and published bytes. No JSON or
compressed sidecar. Remote reads default to 256 MiB maximum and remain subject
to service policy. Destination parent must exist and support hard links. Existing
files are never replaced. Large files incur multiple round trips. This is a pull
into the client filesystem, not a cloud upload or a new chat tool.

## TC-03 · Saved document

Use `save_blend_file(filepath=path, verify=True)`. Inspect both saved and
verification.ok. If verification fails after a save, investigate before retrying.
Inside Blender use `verify_saved_blend(objects=["Panel"], materials=["Paint"])`
from tools/blender_saved.py to check an existing file without saving. A temporary
copy avoids opening the active document as a library. Allow enough temporary
space for one copy. The check covers the data-block index, not external textures,
animation fidelity or complete scene equivalence.

## TC-04 · GLB evidence

Set `"visual_compare": true` in an export_validate job to request two additional
256 px material previews with one fixed view, frame, camera, lighting and device.
The source is captured after the non-mutation check and the GLB in a fresh process.
Inspect both PNGs and validation.json. Delta statistics use the foreground union.
A structural pass or a small difference cannot certify visual acceptance. Use more
views for critical details and evaluate the final renderer separately.

## TC-05 · Local trace

Set TOOLS_C_TRACE_DIR to a private per-run directory in the Blender MCP process
environment before startup. Unset disables tracing. Tools_C_Session_Trace.jsonl
contains process session ID, UTC time, elapsed milliseconds, tool and error status,
route reasons, skill IDs, catalog version and document hashes when available.
An attempt number above one denotes identical arguments following failure in
that process. This is an inference. No raw arguments, code, task or output payloads
are logged. File names and hashes can still be sensitive. Manage retention locally.

A context request never proves execution. For work outside observed calls, append
an explicit caller attestation to the same directory through session_trace.Trace
using `trace = Trace(directory, tools_root)` and
`trace.evidence("blender-export-validation", "REVIEW", [glb, report])`.
Reuse that instance for related attestations. Each writer has its own session ID.
The bridge cannot attribute arbitrary Python writes, other MCP processes or
concurrent agents to a skill automatically. Use separate directories for isolated runs.

## Checks

Run `python -B tools/check.py --self` and `python -B -m unittest discover -s tests`.
For a disposable smoke test run Blender in factory background mode with
`--disable-autoexec --python-exit-code 1 --python tests/blender_458_probe.py -- <new-dir>`.
Run `python tools/export_validate.py <new-dir>/job.json --blender <exe> --output <new-dir>/roundtrip`.
