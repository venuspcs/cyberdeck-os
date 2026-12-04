# AIME 1.0.7.1

Draft. Not published. Version 1.0.7 stays the public release until this draft is published.

After an upgrade, AIME stops an older copy that is still holding ports 8765 and 8766, including one that answers 401, then starts the new service. You do not have to run `flatpak kill` first.

Download `AIME-aime-v1.0.7.1-x86_64.flatpak` and `SHA256SUMS`. Check the file with `sha256sum -c SHA256SUMS`, then `flatpak install --user AIME-aime-v1.0.7.1-x86_64.flatpak`. Chat, memory, and jobs stay.
