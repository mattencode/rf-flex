# RF-FLEX

RF-FLEX is [RadioFoundry](https://github.com/radiofoundry/radiofoundry) for the Baofeng DM-1701, with FLEX paging
receive (P2000, 169.650 MHz).

This is not an official RadioFoundry release. RF-FLEX is based on RadioFoundry (MIT license).

## What RF-FLEX does

- A DMR channel on 169.650 MHz is the pager channel. The radio receives FLEX messages there.
- **Tools > Pager** shows the last 12 messages: the text only, no capcodes.
- A new message shows the "Pager" banner.
- The radio does not transmit on the pager channel.

## How the firmware is made

Every day GitHub Actions checks RadioFoundry's `main`. When it has a new commit:

1. `patches/apply.sh` applies the patches in `patches/` and adds FLEX to the FEATURES list.
2. The FLEX tests run on the host (the decoder and the radio core with FLEX).
3. The firmware for the DM-1701 is built.
4. The firmware and the RF-FLEX CPS site come out as a release, with the RadioFoundry commit in the name.

5. Only the newest 10 releases stay. The build removes the older ones and their tags.

When a patch no longer applies, the build opens an issue. The previous release then stays the newest.
When the firmware uses more than 99 % of the flash, the build opens an issue "Flash nearly full". When the firmware
does not fit, the issue of the failed build says so.

## Install

Use RF-FLEX CPS (`app/`, see [app/README.md](app/README.md)). It gets the newest release, installs the firmware and
writes your codeplug.

You can also use the installer on radiofoundry.org: select "Use my own firmware build" and the `.bin` file of a
release.

The firmware does not contain the AMBE codec. When your radio already runs RadioFoundry, the codec stays on the radio.

## License

MIT, see `LICENSE`. The RadioFoundry code is copyright The RadioFoundry Authors. Each release has a licenses file with
`LICENSE`, `AUTHORS`, `CONTRIBUTORS` and the licenses of the third-party parts.
