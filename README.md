# video-editor

Claude Code plugins for making videos. It holds one plugin, **screencast-editor**:

> Give it a reference video and a topic, and get a narrated, animated video in a similar style.

```
You:    Make a 3 minute video explaining database indexing for backend engineers,
        in the style of reference.mp4.
Claude: studies the reference as pages of frames, reuses the built-in animations that fit,
        writes new ones where the reference moves differently, narrates, captions,
        renders, checks, and tells you what it could not match.
```

It also works without a reference (the built-in animation library is then the style), and it can turn
a silent screen recording into a narrated demo.

## Install

Needs [Claude Code](https://claude.com/claude-code) and [uv](https://docs.astral.sh/uv/).

```bash
claude plugin marketplace add <this repository: owner/name, URL or local folder>
```

```bash
claude plugin install screencast-editor@video-editor
```

Details, the way it works and its limits: [plugin README](plugins/screencast-editor/README.md).
