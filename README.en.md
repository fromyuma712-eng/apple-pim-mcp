# apple-pim-mcp

[![test](https://github.com/fromyuma712-eng/apple-pim-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/fromyuma712-eng/apple-pim-mcp/actions/workflows/test.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![platform: macOS](https://img.shields.io/badge/platform-macOS-lightgrey.svg)

[日本語](README.md) | English

A local MCP (Model Context Protocol) server that lets an AI client such as Claude Code read and write Reminders and Notes on macOS. One file, Python standard library only, stdio transport only.

## Tools

Eight tools: list reminder lists, list, add and complete reminders, list note folders, search, read and create notes. Deleting is left out on purpose, because a deletion made by mistake by an AI cannot be undone.

## Requirements

macOS with `/usr/bin/python3`. No dependencies.

## Usage

Add this to the `mcpServers` section of your MCP client, with the path to your copy:

```json
{
  "mcpServers": {
    "apple-pim": {
      "command": "/usr/bin/python3",
      "args": ["/path/to/apple_pim_mcp.py"]
    }
  }
}
```

macOS asks for permission to control Reminders and Notes on first use. Without it, each tool returns an error.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Issues in English or Japanese are welcome.

## Use of AI

The code was written by Claude (Anthropic). The author chose the apps and tools to cover and the no-delete policy, and tried all eight tools on a real Mac.

## License

[MIT](LICENSE)
