# Tools_C 4.5.11

- Correct Russian/English diorama routing to avoid false imported-asset recovery and animation matches.
- Add optional header-only route preview and phased context delivery with retained document receipts; retain default context delivery.
- Keep the 34 canonical skill IDs and nine Blender aliases unchanged.
- Add routing and preview regression tests. The optional Blender MCP adapter exposes the same modes, defaults to context, and includes an offline FastMCP schema/response test.

Apply `adapters/blender-mcp-4.5.11.patch` to Blender-MCP-Co after its 4.5.8 adapter update. Sync the generated compatibility routers and restart the MCP service as needed; verify the loaded server hash and canonical version before use. The private workspace plugin and its bindings are separate.

Local acceptance recorded 59 core and 9 adapter structural checks, 91 focused tests, 22 adapter tests and a live phased diorama routing probe. The owner subsequently confirmed successful hands-on testing. The PR and release workflow provide separate clean-source checks; no new artistic or gameplay acceptance is claimed.

See [route preview and scoped reads](mega-tools.md#optional-route-preview-and-scoped-reads).
