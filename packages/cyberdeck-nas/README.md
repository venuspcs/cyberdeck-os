# cyberdeck-nas

Our own dashboard for disks and shares. It is not HexOS.

Shipped in Beta 3:

- This package skeleton and `debian/` control files.
- `cyberdeck-nas` serves a local page that lists block devices from `lsblk`.
- The package builds a deb with `dpkg-deb`.

Deferred: users, SMART history, snapshots, backups, VM creation, game servers, Jellyfin, and a phone-app remote. Those are not in this package yet.
