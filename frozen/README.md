# Frozen models

These files are the models of the [second study](../docs/second_study.md), fitted on 2016–2019 and 2021–2024 and stored before their test. Settings were chosen on 2024, the last year before the test years of the first study.

They will be used once, on the ten weeks from 27 July to 28 September 2026, when Google publishes the flood records for those weeks. The years 2025 and 2026 were not used to fit or choose anything here.

| File | What it is |
|---|---|
| `settings.json` | Settings, input names, district order, normal rain per district |
| `lightgbm_*.txt`, `lightgbm_upstream_*.txt` | Five LightGBM models each |
| `network_*.npz`, `network_no_map_*.npz` | Weights of five flood networks each |
| `scale.npz` | Average and spread of the network's inputs in the fitting years |

The settings chosen on 2024 give the stored flood network its small size, 5,238 numbers. In the four scored years of the study it had about 19,000, as the version without the map has here.

[`src/sailabdesk/frozen.py`](../src/sailabdesk/frozen.py) reads them. Made with `scripts/second_study.py freeze`.
