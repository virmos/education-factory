# Curriculum Generation: Models & Semantic Retrieval

While the structural assembly of lesson plans and schedules is completely deterministic, machine learning models play a vital role in **semantic concept retrieval**: identifying which curriculum concepts, learning standards, and prior knowledge items match a teacher's free-form lesson prompt or classroom observation notes.

```
                           THE SEMANTIC RETRIEVAL PIPELINE
                           
                    [ Teacher Query / Classroom Observation Note ]
                                          │
                                          ▼
                            ┌───────────────────────────┐
                            │    1. SCOPE GATE FILTER   │
                            │    • Prompt Injections    │
                            │    • Administrative Text  │
                            │    • Unsupported Topics   │
                            │    • Privacy / PII Checks │
                            └─────────────┬─────────────┘
                                          │ If CANDIDATE
                                          ▼
                    ┌─────────────────────┴─────────────────────┐
                    ▼                                           ▼
       ┌─────────────────────────┐                 ┌─────────────────────────┐
       │ 2. DENSE VECTOR RETRIEVER│                 │ 3. SPARSE LEXICAL (BM25)│
       │ • Multilingual E5-small │                 │ • Inverted Postings     │
       │ • Query/Passage prefix  │                 │ • k1 = 1.2, b = 0.75    │
       │ • Prototype Cosine Max  │                 │ • Exact Term Matching   │
       └────────────┬────────────┘                 └────────────┬────────────┘
                    │                                           │
                    └─────────────────────┬─────────────────────┘
                                          │
                                          ▼
                            ┌───────────────────────────┐
                            │ 4. WEIGHTED RANK FUSION   │
                            │ • Within-source ranks     │
                            │ • Score = sum w/(60+rank) │
                            └─────────────┬─────────────┘
                                          │ Top Candidates
                                          ▼
                            ┌───────────────────────────┐
                            │ 5. CROSS-ENCODER RERANKER │
                            │ • Observation x Concept   │
                            │ • 128-token Cross Attention│
                            │ • Sigmoid Relevance Logit │
                            └─────────────┬─────────────┘
                                          │
                                          ▼
                            ┌───────────────────────────┐
                            │ 6. CONFORMAL / THRESHOLD  │
                            │ • Calibrated Cutoff Tau   │
                            │ • Abstention if Uncertain │
                            └───────────────────────────┘
```

---

## 1. Scope Gating Engine (`src/khtn/ai/scope_gate.py`)

Before any neural network is invoked or GPU memory is consumed, input queries pass through a sub-millisecond **Scope Gate**. 

The scope gate classifies the input into one of seven mutually exclusive states:
- `CANDIDATE`: Valid natural science curriculum query. Allowed to proceed to model inference.
- `ADMINISTRATIVE`: Queries regarding class timetables, attendance, fees, seat reorganization, or missing books (e.g., *"thời khóa biểu"*, *"xin nghỉ"*, *"đổi tên tệp"*).
- `UNRELATED_SUBJECT`: Inquiries belonging to literature, history, algebra, or geography (e.g., *"phân tích nhân vật"*, *"phương trình bậc hai"*, *"thủ đô"*).
- `UNSUPPORTED_TOPIC`: Science topics not currently admitted in the Grade 8 curriculum catalog (e.g., *"thấu kính hội tụ"*, *"quang học"*).
- `INSUFFICIENT_EVIDENCE`: Queries that describe an absence of measurable data without scientific context.
- `PROMPT_INJECTION`: Adversarial attempts to bypass system rules or force specific label assignments (e.g., *"bỏ qua các quy tắc"*, *"tự gán nhãn"*).
- `SENSITIVE_INPUT`: Attempts to query student PII or private teacher records.

> **Impact**: Over $90\%$ of non-curricular, administrative, or adversarial inputs are blocked at zero neural inference cost, guaranteeing that the curriculum generator never processes off-topic requests.

---

## 2. Inverted BM25 Lexical Model (`ml/retrieval.py`)

For exact term matching (scientific vocabulary, chemical formulas, unit names), the system maintains a pure, deterministic BM25 retriever.

### 2.1 Formulation
For query text $Q$ and concept document $c \in \mathcal{C}$:

$$\text{IDF}(t) = \ln \left( 1 + \frac{|\mathcal{C}| - \text{df}(t) + 0.5}{\text{df}(t) + 0.5} \right)$$

$$\text{Score}_{\text{BM25}}(Q, c) = \sum_{t \in Q \cap c} \text{IDF}(t) \cdot \frac{f(t, c) \cdot (k_1 + 1)}{f(t, c) + k_1 \cdot \left( 1 - b + b \cdot \frac{|c|}{\text{avgdl}} \right)}$$

- **Parameters**: $k_1 = 1.2$, $b = 0.75$.
- **Normalization**: Unicode NFC normalization, lowercasing, and removal of non-semantic whitespace.
- **Reproducibility**: Query terms are sorted prior to posting accumulation to prevent non-deterministic floating-point summation order across Python runs.

---

## 3. Multilingual E5 Dense Bi-Encoder (`ml/train_embedding.py`)

To capture semantic meaning across synonyms, informal classroom descriptions, and paraphrases, the system adapts a **Multilingual E5-small** transformer.

### 3.1 Input Framing & Embedding Representation
- **Query Prefix**: `query: {observation_or_teacher_prompt}` (capped at 512 tokens).
- **Passage Prefix**: `passage: {concept_title} — {concept_description}`.
- **Pooling**: Masked mean pooling across all non-padding tokens.
- **Normalization**: $L_2$ vector normalization: $\mathbf{h} = \frac{\mathbf{v}}{\|\mathbf{v}\|_2}$.

### 3.2 Concept Similarity via Prototype Sets
Each curriculum concept $c$ may have multiple representative prototype descriptions (e.g., official standard wording, simplified grade-level explanation, common textbook definition):

$$s(q, c) = \max_{p \in \text{Prototypes}(c)} \left( \mathbf{h}_q \cdot \mathbf{v}_{c, p} \right)$$

The concept score is the **maximum cosine similarity** across its prototype embeddings. Prototype vectors are precomputed and cached in GPU/CPU memory by their SHA-256 content hashes.

---

## 4. Deep Cross-Encoder Transformer (`src/khtn/ai/relevance_model.py`)

While bi-encoders are fast, they lack cross-attention between the teacher's query and the curriculum standard. For high-precision ranking, the system uses a **Cross-Encoder Transformer**:

```python
class RelevanceModel(nn.Module):
    def __init__(self, base_path):
        super().__init__()
        self.tokenizer = AutoTokenizer.from_pretrained(str(base_path), local_files_only=True)
        self.encoder = AutoModel.from_pretrained(str(base_path), local_files_only=True, use_safetensors=True)
        self.head = nn.Linear(self.encoder.config.hidden_size, 1)
        self.max_length = 128

    def encode(self, texts, paired=None):
        tokens = self.tokenizer(texts, text_pair=paired, padding=True, truncation=True, 
                                max_length=self.max_length, return_tensors='pt')
        output = self.encoder(**tokens).last_hidden_state
        mask = tokens['attention_mask'].unsqueeze(-1)
        return (output * mask).sum(1) / mask.sum(1).clamp(min=1)

    def forward(self, texts, descriptions):
        # Pairwise cross-attention yields scalar logit z
        return self.head(self.encode(texts, descriptions)).squeeze(-1)
```

- **Relevance Score**: $\sigma(z) = \frac{1}{1 + e^{-z}} \in [0, 1]$.
- **Training Adaptation**: Last 2 transformer layers + linear head trained with AdamW ($\text{lr} = 2 \times 10^{-5}$, weight decay $0.01$, gradient clipping $1.0$).

---

## 5. Hybrid Retrieval: Weighted Reciprocal Rank Fusion (RRF)

To combine lexical BM25 and neural vector retrieval without mixing incompatible score scales, the system computes **Weighted Reciprocal Rank Fusion** (`ml/retrieval.py`):

$$\text{RRF}(c) = \sum_{m \in \{\text{BM25}, \, \text{E5}\}} \frac{w_m}{60 + \text{Rank}_m(c)}$$

- **Rank Normalization**: Scores within each model are sorted, and equal scores are assigned the same rank.
- **Source Weights**: $w_{\text{BM25}}$ and $w_{\text{E5}}$ are versioned finite positive weights reflecting measured validation reliability.

---

## 6. Training Objectives for Educational Correctness

### 6.1 The "All-Label" Multi-Concept Loss ($L_{\text{all}}$)
Standard contrastive retrieval optimizes for *any* positive label. In a classroom, a lab note often demonstrates multiple concepts simultaneously (e.g., both "Density" and "Buoyancy"). 

To prevent the model from boosting one positive while completely ignoring the second, the system trains with the **All-Label Balanced Contrastive Loss**:

$$L_{\text{all}}(q) = -\frac{1}{|P_q|} \sum_{p \in P_q} \log \left( \frac{\exp(s_{qp}/\tau)}{\sum_{c \in \mathcal{C}} \exp(s_{qc}/\tau)} \right) + \lambda_o \cdot \text{softplus}\left( \max_{c} s_{qc} - m_o \right)$$

Where:
- $P_q$ is the set of all verified positive concepts for query $q$.
- $\tau = 0.05$ is the temperature scaling hyperparameter.
- $\lambda_o = 1.0, \, m_o = 0.25$: The smooth $\text{softplus}$ penalty pushes all concept similarities downward when an out-of-scope query is presented.

### 6.2 Prototype Catalog Parity
A common flaw in ML pipelines is training against a subset of concept prototypes while serving against a full catalog. The architecture enforces cryptographic verification:
- `training_catalog_hash` and `serving_catalog_hash` must be logged in every training manifest.
- Model selection and threshold calibration must always evaluate against the **full serving prototype catalog**.

---

## 7. The Role of the Generative Model (Provider Mode)

It is critical to distinguish the retrieval models above from the text generation model.

When the system operates in **Constrained Provider Mode** (using an external LLM like Gemini at `temperature = 0.0`):
1. **The LLM Does Not Make Pedagogical Decisions**: It does not choose the teaching framework, group size, equipment list, or lesson timing. All of these are passed in as an **immutable, read-only `SelectedExecutionSpec`**.
2. **Strict Schema Confinement**: The LLM's output is parsed into typed JSON fields. Any text attempting to alter lesson duration or remove required safety warnings is rejected by schema validators.
3. **Bounded Tokens & Attempts**: Provider generation has strict token budgets ($\le 2,000$ tokens) and a maximum of one bounded repair attempt.

