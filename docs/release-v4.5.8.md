# Tools_C 4.5.8

This patch extends named Blender captures to props and assets, adds optional
saved-file verification and compares matched material previews across a GLB
round trip. A receiver can verify a local copy or pull a binary through
Local Files MCP. Opt-in JSONL traces separate context requests from explicit
verification records.

See the [delivery guide](blender-delivery.md) for installation, API examples,
scope and limits. Apply the incremental Blender MCP adapter after 4.5.2.
ConHub 0.8.1 is sufficient. The previous one-time publishing workflow has been
retired. Standard test jobs remain active.
