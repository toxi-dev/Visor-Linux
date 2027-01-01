# Home enrollment qualification, 2027-01-01

The offline KVM run used the pinned Home ISO, Linux 7.3.11-arch1-2,
4 GiB of guest RAM and four vCPUs. SIGKILL stopped the enrollment process
on either side of the local pacman transaction. The VM then shut down
normally before each cold start. This tests process interruption across
boots. Pulling power mid-extraction remains untested.

All five Secure Boot starts selected the same UKI path. The first three
booted identical bytes. After adoption the real updater installed a signed
initramfs hook alongside the two release upgrades. The fourth start booted
the changed image. A separate signing interruption and offline repair
produced the final image. TPM measurements were unavailable.

The following excerpts come from guest serial logs and an independent
offline container test with two trusted release signers. The SHA-256 next
to each log name identifies the original local log before filtering.
Ephemeral key, image and boot identifiers vary across runs.

## before.log

`074621f134697ed5ee7278663f382fb72655dc088b371bd42e4bd71d34a648b2`

```text
VM_BOOT SecureBoot=1 kernel=7.3.11-arch1-2 id=43ef2849-72ec-45c4-9320-21375217067a
VM_ENTRY visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
330faf233f75532bb92f8aa0e8390979652d7d2e7f48f9f28cc87f50463b4879  /boot/EFI/Linux/visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
ENROLL_RECOVERY prepared resume
VM_ENROLL_KILL before
VM_DURABLE prepared
VM_RESULT=0
```

## after.log

`d97b5151b1c9c9251e8177dd2e5f34e3aa7a95c36cd60ce6aae0259547f5d8b4`

```text
VM_BOOT SecureBoot=1 kernel=7.3.11-arch1-2 id=e0dc5d56-1ae9-4e6f-a6ec-307ab45e08e1
VM_ENTRY visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
330faf233f75532bb92f8aa0e8390979652d7d2e7f48f9f28cc87f50463b4879  /boot/EFI/Linux/visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
ENROLL_RECOVERY prepared resume
VM_ENROLL_KILL after
VM_DURABLE adopting
VM_RESULT=0
```

## upgrade.log

`29151e8923cdf5608424266a9b7edffac5def744d4059339cf3937821726b118`

```text
VM_BOOT SecureBoot=1 kernel=7.3.11-arch1-2 id=f1803f07-69a6-4245-b272-d6fc473fbe1d
VM_ENTRY visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
330faf233f75532bb92f8aa0e8390979652d7d2e7f48f9f28cc87f50463b4879  /boot/EFI/Linux/visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
ENROLL_RECOVERY adopting finish
ENROLL_VERIFIED a2dce435938b62f817b88fe847a43553ae9b10d4ea8c4192a2a96875b9a6c1a5
VM_VERIFIED 31 legacy backups, only two signed packages, unchanged ESP file hashes and UKI record
Visor database signature matches the pinned release primary key.
e3fa4fbe87c57c65df7586a36a626dd304a87f1733ab14d68b27f90d1043f07b  /boot/EFI/Linux/visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
{"stage": "verified", "updated": 1798799679}
VM_MANAGED_UPGRADE_OK
VM_RESULT=0
```

## repair.log

`f355924b374cf22336cc259975d988bea205f959b87144182b6deb94533b1b4b`

```text
VM_BOOT SecureBoot=1 kernel=7.3.11-arch1-2 id=857cab15-252b-46d8-88f6-eec2e3512810
VM_ENTRY visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
e3fa4fbe87c57c65df7586a36a626dd304a87f1733ab14d68b27f90d1043f07b  /boot/EFI/Linux/visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
{"stage": "verified", "updated": 1798799679}
VM_MANAGED_REBOOT_OK
Visor database signature matches the pinned release primary key.
VM_INTERRUPTED packages-running -> packages-complete
{"stage": "packages-complete", "updated": 1798799689}
b033821ccc3c6d0cc5850dde81feed7ad24a8bd2f807efb71abaea5f9c3fded8  /boot/EFI/Linux/visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
{"stage": "verified", "updated": 1798799692}
VM_OFFLINE_REPAIR_OK
VM_RESULT=0
```

## final.log

`ad38963f3ead98e2958b3874a66cf0f804573ac6ea6400430729fc991ff5aec7`

```text
VM_BOOT SecureBoot=1 kernel=7.3.11-arch1-2 id=ea376500-a9b6-4f7a-9c92-2e835f9bca9a
VM_ENTRY visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
b033821ccc3c6d0cc5850dde81feed7ad24a8bd2f807efb71abaea5f9c3fded8  /boot/EFI/Linux/visor-161600cc-52b1-4bb6-8941-a1a7c12bfde7.efi
{"stage": "verified", "updated": 1798799692}
VM_REPAIR_REBOOT_OK
VM_RESULT=0
```

## pin.log

`3170f42562f2c1b14840dcb531031365d5494bf0d9c542e022a1548d6cc26e6b`

```text
PASS_OTHER_TRUSTED_PRIMARY_REJECTED
Visor database signature matches the pinned release primary key.
PASS_PINNED_DATABASE_UPGRADE
```
