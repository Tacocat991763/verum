---
title: Projects
---

## Project names

Editor plugins usually take the project name from version control or your editor's workspace. The recorder uses the Git repository's folder name, or the current folder's name outside a repository.

If a plugin picks the wrong name, put the one you want on the first line of a `.wakatime-project` file in the project root:

```text title=".wakatime-project"
my-project
```

This file is read by editor plugins, not by the recorder. Each distinct name is a separate project, so choose it early.

## Share or archive

On the [Projects page](https://verum.screaminbanana.hackclub.app/my/projects) you can share a project, which creates a statistics page that anyone with the link can see, or archive it, which hides it from most lists and statistics without deleting its heartbeats.
