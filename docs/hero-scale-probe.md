# Nano and candidate Micro CPU probe

The December 17 Mac arm64 probe used a deliberately short 10-second CPU
budget per candidate. The three isolated processes used the same approved
frozen balanced-v2 tokenizer, 64 training windows, 16 validation windows,
32-token context, seed and optimizer policy. Models started from seeded
initializations. The stop check runs between completed optimizer steps.

| Candidate | Parameters | CPU seconds | Steps | Tokens per CPU second | Peak process RSS | Validation loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Nano | 240,355 | 10.04 | 25 | 70.98 | 138.4 MiB | 6.976 → 4.627 |
| Micro wide | 449,763 | 10.46 | 14 | 38.44 | 145.8 MiB | 6.990 → 5.025 |
| Micro deep | 303,843 | 10.39 | 19 | 54.11 | 153.0 MiB | 6.890 → 4.894 |

Nano processed the most tokens and scored lowest on this short validation
sample. A longer multi-seed comparison would be needed to select a larger
recipe. Peak RSS includes the entire benchmark process.

Run the same probe with the training extra on macOS or Linux:

```sh
hypnosis benchmark-hero-scale FROZEN_CORPUS TOKENIZER_ARTIFACT --seconds 10
```
