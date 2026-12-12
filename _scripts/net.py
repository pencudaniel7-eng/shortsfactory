#!/usr/bin/env python
"""
net.py - requests to the outside world, made carefully.

The factory talks to three servers: ElevenLabs, Pexels and Mixkit. Three
things are worth doing properly, and none of them were:

**A key has no business on the command line.** curl was handed the header like
this:

    curl -H "xi-api-key: sk_..." ...

On Windows, any process can read any other process's command line for the same
user - one `Get-CimInstance Win32_Process` and the key is on screen. This is
not theoretical: it is how keys leak off people's machines, through whatever
is running in the background without their knowledge. Here the header goes out
through a config file curl reads from standard input, so it never appears in
the process list.

**Redirects are not allowed to go anywhere.** `-L` follows any redirect, to any
host and any protocol. A compromised response could have sent the request to
an internal address. Now only https is accepted, and at most five hops.

**Every request has a deadline.** Without a timeout, a server that never
answers holds the button open forever.
"""

import os
import subprocess

CURL = "curl"

# https only, and https only after a redirect
SAFE = ["--proto", "=https", "--proto-redir", "=https", "--max-redirs", "5"]


def request(args, headers=None, timeout=300, text=False):
    """
    Curl, with the headers passed through stdin so they never reach the
    process list.

    `headers` e o lista de siruri "Nume: valoare". Tot ce e secret intra pe
    acolo, niciodata in `args`.
    """
    config = ""
    for header in headers or []:
        # quotes and backslashes are escaped, or a header containing a
        # quote would break the config file
        escaped = header.replace("\\", "\\\\").replace('"', '\\"')
        config += 'header = "%s"\n' % escaped

    command = [CURL] + SAFE + list(args)
    if config:
        command += ["--config", "-"]

    options = {
        "capture_output": True,
        "timeout": timeout,
        "input": config.encode("utf-8") if config else None,
    }
    if text:
        options.update({"encoding": "utf-8", "errors": "replace"})
        options["input"] = config if config else None

    return subprocess.run(command, **options)


def fetch_file(url, target, timeout=600, headers=None, agent=None,
               minimum=1000):
    """
    Downloads a file. True only if what came out is the size expected.

    `target` e intotdeauna o cale construita de noi, niciodata un nume venit
    from the server - which is why nothing can be written outside the folder.
    """
    args = ["-sL", "--fail", "--max-time", str(timeout - 60 if timeout > 120 else timeout),
            "-o", target, url]
    if agent:
        args = ["-A", agent] + args
    try:
        done = request(args, headers=headers, timeout=timeout)
    except Exception:
        return False
    good = (done.returncode == 0 and os.path.isfile(target)
            and os.path.getsize(target) >= minimum)
    if not good and os.path.isfile(target):
        try:
            os.remove(target)
        except OSError:
            pass
    return good
