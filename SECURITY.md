# Security policy

## Threat model

WoWS Remote Agent assumes the gaming PC and the Tailscale tailnet are controlled by the owner. It does not make an untrusted Windows host safe. The bearer token is a second layer of protection, not a replacement for private networking.

The project deliberately excludes:

- arbitrary command or shell execution;
- arbitrary executable paths supplied by a remote caller;
- arbitrary text entry;
- movement and combat keys such as W/A/S/D;
- game-memory reading, injection, hooks, or anti-cheat bypasses;
- autonomous combat workflows.

## Operating recommendations

- Never forward the listening port from a public router.
- Keep `allow_direct_actions` set to `false` unless actively debugging.
- Keep the bearer token out of repositories and chat logs.
- Use Tailscale ACLs to permit only the controller device.
- Keep the local emergency stop hotkey available.
- Review `audit.jsonl` after unexpected behavior.
- Treat screenshots as sensitive because they can include notifications or other applications.

## Reporting a vulnerability

Open a GitHub security advisory rather than a public issue when the vulnerability could expose a desktop, token, or remote-control capability. Do not include live credentials or screenshots containing personal information.
