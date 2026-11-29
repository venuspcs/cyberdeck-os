# AIME Beta 2 — install and pair two machines

Beta, for testing only. AIME on each machine keeps its window and API on `127.0.0.1:8765`. That address is not reachable from the network. The only network port is **TCP 8766**, and it speaks TLS. It opens only after you set a pairing key and list the other machine. There is no UDP discovery. Ollama stays on each machine; a job that runs on the other machine goes through port 8766.

## Install the Flatpak

On each machine:

```sh
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user AIME-beta2-x86_64.flatpak
flatpak run io.github.venuspcs.AIME
```

Ollama must already be running on that same machine, on the loopback address. AIME does not publish it.

## Pair them

Pick one pairing key and put the same key on both machines. Do not send it in chat or put it in a project file. On each machine, edit the AIME config (`~/.config/aime/config.json`) so it contains:

```json
{
  "apiKey": "<the pairing key>",
  "peer": { "enabled": true, "port": 8766 },
  "peers": { "allow": ["https://<the-other-machine>:8766"] }
}
```

`<the-other-machine>` is that computer's address on your LAN. Use a private address on the same subnet. AIME refuses public addresses, addresses outside your subnet, and any host that is not on this list. Restart AIME on both machines after saving.

In the peers list you should see the other machine and its models. A job set to run on that machine is sent over port 8766, runs there with that machine's own models, and the result comes back the same way.

## Root

AIME never keeps root. If an agent asks for an administrator command, the window shows the exact command. Approving it asks for your password that one time. The next request asks again.
