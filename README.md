# longctx-bench-ja

Scripts and raw results for measuring how much small LLMs lose accuracy on long Japanese inputs, run locally with Ollama. Documents are synthetic Japanese meeting minutes; the benchmark varies input length, answer position and task type.

The results are written up (in Japanese) at [小さいLLMは長い入力にどのくらい弱い？](https://cyfr.dev/blog/small-llm-long-context-accuracy).

## What it measures

| Axis | Values |
| --- | --- |
| Input length | 2K, 8K, 30K tokens (counted with the Qwen3.5 tokenizer) |
| Answer position | 10%, 50%, 90% of the document |
| Task | `literal`, `paraphrase`, `multihop` |

- `literal`: the question reuses the wording of the answer sentence. Document: 「第3倉庫の入館暗証番号は4817に変更された。」 Question: 「第3倉庫の入館暗証番号は何番に変更されましたか？」
- `paraphrase`: the question uses different words from the answer sentence. Document: 「真壁さんは先週末、槍ヶ岳の頂上に立ってきたそうだ。」 ("Makabe stood on the summit of Yarigatake last weekend.") Question: 「週末に山登りをした社員は誰ですか？」 ("Which employee went mountain climbing on the weekend?")
- `multihop`: the answer needs two facts placed at different depths. 「納涼会の幹事は朝比奈さんに決まった。」 ("Asahina will organize the summer party.") and 「朝比奈さんの席は9階の窓際にある。」 ("Asahina's desk is by the window on the 9th floor.") Question: 「納涼会の幹事の席は何階にありますか？」 ("On which floor is the summer party organizer's desk?")

The filler text contains distractor sentences with the same shape as the answers (other departments' extension numbers, other storerooms' door codes, other employees' personal news) so that the answer sentences do not stand out. Each document holds three answers (three fact pairs for `multihop`), and the questions are asked one at a time. From the second question on, Ollama's prompt cache skips the prefill of the shared document.

All names of people, companies and projects are fictional.

## Usage

Requires Python 3.12+ and Ollama. No third-party packages.

```sh
ollama pull qwen3.5:4b-q4_K_M

# All conditions (3 lengths x 3 tasks x 20 documents x 3 questions = 540 questions)
python3 -I bench.py out.jsonl qwen3.5:4b-q4_K_M --docs 20

# multihop only, with thinking (5 documents per condition)
python3 -I bench.py out_think.jsonl qwen3.5:4b-q4_K_M --docs 5 --tasks multihop --think
```

- Re-running with the same output file skips questions already recorded.
- `num_ctx` is set explicitly per length (2K: 4096, 8K: 10240, 30K: 32768; `--think` adds 8192).
- Runs without thinking use temperature 0. Runs with thinking keep the model's recommended sampling (temperature 1, top_k 20, top_p 0.95, presence_penalty 1.5) and cap generation at 8192 tokens. With temperature 0, thinking sometimes repeated the same check until it hit the cap.
- Scoring: the reply is NFKC-normalized with whitespace removed, and counts as correct if it contains the expected answer string.

`python3 -I make_figures.py` writes the SVG figures to `figures/`.

## Results

`results/` holds every question we ran with five Qwen3.5 models.

| File | Contents | Rows |
| --- | --- | --- |
| `results.jsonl` | Without thinking. 5 models x 3 lengths x 3 tasks x 20 documents x 3 questions | 2,700 |
| `results_think.jsonl` | With thinking. 5 models x 3 lengths x `multihop` x 5 documents x 3 questions, including the full thinking text | 225 |

Each row records the question, expected answer, reply, correctness, prompt tokens, prefill time and wall time. Rows with thinking also record generated tokens, the stop reason (`length` means the cap was hit) and the full thinking text.

## Environment

| Item | Value |
| --- | --- |
| Machine | Apple M5, 32GB memory (MacBook) |
| OS | macOS 26.7.3 |
| Ollama | 0.40.22 (all models ran on the llama.cpp engine) |

| Model | Ollama tag | ID |
| --- | --- | --- |
| Qwen3.5 2B | `qwen3.5:2b-q4_K_M` | `1e2d21a4f03a` |
| Qwen3.5 4B | `qwen3.5:4b-q4_K_M` | `d8b0f5e9760c` |
| Qwen3.5 9B | `qwen3.5:9b-q4_K_M` | `56671c2ab938` |
| Qwen3.5 27B | `qwen3.5:27b-q4_K_M` | `64ae5b1d651f` |
| Qwen3.5 35B-A3B (MoE) | `qwen3.5:35b-a3b-q4_K_M` | `72aac7c28be8` |

Accuracy should be nearly the same on other machines with the same model, quantization and settings, although a different GPU or compute library can flip answers on borderline questions. Timings are meaningful only for this environment.

## License

MIT
