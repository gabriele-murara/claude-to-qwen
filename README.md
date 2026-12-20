# claude-to-qwen

**English** | [Italiano](README.it.md)

A Claude skill that splits software development between two models:

- **Claude** is the architect and supervisor: it plans, breaks the work into small tasks, reviews the code and verifies it with tests and real tools;
- **Qwen**, a local model served by [Unsloth Studio](https://unsloth.ai), is the programmer and writes the code.

The goal is to have a local model generate most of the code, while Claude focuses on what matters most: design, review and verification. It is meant for well-known frameworks and ships with specific rules for **Laravel** (`references/laravel.md`).

> The skill's instructions (`SKILL.md`, `references/`, `prompts/`) are written in Italian. Claude follows them just as well, and you can talk to it in any language.

## Requirements

- Claude Code (or another environment where Claude can run commands and **reach the Qwen server over the network**);
- Python 3.8 or later (the script only uses the standard library);
- Unsloth Studio running a Qwen model, on the same machine or on another one in your local network;
- an Unsloth Studio API key, saved in `~/.config/unsloth/api_key` (permissions 600) or in the `QWEN_API_KEY` environment variable.

> Claude environments that run code in a cloud sandbox (Claude on the web, some desktop app setups) usually **cannot reach** `127.0.0.1` or your local network. There the skill loads, but it cannot talk to Qwen.

## Installation

Copy or clone the folder into your Claude Code skills, named `claude-to-qwen`:

```bash
# for all projects
git clone https://github.com/gabriele-murara/claude-to-qwen ~/.claude/skills/claude-to-qwen
# or for a single project
git clone https://github.com/gabriele-murara/claude-to-qwen .claude/skills/claude-to-qwen
```

For apps that import a skill from a zip file, compress the folder so that `SKILL.md` is at the root of the archive (or inside a single `claude-to-qwen/` folder).

## Usage

Ask Claude, for example:

> Use Qwen on server 192.168.1.50:8888 to add post management to my Laravel project, with CRUD, validation and tests.

Claude checks the connection, writes a plan in the project's `.qwen/PIANO.md`, creates the skeleton with `artisan`, assigns the tasks to Qwen one at a time, and reviews and verifies each result. Prompts and responses stay in the project's `.qwen/` folder: add it to the project's `.gitignore` if you don't want to version it.

The script can also be used by hand:

```bash
python3 tools/ask_qwen.py --host 192.168.1.50:8888 --check
python3 tools/ask_qwen.py --host 192.168.1.50:8888 --status
python3 tools/ask_qwen.py --host 192.168.1.50:8888 --system-file prompts/system.md \
  --prompt-file task.md --files app/Models/Post.php --out response.md
python3 tools/ask_qwen.py --extract response.md --dest . --dry-run
python3 tools/ask_qwen.py --help
```

The server address can be passed with `--host` or set in the `QWEN_HOST` environment variable (default `127.0.0.1:8888`). `QWEN_MODEL` picks a specific model instead of the first Qwen model the server exposes.

## Structure

```
claude-to-qwen/
├── SKILL.md              # instructions for Claude (workflow, parameters, rules)
├── references/
│   └── laravel.md        # rules for Laravel projects, read only when needed
├── prompts/
│   └── system.md         # system prompt for Qwen
└── tools/
    └── ask_qwen.py       # Unsloth Studio client and file extraction
```

To add another framework, create `references/<framework>.md` following `laravel.md` and list it in the "File della skill" table in `SKILL.md`.

## Security

- The skill never prints or copies the API key.
- On a local network, traffic to Unsloth Studio is unencrypted HTTP, key included: use it only on trusted networks.
- File extraction rejects paths outside the destination folder and writes nothing if any block is invalid.
- Claude does not send `.env` files, secrets or personal data to Qwen, and asks for permission before commands that delete data, install packages or reload the model.

## License

[MIT](LICENSE)
