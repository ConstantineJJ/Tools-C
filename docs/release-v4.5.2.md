# Tools_C 4.5.2

This release includes the local 4.5.1 Godot fixes and a Blender MCP adapter update.
All 34 canonical skill IDs and nine Blender aliases are preserved.

## Godot import

A timeout now produces a failed result with a log and SHA-256 even when Windows
returns partial text, raw bytes or no output. Use `--import-timeout 600` for a
large project if needed. The default is 120 seconds. Other probe deadlines and
the requirement to inspect errors remain unchanged.

## Blender MCP

The adapter patch checks the serialized tools/call result, including images,
structured data and SDK errors. Oversized responses return a small MCP error
before they reach the tunnel. A tool may already have changed the scene.
Check the current state before repeating an operation. Request a summary,
a smaller capture or a local file reference.

1. Update the canonical Tools_C directory. Keep private connection files local.
2. In a Blender-MCP-Co checkout with the 4.4.0 adapter patch, run
   `git apply --check /path/to/Tools_C/adapters/blender-mcp-4.5.2.patch`
   before applying the same patch with `git apply`. Skip this step if
   the result guard is already installed. No Blender add-on change is required.
3. From Tools_C run `python tools/sync_blender.py --project /path/to/Blender-MCP-Co`
   to regenerate both managed router directories. Keep any local edits for review.
4. After active work finishes, restart the Blender MCP process and verify
   `deployment_info` reports architecture 4.5.2, matching server hashes,
   `restart_required=false` and `max_mcp_result_bytes=6291456`.
5. Clear previous context receipts and request fresh context.

The adapter was tested with MCP Python SDK 1.30.0. Use its Python environment
to run `python -B -m unittest discover -s tests` in the adapter checkout.
Automatic recovery of a terminated Blender MCP child is a separate ConHub update.
