# Privacy

Leafbaton collects nothing. It makes no network connections.

It stores on your machine: project names and folder paths, git branch and commit, checkpoint text agents submit, paths of edited files, names of test programs with pass or fail, session identifiers, timestamps and process IDs. It does not record prompts, conversations, command lines, command output or the contents of your source files. Notes agents write are stored as given, after pattern-based redaction.

**Setup keeps copies of the agent configuration files it changes** (which can include other tools' settings and secrets) in `state/setup-backups`, readable only by your account, so you can restore them. `leafbaton backup` does not include them. Delete that folder when you no longer need it.

Your **agent** sends what it reads, including memory from Leafbaton, to its model provider under that provider's terms. Do not store anything in the vault that you would not give to your agent.

To erase data, delete the vault, state and backup folders.
