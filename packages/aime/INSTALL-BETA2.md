# AIME Beta 2 — install and pair two machines

This file is the old beta pairing note. Version 1.0.7 is the next public release. Install that Flatpak from the steps in README.md. 1.0.6 is not a public release. 1.0.5 stays test-only.

Beta, for testing only. AIME on each machine keeps its window and API on `127.0.0.1:8765`. That address is not reachable from the network. The only network port is **TCP 8766**, and it speaks TLS. It listens only when a pairing key is set, peer mode is turned on, and the allowlist has at least one entry. The allowlist then decides which machine on your subnet may connect. There is no UDP discovery. Ollama stays on each machine; a job that runs on the other machine goes through port 8766.

Flatpak's network permission cannot be limited to one port. The app itself only listens on the loopback API and on TCP 8766.

## Install the Flatpak

Download the Actions artifact named `AIME-beta2-x86_64` from the workflow run on this branch. It is a zip. Unzip it and use the `.flatpak` file inside.

On each machine:

```sh
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user AIME-beta2-x86_64.flatpak
flatpak run io.github.venuspcs.AIME
```

The Flatpak is not part of Cyberdeck OS. That image only has a desktop shortcut that opens the download page. Install the Flatpak yourself on Ubuntu, Debian, Fedora, Arch, Linux Mint, Zorin, Pop!_OS, openSUSE, or Cyberdeck OS.

The first window offers **Set up this computer**. It installs the host helper, offers compressed swap when the computer has none, and installs Ollama when it is missing. Your password is asked each time. If pkexec is missing, the window tells you the package for that distro and stops. AIME does not open firewall ports; it tells you to allow TCP 8766 and UDP 8767 from the LAN only if you turn pairing on.

Ollama listens on 127.0.0.1:11434. AIME does not publish it. If it is already installed, setup leaves it.

## Pair them

Pick one pairing key and put the same key on both machines. Do not send it in chat or put it in a project file. On each machine, edit the AIME config (`~/.config/aime/config.json`) so it contains:

```json
{
  "apiKey": "<the pairing key>",
  "peer": { "enabled": true, "port": 8766 },
  "peers": { "allow": ["https://<the-other-machine>:8766"] }
}
```

`<the-other-machine>` is that computer's address on your LAN. Use a private address on the same subnet. AIME refuses public addresses, addresses outside your subnet, and any host that is not on this list. Quit AIME completely on both machines (close the window, and end the Flatpak process if it is still running), then start it again. A normal close-and-reopen of a still-running process does not reload this file.

In the peers list you should see the other machine and its models. A job set to run on that machine is sent over port 8766, runs there with that machine's own models, and the result comes back the same way.

## Talk key on KDE

Meta+Space starts listening on Plasma Wayland and on Plasma X11. Press it again to stop. The text-box key is separate (Ctrl+Alt+T unless you changed it). The wake word is on unless you turn it off: say "Amy". A very loud microphone is turned down automatically. Settings → Voice → Microphone gain has a "Hot mic" step if it is still too loud.

Shortcuts are loaded into the running KWin over D-Bus. AIME does not install files under `~/.local/share/kwin/scripts`. After a start, `voice.log` should contain a `hotkey: registered` line. If registration fails, that log names the reason and the mini window says so.

If no model is running, AIME says that out loud and offers to install Ollama. This Flatpak does not contain a language model.

Quit AIME completely after installing this build (`flatpak kill io.github.venuspcs.AIME`), then start it again. If an older AIME left a KWin script loaded, remove it and log out of Plasma once:

```sh
rm -rf ~/.local/share/kwin/scripts/aime ~/.local/share/kwin/scripts/aime-hotkeys
qdbus6 org.kde.KWin /Scripting org.kde.kwin.Scripting.unloadScript aime-hotkeys
qdbus6 org.kde.KWin /Scripting org.kde.kwin.Scripting.unloadScript aime-hotkey-talk
qdbus6 org.kde.KWin /Scripting org.kde.kwin.Scripting.unloadScript aime-hotkey-type
```

In `~/.config/kwinrc`, under `[Plugins]`, set any `aime` line to `false`. Log out and back in, then start AIME.

## Root

AIME never keeps root. If an agent asks for an administrator command, the window shows the exact command. Approving it asks for your password that one time. The next request asks again.

## X accounts (Version 1)

Create one app in the X developer console. Register this redirect URI for it: `http://127.0.0.1:8765/api/x/oauth/callback` (change the port if you changed AIME's loopback port). In the X tab, save the app's client id. If the app has a client secret, save that too. Both stay in an encrypted file in the AIME config directory on that machine. They are not in the Flatpak.

Each person connects their own account. AIME stores that account's token encrypted and separate from every other account, and sends it only to the official API. Set a spend cap before a paid call. The tab shows the estimated price and refuses a call that would pass the cap. A plain post is $0.015, a post that contains a URL is $0.20, a block, mute, or DM is $0.015, a post read is $0.005, and a user or follower read is $0.010.

Browser mode is a different path, for one account you sign into yourself in the embedded window. It does not use the API. Automating the X website is against X's rules and can lock that account. AIME stops on a login, a code, a captcha, or a warning. Warning posts stay drafts until you click Publish, unless you turn on auto-post. The API path is the supported one.
