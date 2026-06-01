# Simulation Config Exporter

An Anki add-on that exports the simulation config for a preset or custom search.

It calls Anki's internal `get_optimal_retention_parameters()` backend method and
formats the response as JSON. It also includes the selected preset's active FSRS
parameters and desired retention under a top-level `preset` object.

The simulation fields include 3x4 reshaping for:

- `learning_step_transitions`
- `relearning_step_transitions`
- `state_rating_costs`

## Install

1. Run `./package.sh . dist` to build `dist/simulation-config-exporter.ankiaddon`.
2. In Anki, open **Tools > Add-ons > Install from file...**.
3. Select the `.ankiaddon` file and restart Anki.

## Usage

1. Open **Tools > Export Simulation Config**.
2. Pick a preset to generate the search, or directly type an Anki search such as:

   ```text
   preset:"Japanese" -is:suspended
   ```

3. Click **Export**.
4. Copy the JSON from the output box, or click **Copy JSON**.

Changing the preset or suspended checkbox rewrites the **Search** field. You can
still edit the search manually before exporting; the exported data always comes
from the current text in that field.

When the search contains a positive `preset:"..."` term, that preset is used for
the exported FSRS parameters. Otherwise, the selected preset dropdown is used.

## Requirements

This add-on expects an Anki version with:

- `preset:"..."` search support
- `mw.col._backend.get_optimal_retention_parameters()`

Anki 23.10+ should satisfy the search requirement.

## License

AGPL-3.0-or-later
