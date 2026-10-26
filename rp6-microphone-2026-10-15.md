# Retroid Pocket 6 microphone trial — 2026-10-15

## Outcome

Sustained microphone capture still does not work on Armada. The tested routes
produce a fixed startup transient followed by zeros. This was reproduced with
direct ALSA, PipeWire/Pulse, and Firefox. The experimental source and route
service were removed, all changed mixer controls were restored to the measured
baseline, and no audio capture was retained.

A follow-up source and boot audit did not validate the suspected SoundWire
port-map mismatch. Do not change the DTB on that basis. A subsequent reversible
mixer matrix exhausted the plausible DMIC6/DMIC7/DMIC8 gate translations and
all nine variants failed identically. The remaining problem is below ordinary
UCM/PipeWire policy and is now best taken upstream with the collected RP6
evidence rather than guessed at through more boot or mixer changes.

## Baseline and rollback

The supervised test ran on Fedora 44, kernel 7.2.3, PipeWire 1.6.8,
WirePlumber 0.5.14, and ALSA 1.2.16.1. Before changing mixer controls, the
complete card state, installed UCM file, full mixer listing, package versions,
and hashes were saved under:

```text
~/retroid-pocket-backups/rp6-mic-handset-20261015-234546/
```

The installed UCM profile defines playback only. ALSA exposes capture at
`hw:0,2` (`MultiMedia3 Capture`), while the normal PipeWire configuration
exposes only the speaker and headphone monitor sources.

Final rollback state:

- `TX_AIF1_CAP Mixer DEC0 = off`
- `TX DEC0 MUX = MSM_DMIC`
- `TX SMIC MUX0 = ZERO`
- `DMIC6 Switch = off`
- `DMIC7 Switch = off`
- `DMIC6_MIXER Switch = off`
- `DMIC7_MIXER Switch = off`
- `DMIC8_MIXER Switch = off` (confirmed during the follow-up audit)
- `DEC0 MODE = ADC_DEFAULT`
- `TX_DEC0 Volume = 84`
- PipeWire, PipeWire-Pulse, and WirePlumber active
- normal speaker and headphone sinks present
- no managed microphone source or route service installed

The immutable `/usr/share/alsa/ucm2/AYN/Odin2/HiFi.conf` was never changed.

## Tested mixer route

Stock Android's working `handset-mic` path is:

```text
TX_AIF1_CAP Mixer DEC0 = on
TX DEC0 MUX             = SWR_MIC
TX SMIC MUX0            = SWR_MIC10
DMIC6 ChMap              = SWRM_TX3_CH3
DMIC6_MIXER Switch       = on
DMIC7_MIXER Switch       = on
```

Linux exposes no `DMIC6 ChMap` mixer control. The first translation enabled
both Linux `DMIC6/7 Switch` SoundWire port controls and both DAPM mixer gates.
A second translation enabled only the DMIC6 port, matching Android's single
DMIC6 channel-map assignment, while retaining both mixer gates. Both variants
selected `SWR_MIC10`, `SWR_MIC`, `DEC0`, and the measured baseline 0 dB
`TX_DEC0` gain. Both failed identically.

## Why the initial result was misleading

The first four-second direct ALSA and PipeWire captures contained about 27,500
non-zero samples and returned without driver errors. Whole-file peak/RMS checks
therefore looked successful. Repeated tests produced essentially the same
non-zero count and peak, which was suspicious.

The helper was strengthened to inspect the final second separately. An
eight-second direct ALSA test with the DMIC6-only port variant showed:

```text
capture_bytes=1536000 samples=768000
peak=3549 rms=125.77 nonzero_samples=27551
tail_peak=0 tail_rms=0.00 tail_nonzero_samples=0
```

A twelve-second PipeWire test, with ALSA mmap disabled so PipeWire used the
same read/write access mode as `arecord`, showed the same failure:

```text
capture_bytes=1966080 samples=983040
peak=3549 rms=111.17 nonzero_samples=27551
tail_peak=0 tail_rms=0.00 tail_nonzero_samples=0
```

The repeated 27,551-sample burst is a deterministic startup transient, not
sustained microphone input. Earlier notes calling those captures successful
were corrected.

## PipeWire, reboot, and Firefox observations

A temporary user-level PipeWire adapter exposed `hw:0,2` as
`alsa_input.platform-sound.rp6_internal_mic`. A route service tested both
pre-audio-stack and post-audio-stack ordering, including two fresh reboots.
Changing service ordering could make the startup transient reappear after boot
but did not provide sustained capture.

Firefox 155 successfully requested permission from a page served only at
`127.0.0.1`. PipeWire showed an active, uncorked Firefox capture stream from
the correct RP6 source. The page displayed an initial meter reaction and then
silence. A simultaneous `parec` capture also contained only zeros, proving the
problem was below the browser meter. The local browser test server and files
were removed afterward.

No test sent audio off-device. Every sample was written only to `/dev/shm`,
reduced to numeric statistics, and deleted.

## Cleanup defect encountered

The first direct-test cleanup exposed two helper defects after capture: a
shell-local filename was unavailable to the exit trap, and `alsactl restore`
returned success while an immutable-system config warning prevented the
changed controls from being restored. The exact temporary file was identified
and deleted, every changed control was manually restored and verified, and the
helper was corrected to use an in-scope filename plus explicit name-validated
baseline controls. Later cleanup paths completed correctly.

## Follow-up source and boot audit

The Linux WCD938x driver assigns DMIC4–DMIC7 to SoundWire slave port 4, with
DMIC6 on channel bit 2. The live device tree contains:

```text
qcom,tx-port-mapping = <2 2 3 4>
```

The kernel binding defines this array as master TX port numbers in slave-port
index order. Thus slave port 4 is mapped to master port 4. Stock RP6 Android's
working route sets:

```text
DMIC6 ChMap = SWRM_TX3_CH3
```

That Android value is a vendor logical channel name, not proof that the Linux
SoundWire master-port value should be `3`. The Linux driver and binding use a
different physical-port model, and `<2 2 3 4>` is also used by upstream
WCD938x systems. Changing the fourth mapping value to `3` is therefore
unjustified and likely wrong. No override was built or applied.

The codec controls expose an important numbering distinction. SoundWire port
controls are zero-based (`DMIC0 Switch` through `DMIC7 Switch`), while the
DAPM ADC widgets and mixer gates are one-based (`DMIC1` through `DMIC8`). The
live RP6 exposes `DMIC8_MIXER Switch`, but the earlier helper backed up and
tested only mixers 6 and 7. This established a safe remaining mixer test, not
that mixer 8 was necessarily the answer.

## Follow-up mixer matrix

With renewed owner approval, nine six-second direct-ALSA variants were tested:

- DMIC6 port with mixer 6+7, 6 only, 7 only, 8 only, 6+8, 7+8, or 6+7+8;
- DMIC6+DMIC7 ports with mixers 7+8 or 6+7+8.

Every capture was 1,152,000 bytes / 576,000 samples and reproduced the same
signature: peak 3549, RMS 145.23, and 27,550 or 27,551 non-zero samples, all in
the first second. Every later one-second bucket and the final-second check had
zero non-zero samples during the requested nearby-sound window. The result
rules out the untested DMIC8 gate and the plausible
zero-based/one-based translations as the missing mixer-only fix.

The pre-test device-side helper and diagnostics are backed up at:

```text
~/retroid-pocket-backups/rp6-mic-matrix-CpgqrZzl/
```

All volatile samples were deleted. The explicit baseline, including
`DMIC8_MIXER Switch = off`, was restored; PipeWire, PipeWire-Pulse, and
WirePlumber are active; and the managed microphone source remains absent.

The boot audit nevertheless established the cost of a later DTB experiment.
The active BLS entry selects a DTB directory with `fdtdir`; the boot and
installed RP6 DTB copies match. `/boot` is mounted read-only, no live Device
Tree overlay interface is available, and modifying a boot entry or DTB would
require administrator access and a remount. GRUB's installed tooling supports
one-shot selection in principle, but the protected effective GRUB
configuration and environment could not be verified without prompting for the
administrator password. Holding Volume Down can reach ABL and select Android,
so the internal Android installation should remain unaffected, but it is not a
verified per-entry Armada fallback. A bad DTB could therefore leave the SD
installation unbootable until repaired externally.

Primary references:

- [Linux WCD938x SoundWire binding](https://github.com/torvalds/linux/blob/master/Documentation/devicetree/bindings/sound/qcom%2Cwcd938x-sdw.yaml)
- [Linux WCD938x SoundWire channel table](https://github.com/torvalds/linux/blob/master/sound/soc/codecs/wcd938x-sdw.c)
- [Linux WCD938x port-control implementation](https://github.com/torvalds/linux/blob/master/sound/soc/codecs/wcd938x.c)
- [Armada AYN common device tree](https://github.com/armada-os/armada/blob/main/packages/kernel/dts/qcs8550-ayn-common.dtsi)
- [Armada Pocket 6 device tree](https://github.com/armada-os/armada/blob/main/packages/kernel/dts/qcs8550-retroidpocket-rp6.dts)
- [Armada microphone-routing PR #432](https://github.com/armada-os/armada/pull/432)
- [Armada SD-card and ABL boot instructions](https://github.com/armada-os/armadaos.dev/blob/main/docs/getting-started/flashing-to-an-sd-card.md)

## DAPM snapshot and next decision

On 2026-10-16 the owner authorized the read-only collector through Armada's
graphical administrator prompt. It recorded no audio and changed no controls.
All 460 requested ASoC/DAPM and ALSA text files were readable; the snapshot is
149,369 bytes and contains no read failures.

The graph contains WCD938x `DMIC6`, `DMIC7`, and `DMIC8` widgets and the TX
macro's `TX SWR_INPUT10`, `TX SMIC MUX0`, and `TX DEC0 MUX` widgets. It also
shows the static backend from `TX_AIF1 Capture` through
`TX_CODEC_DMA_TX_3 Capture` to `MultiMedia3 Capture`. The PCM and backend graph
therefore exist rather than being absent wholesale. The snapshot was taken at
the restored baseline, so all conditional microphone routes were inactive.

The Windows-safe local diagnostic archive is ignored under `captures/` and was
scanned for common secret and identifier patterns before use. Its SHA-256 is
`3d8687dfd035a450dd903c30932486664984b4784875eb740acb609164ec0bbe`.
The original user-owned snapshot remains on Armada under
`~/retroid-pocket-backups/rp6-dapm-20261016-005904+0300/`.

Both the DTB-port theory and the remaining mixer-only translations are ruled
out. The concise report was submitted on 2026-10-16 as
[Armada issue #738](https://github.com/armada-os/armada/issues/738); the local
submitted text remains in `rp6-microphone-armada-issue-draft.md`. Maintainer
guidance should precede any kernel, firmware, sound-card graph, or boot-artifact
experiment.

Do not install or persist the mixer-only PipeWire prototype as a workaround.
