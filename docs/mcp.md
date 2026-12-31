# Use BloodVector as memory for AI apps

BloodVector includes a local [MCP](https://modelcontextprotocol.io) server. Apps such as Claude and Cursor can use it to save facts and find them again in later chats, with no code. All your apps share the same memories, and several can be open at once.

You need Python 3.11+ on an Apple silicon Mac (macOS 15 or later) or 64-bit Linux ([supported systems](../sdk/python/README.md)).

## 1. Install

BloodVector is not on PyPI yet, so install the wheel that GitHub builds.

1. Sign in to GitHub and open the latest [successful Wheels run](https://github.com/abhinab1751/BloodVector/actions/workflows/wheels.yml?query=branch%3Amain+is%3Asuccess). Under **Artifacts**, download `wheel-macos-arm64`, `wheel-linux-x86_64` or `wheel-linux-arm64`, and unzip it.
2. Install it in its own environment. This example is for a Mac with the unzipped folder in Downloads.

   ```sh
   python3 -m venv ~/.bloodvector/venv
   ~/.bloodvector/venv/bin/python -m pip install "$(ls ~/Downloads/wheel-macos-arm64/bloodvector-*.whl)[mcp,semantic]"
   ```

3. Check the setup. The first run downloads a 31 MB language model, so that recall works by meaning.

   ```sh
   ~/.bloodvector/venv/bin/bloodvector-mcp --semantic --check
   ```

   It prints `Ready.` and the configuration for your apps, with your own paths filled in:

   ```text
   Ready. Memories are stored in /Users/you/.bloodvector/memory

   Configuration for your AI apps:

   {
     "mcpServers": {
       "bloodvector": {
         ...
       }
     }
   }
   ```

To install from a source checkout instead, [build the worker](../README.md#build-from-source) and use `"./sdk/python[mcp,semantic]"` with `pip install -e`.

## 2. Connect your apps

Use the configuration that `--check` printed. If the file already has an `mcpServers` section, add only the `"bloodvector": { ... }` entry to it.

- **Claude desktop app:** Open Settings, then Developer, then **Edit Config**. Paste the configuration into `claude_desktop_config.json` and save. Quit the app completely and open it again.
- **Cursor:** Paste the configuration into `~/.cursor/mcp.json` and restart Cursor.
- **Claude Code:** Run this in a terminal.

  ```sh
  claude mcp add --scope user bloodvector -- ~/.bloodvector/venv/bin/bloodvector-mcp --semantic
  claude mcp list
  ```

  The list shows `bloodvector` as connected.

Any other app that runs local MCP servers can use the same configuration.

## 3. Try it

1. In one chat, write: `Remember that I cycle to work every day.` The app may ask you to allow the `remember` tool.
2. Start a new chat, or use another app, and ask: `Check your memory. How do I commute?`

It should answer that you cycle to work. You can also read the database directly. Paste this into a terminal:

```sh
~/.bloodvector/venv/bin/python - <<'PY'
from pathlib import Path
from bloodvector import AgentMemory, LocalEmbedding

path = Path.home() / ".bloodvector/memory"
with AgentMemory("shared", "default", path=path, embed=LocalEmbedding()) as memory:
    for hit in memory.recall("commute", top_k=20):
        print(hit.memory_id, hit.text)
PY
```

## Tools

| Tool | What it does |
| --- | --- |
| `remember` | Saves one fact, with an optional importance from 0 to 1. Saving the same text again keeps the first copy. |
| `recall` | Returns the best matches for a question, 5 by default and 50 at most. Weak matches are included. |
| `forget` | Deletes one memory by ID and rewrites the journal file without it. This also clears expired memories. |

The app's model decides when to call them. If it doesn't, ask it to check or save to its memory.

## Options

| Option | Default | Meaning |
| --- | --- | --- |
| `--path` | `~/.bloodvector/memory` | Database folder |
| `--semantic` | off | Recall by meaning with the [local model](agent-memory.md#ready-made-local-model). Without it, recall only matches words. |
| `--agent`, `--user` | `shared`, `default` | The [scope](agent-memory.md) to use. Change them to keep an app's memories separate. |
| `--check` | | Tests the setup, prints the configuration and exits |

Give every app the same options. Memories saved with `--semantic` are not visible without it, and the other way round.

## How several apps share one database

Only one process can hold a BloodVector database. Each app starts its own MCP server, so the server opens the database for a single call and closes it straight after. If another app is using it at that moment, the server waits up to 10 seconds.

Opening replays the whole journal, so each call gets slower as the database grows. On a Linux test machine, a word-matching recall including the open took 6 ms with 1,000 memories and 37 ms with 10,000.

A Python program that keeps the same folder open blocks the apps until it closes it.

## Privacy

Memories are stored unencrypted on your computer, and BloodVector sends them nowhere. The app does send whatever it recalls to its own model provider, as with the rest of your chat. Don't save passwords or keys.

## If it doesn't connect

- Run the `--check` command again and read its message.
- Check that the configuration file is valid JSON and has full paths.
- Read the logs. The Claude desktop app writes them to `~/Library/Logs/Claude/mcp-server-bloodvector.log` on a Mac. In Cursor, open the Output panel and choose **MCP Logs**.
- "Another program is keeping the memory database open" means a script or notebook has the folder open. Close it.
