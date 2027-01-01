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

## Additional controlled power-cut and real kernel transition

A subsequent isolated run on January 1 used official signed Arch kernel
7.3.10-arch1-1 and 7.3.11-arch1-2. The main virtual disk was unchanged by
the separate disposable power-cut overlay. The guest fanotify open permission
event blocked pacman after exactly three new and 24 original payload files
were observed. The host killed only that QEMU process. The rescue boot kept
the original signed UKI and refused mixed-state enrollment with the persisted
lock and transaction evidence intact. This is safe refusal, not successful
automatic rollback. The original main-path disk then completed enrollment,
a full native signed upgrade including the genuine kernel-version transition,
and offline repair, booting the updated kernels under Secure Boot.
The following log hashes are from the complete local proof set before filtering:

| Log | SHA-256 |
| --- | --- |
| before.log | 809425e6b862c553298f92017b8a67c273be43fe992024fe77e93b05057fcb51 |
| after.log | 8bae15375dec4091b94e130b484ad5571118ebe07470c6afd9eebdc1c75b02c5 |
| cut.log | ab31840b0b41c885f24cfba005c444a8b69d35c9fb2d99983db19a9ea70067a8 |
| rescue.log | e64cfa7f436418e96a7e02e11920c59346d34945fcb43b5de245372c1de3384a |
| upgrade.log | c55c3230679819c9d4ab0ec4779cb6d74c7458486669214aa1fb218f48ae69dc |
| repair.log | 4d143a32408c9eb20ad03babc73fcc606b965764f99e812c03d0c4322406a161 |
| final.log | ca06ed6f1c91e2476e9a84c1b3908e4dc87404401c7b84ca81b96af2ba01b4b7 |
| qcow-check.log | b2134439768e50c31c97e0637c9d3e791ef6fb342b36e7b30fcc9292dae4d834 |

```text
VM_BOOT SecureBoot=1 kernel=7.3.10-arch1-1
VM_MIXED 3 new 24 original
VM_CUT_POINT visor-readiness.desktop HOST_POWER_CUT_CONFIRMED
VM_BOOT SecureBoot=1 kernel=7.3.10-arch1-1
VM_MIXED_REFUSED original signed boot and transaction evidence retained
VM_RESULT=0
VM_BOOT SecureBoot=1 kernel=7.3.10-arch1-1
VM_VERIFIED 31 legacy backups, only two signed packages, unchanged ESP file hashes and UKI record
Visor database signature matches the pinned release primary key.
VM_MANAGED_UPGRADE_OK
VM_BOOT SecureBoot=1 kernel=7.3.11-arch1-2
VM_MANAGED_REBOOT_OK
VM_INTERRUPTED packages-running -> packages-complete
VM_OFFLINE_REPAIR_OK
VM_BOOT SecureBoot=1 kernel=7.3.11-arch1-2
VM_REPAIR_REBOOT_OK
```

The main-path signed UKI hashes were 18b1fc2d2f23f69759fe0eba9ec38d4b62c2ac1b511322d6346cd37890ab6f3f
(before enrollment), 8eb503af73fa47dedfa869782f18ceab845f43a3340fc36dfcb204930582204a
(after the managed kernel upgrade), and 52a20171ff72aebce7b62d117e3778850c842ef6113a00325b1dc3b6718bdb0e
(after offline signing repair). The qcow2 check reported no errors. TPM
measurements, arbitrary power failures, physical firmware and a complete
mixed-state restore are not qualified. Production adoption remains disabled
until authenticated maintenance provisioning and owner-approved offline
recovery are completed.
