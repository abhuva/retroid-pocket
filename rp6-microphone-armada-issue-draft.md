# Submitted Armada issue

Submitted on 2026-10-16 as
[Armada issue #738](https://github.com/armada-os/armada/issues/738). This file
retains the submitted text for the local project record.

## Title

Retroid Pocket 6 built-in microphone is not available

## Hardware Device

Retroid Pocket 6

## OS Version

`20260915.feca679`

## Description

Armada does not expose the Retroid Pocket 6 built-in microphone as a PipeWire
source. ALSA lists `MultiMedia3 Capture` at `hw:0,2`, but the active
`AYN/Odin2` UCM profile has no internal-microphone device.

Opening the ALSA capture PCM after manually selecting the apparent Pocket 6
microphone route does not produce sustained input. Each test returns the same
short startup transient followed by zero samples.

Tested on Fedora 44 with kernel `7.2.3`, PipeWire `1.6.8`, WirePlumber `0.5.14`,
and ALSA `1.2.16.1`.

## Steps to reproduce

1. Boot Armada on a Retroid Pocket 6.
2. Run `arecord -l`; `MultiMedia3 Capture` is listed as card 0, device 2.
3. Run `wpctl status`; no built-in microphone source is listed.

## Expected behavior

The built-in microphone is available as a PipeWire input source and provides continuous audio samples.

## Actual behavior

No built-in microphone source is available. Manually routed ALSA capture produces only a startup transient and then silence.

## Additional comments

Stock Android uses its `handset-mic` route for the normal built-in microphone.
The relevant controls identify `SWR_MIC10`, DMIC6 channel
`SWRM_TX3_CH3`, and the DMIC6/DMIC7 mixer gates.

A read-only ASoC/DAPM snapshot confirms that Armada has the
WCD938x DMIC6/7/8 widgets and the static capture backend from `TX_AIF1` through
`TX_CODEC_DMA_TX_3` to `MultiMedia3 Capture`. This does not appear to be a
completely missing PCM or backend graph.

Could you advise what RP6-specific route or trace would be most useful to test
next?

<details>
<summary>Manual routing tests already tried</summary>

The Linux controls were set to `SWR_MIC10`, `SWR_MIC`, and DEC0. Nine plausible
combinations of the zero-based DMIC6/DMIC7 SoundWire port switches and the
one-based DMIC6/DMIC7/DMIC8 DAPM mixer gates were tested.

Every six-second direct-ALSA test contained 27,550 or 27,551 non-zero samples
in the first second and only zeros in every later second. Longer direct-ALSA,
PipeWire, and Firefox tests showed the same result.

The Odin 2 route from PR #432 (`SWR_MIC7` / DMIC3) did not work on the Pocket 6
and produced direct-ALSA `EIO`.

The live device tree contains `qcom,tx-port-mapping = <2 2 3 4>`. The Android
name `SWRM_TX3_CH3` does not use the same numbering model as the Linux master
port map, so no device-tree change was made on that basis.

</details>

The full ASoC/DAPM text snapshot is available if it would help with diagnosis.

Relevant reference: https://github.com/armada-os/armada/pull/432

## Confirmations before submitting

- [x] I have read the project's README and documentation.
- [x] I searched existing issues and did not find an RP6 built-in-microphone duplicate.
- [x] I reproduced this on the Armada version noted above.
