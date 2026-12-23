# screenflow-agent

- Run `python3 -m unittest` after every change. Standard library only; ffprobe and osascript are the only outside programs.
- One set of code: the command line and the future MCP server both call `shotlist.parse`, `project.build`, `project.read` and `project.compare`.
- Never write to an existing project. `build` refuses, and must keep refusing.
- This repo is public. Never commit `.screenflow` projects, recordings or anything from ScreenFlow's app: projects hold file paths and disk ids.
- Tests can't show that ScreenFlow opens a project. When what we write changes, have a person open one, then update the table in README.md.
- New parts of the format: compare two small saved projects that differ by one change, then write it down in docs/FORMAT.md.
