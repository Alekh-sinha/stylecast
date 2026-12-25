# stylecast

**Give your coding agent a topic and a video whose style you like. Get a narrated, animated explainer.**

![A video about RAG made with stylecast](docs/demo.gif)

A Claude Code plugin. It studies your reference video as pages of frames, like a comic, reuses its built-in
animations where they fit, writes new ones where the reference moves differently, then narrates, captions,
renders and checks the result. Without a reference, the animation library is the style. It can also turn a
silent screen recording into a narrated demo.

## Install

Needs [Claude Code](https://claude.com/claude-code), [uv](https://docs.astral.sh/uv/) and Python 3.12 or 3.13.

```bash
claude plugin marketplace add Alekh-sinha/stylecast
```

```bash
claude plugin install stylecast@stylecast
```

Start a new Claude Code session, then ask for a video, for example:

> Make a 3 minute video explaining database indexing for backend engineers, in the style of reference.mp4.

The first run downloads the Python packages, voice and speech models and a headless browser
(under 1 GB in total), so it is slow. If the `stylecast` server fails to
connect that first time, start Claude Code once with `MCP_TIMEOUT=300000 claude` so the download can finish. See [what it downloads and sends](plugins/stylecast/README.md#what-it-downloads-and-sends).

How it works, the animation library, costs and limits: [plugin README](plugins/stylecast/README.md).

MIT licence.
