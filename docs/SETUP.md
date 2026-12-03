# Payload setup notes

These notes flag payloads that may require additional configuration. They are not a replacement for upstream documentation. Check the linked project's current release instructions, supported firmware, hardware and game before executing an ELF.

## PS5 MVFG

Upstream: https://github.com/Swordpdf/ps5-mvfg

1. Identify your console model **before selecting an ELF**. Entries labeled **Base PS5** are for the standard PS5; entries labeled **PS5 Pro** must not be treated as interchangeable.
2. Check the upstream release notes for your chosen version and the game-specific XML configuration/patch requirements. Do not assume one XML works for every game.
3. If the payload crashes at launch after changing a fix, remove or revert the conflicting game-specific configuration before retrying. Do not enable multiple overlapping fixes blindly.
4. **FWProbe** is a firmware-probing utility, not the frame-generation launcher.
5. Keep a backup of working settings. Test one change at a time.

## LPZ Framegen

Upstream: https://github.com/Lilpez/LPZ-Framegen

1. Check release notes for firmware, game support and any external file/patch requirements.
2. Review conflicts with other frame-generation payloads and game-specific patches; do not assume multiple frame-generation solutions can be enabled together.
3. Verify results in-game rather than relying only on an overlay's FPS figure.

## Kraken Mount

Upstream: https://github.com/quer3q/kraken-mount

1. Confirm the input game's/container's format is supported by the version you installed.
2. Read upstream release instructions for any required folder layout, storage and mount workflow.
3. Keep the source data intact until mounting and loading are verified.

## Alembic Engine

Upstream: https://github.com/fthdgn-gh/Alembic

1. Confirm the current release supports the input format and intended workflow.
2. Check upstream requirements for file placement, storage and any companion utilities.
3. Preserve a backup before converting or changing game data.

## Other payloads

Other entries may also have firmware-specific prerequisites. Follow each payload's `source` link in `payloads.json`. A missing SETUP label does **not** guarantee one-click compatibility.

## Catalog compatibility

The catalog uses the existing `description` property; no new required JSON fields were introduced. Whether the PLDMGR displays long descriptions and clickable URLs depends on the PLDMGR version.
