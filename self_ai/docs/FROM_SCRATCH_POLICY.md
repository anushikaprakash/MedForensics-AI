# From-Scratch Compliance Policy

## Definition of “From Scratch”

For MFAI-Core, from scratch means the architecture, feature representation, labels, and synthetic dataset are defined and created by us; trainable weights begin randomly; and forward propagation, loss calculation, backpropagation, gradient updates, training, and evaluation are implemented and performed by us. Saved model artifacts must contain only parameters produced by our training, and inference must execute locally.

## Allowed

- Python standard library for files, structured formats, hashing, timestamps, metadata, seeds, testing, and configuration.
- NumPy only for arrays, matrix multiplication, vector operations, numerical calculations, and random numerical initialization—not as a substitute for our learning algorithm.
- Optional Pandas only for loading, inspecting, tabulating, and analyzing datasets.
- Matplotlib only for training graphs, curves, and confusion-matrix visualization.
- pytest for tests.
- Flask only for eventual, separately authorized integration.

No dependency will be added merely because it is listed as allowed; every dependency requires a later justified decision.

## Forbidden pretrained models, frameworks, and services

MFAI-Core must not use, install, download, wrap, fine-tune, or call any of the following:

- OpenAI models, OpenAI API, ChatGPT, or GPT models
- Gemini or Claude
- Llama, Mistral, BERT, RoBERTa, or T5
- Hugging Face pretrained models
- `transformers` or `sentence-transformers`
- pretrained embeddings or pretrained tokenizers
- TensorFlow Hub or Torch Hub
- pretrained TensorFlow, Keras, or PyTorch models
- spaCy pretrained pipelines
- AutoML
- downloaded trained classifiers or neural-network weights
- transfer learning or pretrained feature extractors
- remote inference services, cloud AI inference, or external LLM-generated runtime embeddings

If a dependency may contain pretrained intelligence, work must stop until it is reviewed and explicitly found compliant.

## Prohibited final implementation shortcuts

The final AI must not use scikit-learn classifiers or neural networks, TensorFlow model APIs, Keras model templates, PyTorch neural-network modules, or AutoML frameworks. Core neural-network mathematics must be our own implementation.

## Compliance evidence

Each future phase must log dependencies, data provenance, source revision, training inputs, seed, generated artifacts, and their SHA-256 hashes. Tests and review must reject pretrained weights, external inference calls, and unapproved AI dependencies within `self_ai`.
