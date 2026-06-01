# Simulation Config Exporter - Configuration

This add-on exports Anki's simulation config returned by
`get_optimal_retention_parameters()` as formatted JSON, together with the
selected preset's active FSRS parameters.

## Config Location

Edit the JSON config in Anki:

- **Tools > Add-ons > Simulation Config Exporter > Config**

Or edit the file directly:

- `addons21/simulation_config_exporter/config.json`

## Config Options

### `default_preset`
Type: `string`

The preset selected when the export dialog opens.

### `default_search`
Type: `string`

The search text selected when the export dialog opens. If this is empty, the
dialog generates a search from `default_preset` and `exclude_suspended`.

Example:

```json
"default_search": "preset:\"Japanese\" -is:suspended"
```

### `exclude_suspended`
Type: `boolean`

Whether generated preset searches should append `-is:suspended`.

## Example Config

```json
{
  "default_preset": "Japanese",
  "default_search": "preset:\"Japanese\" -is:suspended",
  "exclude_suspended": true
}
```
