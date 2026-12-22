# ML 平台闭环审查（部署 / 训练 / 微调 / 推理）

> 2026-12-21。审查对象：`L4-domain/ai-ml/` 十支模块 + `tests/cases/ml_*.bs` / `gguf.bs` / `bpe.bs` / `nn.bs` / `qwen.bs`。
> 结论先说：**这不是一个完整的大模型闭环实验平台**，而是「CPU 上的教学级 ML 骨架 +
> 自研模型容器」。它能训练一个小线性模型、存取自己的模型格式、做进程内推理；
> 它**不能**加载任何外部大模型权重，也没有 tokenizer / attention / 服务化。

## 一、现有模块（17 支 / 13,403 行，2026-12-21 实测）

| 模块 | 能力（实测读代码） | 缺口 |
|---|---|---|
| `hub_tensor.bs` | 任意阶稠密张量、行主序、I32/F32、索引/填充/拷贝/序列化 | 只有 I32/F32；无 strided/broadcast 视图 |
| `hub_tensor_ops.bs` | 逐元素加减乘、归约、matmul、转置、relu/sigmoid/tanh/softmax、linear、MSE/交叉熵、**2D 卷积与最大池化** | 无独立 attention/embedding 算子（在 qwen/autograd 里） |
| `hub_sparse_tensor.bs` | COO/CSR、**N 维 COO**、稠密互转、COO→CSR/**CSR→COO**、**转置**、**原地缩放**、稀疏×稠密矩阵乘 | CSR 仍限二维 |
| `hub_ml_model.bs` | 命名参数（稠密/稀疏）、元数据、可训练标记、BML1 自定义格式保存/加载 | 只认自己的格式；无 GGUF/safetensors/ONNX |
| `hub_ml_train.bs` | SGD/**动量 SGD**/Adam、手写梯度（linear/relu/MSE/softmax-CE）、epoch 循环、冻结/解冻、损失记录、**早停**、**梯度裁剪**、**学习率调度**、**LoRA 低秩适配**（前向/反向） | 无量化微调 |
| `hub_autograd.bs`（新） | 反向模式自动微分：加/乘/标量缩放/矩阵乘/ReLU/**SiLU**/**2D 卷积**/**最大池化**/**dropout**/**sum**/MSE/**softmax-CE**/**RMSNorm**/**LayerNorm**/**softmax**/**embedding**/**转置**/**因果 mask**/**块对角批 mask**/**RoPE**/**列切片**/**列拼接**，梯度累积与清零；`ml_transformer` 用它搭**多头注意力 + SwiGLU + 批**的块并训练 | 算子集小、无广播、无 3D 批算子 |
| `hub_ml_data.bs`（新） | CSV 解析/加载、训练-验证切分、确定性打乱、mini-batch；MAE 与分类准确率 | 无引号/字段内逗号，无数值指数 |
| `hub_ml_serve.bs`（新） | 最小 HTTP 推理端点：请求读取、JSON→IR 拼 ChatML 历史、`max_tokens`/采样参数、chat.completion 与 SSE 响应、回环真套接字门禁 | 单线程、无 TLS |
| `hub_ml_safetensors.bs`（新） | safetensors 读写（F32/F16/BF16/U8/I8/I32/U32 → HubMlModel；写侧 F32/I32） | 无 ONNX |
| `hub_ml_convert.bs`（新） | GGUF ↔ HubMlModel 互转（张量逐个反量化为 F32；写回只收 F32） | 不搬元数据 |
| `hub_ml_onnx.bs`（新） | ONNX initializer 导入（最小 protobuf 解析）：F32/F16/BF16/F64、I32/I64/U8/I8/Bool | 无 ONNX 运行时 |
| `hub_jinja.bs`（新） | Jinja 模板子集解释器：if/for/set、属性/下标、比较、and/or/not、拼接、tojson、is defined、空白控制 | 非完整 Jinja（无 macro/include/filter 扩展） |
| `hub_ml_runtime.bs` | 进程内推理上下文、部署路径加载、linear/MLP/批量调用、稀疏模型识别 | 无 tokenizer、无 KV cache、无采样、无服务端 |
| `hub_gguf.bs`（新） | GGUF 头部/元数据/张量表/tokenizer 词表与 merges、**标量与字符串元数据值**（`gguf_meta_i64/f32/str`）、张量定位与 F32/F16/Q8_0/Q4_0/Q4_1/Q5_0/Q5_1/Q2_K/Q3_K/**Q4_K/Q5_K/Q6_K** 反量化（含融合点积 `row_dot`）、**有预算的权重缓存**、**GGUF 写入器**（builder → 文件） | 写侧只支持 U32/F32/字符串/字符串数组元数据 |
| `hub_bpe.bs`（新） | GPT-2 字节级 BPE：**全 256 字节映射**的编码 + `bpe_decode` 解码，与参考实现在真模型词表上逐条一致；`bpe_encode_ex` 识别 **CONTROL/USER_DEFINED 特殊 token**（最长匹配） | 无工具调用分支（完整 Jinja） |
| `hub_nn.bs`（新） | 点积、matvec、RMSNorm、**LayerNorm**、RoPE、SiLU、**GELU**、softmax（均与独立算式对表）；**xorshift32 随机数 + top-k/top-p 采样 + 重复惩罚/min-p** | 无卷积、无批量优化 |
| `hub_qwen.bs`（新） | Qwen2：**配置从 GGUF 元数据解析**（`qwen_cfg_from_gguf`）、单 token 前向 + KV cache、**批量 prefill**、GQA、SwiGLU、lm_head、argmax、**端到端生成 `qwen_generate`**、**评测 `qwen_eval`**、**ChatML 外壳**；**错误路径统一回收**、权重**按行反量化** | 无工具调用分支（完整 Jinja） |

## 二、按「闭环环节」判

| 环节 | 现状 | 证据 | 判 |
|---|---|---|---|
| **推理** | 小模型前向：linear / MLP / 批量矩阵乘 | `ml_dense_sparse` 覆盖推理调用 | 骨架，不可跑真实 LLM |
| **训练** | SGD/Adam + 手写梯度 + epoch | `ml_linear_fit` 拟合 y=2x+3 收敛到闭式解 | 骨架 |
| **微调** | 冻结/解冻参数 + 优化器 | `ml_dense_sparse` 判损失下降 | 无预训练权重可载 ⇒ 无从微调 |
| **部署** | BML1 保存/加载 + 进程内 infer ctx | 同上门禁 | 非服务化；无批调度/量化/加速 |
| **模型互通** | 无 | 全仓无 GGUF/safetensors/ONNX 解析 | **闭环的最大断点** |
| **数据/评测** | 无数据集加载、无评测指标管道 | — | 缺 |

## 三、本机能不能「下载一个最小模型测试」

实测（2026-12-21）：

- **HuggingFace 不可达**：`curl` 到 HF 解析地址超时（rc=28）。
- **ModelScope 网关可达**（本轮评测用过），但模型文件下载需要具体 URL，而且：
- **即便拿到最小 GGUF，本仓也跑不了**：没有 tokenizer、没有 attention/KV cache、没有 GGUF 解析。
  最多能做的是解析文件头。
- 本机内存 3.4 GB：0.5B 的 f16 权重约 1 GB，装得下；但「装得下」不等于「有代码能跑」。

⇒ 下载模型对今天的平台**没有可执行价值**。可执行的最小端到端证据仍是
`ml_linear_fit`（闭式解唯一真值）与 `ml_dense_sparse`（BML1 + SGD/Adam + 冻结/推理）。

### 补记（2026-12-21）：真下载并跑通了一个 0.5B 模型（外部参考实现）

- 从 ModelScope 下载 `qwen2.5-coder-0.5b-instruct-q8_0.gguf`：**675,710,848 字节**，与仓库清单一致。
- 新增 `tests/llm_eval/gguf_ref.py`（纯 numpy 的外部参考）：GGUF 解析、GPT-2 字节级 BPE、
  Qwen2 前向（24 层 / hidden 896 / 14 头 2 KV / RoPE 64 / vocab 151936）、贪心生成。
- 本机实测（3.4 GB 内存）：跑通并输出连贯代码续写，速度约 **3–4 秒/token**（逐层现反量化）。
- **结论要分两半**：「下载小模型并在本机推理」**可行**（走 ModelScope + 外部参考实现）；
  **本仓的 BS 平台仍不能推理这个模型**。2026-12-21 已补齐前半条链：`hub_gguf.bs`
  （GGUF 头部 / 元数据键 / 张量表 / tokenizer 词表与 merges / 张量数据与 F32·F16·Q8_0 反量化，
  夹具门禁 `tests/cases/gguf.bs`，真实 0.5B 模型上与独立 Python 解析器逐字段、逐值对表一致：
  词表 151936 条、merges 151387 条）、`hub_bpe.bs`（编码，真模型词表上与 Python 参考逐 token 相同）、
  `hub_nn.bs`（前向原语，数值对表）、`hub_qwen.bs`（Qwen2 层组合 + KV cache）。
- **2026-12-21 实测：BS 已经能跑这个 0.5B 模型的前向与贪心生成**。单 token 全链约 34 秒；
  与独立 Python 实现逐项相同（`banana` → argmax 144328 / logit 10.809；
  三步贪心生成 `144328, 198, 2` 完全一致）。这是纯 CPU、纯 BS、无外部 ML 库的读数。
- 仍缺：从 GGUF 元数据读结构参数（现由调用方给）、采样策略（只有贪心）、tokenizer 解码、
  前向的**自包含门禁**（现在靠真实模型探针，不在 tests 里）、K-quant 反量化、真权重的训练/微调。`gguf_ref.py` 的价值是给这些后续实现提供可对照的真值（token id 与输出文本），
  它不是产品路径，也不计入本仓的 ML 能力。

### 补记（2026-12-21 续）：上一条「仍缺」里的四项已收

- **元数据读结构参数**：`hub_gguf` 现在保留标量元数据值（`gguf_meta_i64/f32`），`hub_qwen` 的
  `qwen_cfg_from_gguf(g, out)` 直接读 `qwen2.*`；缺键/非法一律 -1。
- **采样策略**：`hub_nn` 加 xorshift32 随机数（`nn_rng_new/nn_rand_u32/nn_rand_f32`）与
  `nn_sample(logits, n, temp, top_k, top_p, rng)`；贪心路径不消耗随机数。读数 `tests/cases/nn.bs`
  与独立 Python 算式逐项相同（含 top-k=2 / top-p=0.5 的具体选择）。
- **tokenizer 解码**：`bpe_decode` 做 GPT-2 逆映射；编码面同时从 ASCII 扩到**全部 256 个字节**
  （GPT-2 的字节→码点映射，往返自检 256/256）。`tests/cases/bpe.bs` 钉住 é 的编码与解码、
  越界 id、缓冲不足。
- **前向的自包含门禁**：`tests/data/ai_ml/tiny_qwen.gguf`（2 层微型 Qwen2，F32，28 个张量）
  里面带着由 `gguf_ref.py`（独立 numpy 实现）算出的 `ref.logits`；`tests/cases/qwen.bs`
  用 `qwen_cfg_from_gguf` 读配置，再逐步前向、逐值对表（容差 1e-3）并核 argmax。
  不再依赖真实 0.5B 模型探针。
- **前向的实现质量**：`qwen_forward` 的错误路径改为统一回收（valgrind 下模块函数零泄漏），
  权重矩阵改为**按行反量化后立即点积**，不再为每个矩阵分配整块 F32 副本。
- **再快一步**：`gguf_tensor_row_dot` 把反量化与乘加融进同一个循环（不落中间 F32 行），
  Q4_0 也补进了反量化（此前只有字节数认识它）。真模型 0.5B 单 token 前向：探针总墙钟
  **33.9s → 24.0s**（约 1.45×），argmax/top logit 读数不变（82334 / 11.748）。

仍缺：chat template、权重缓存，
以及数量级更大的真权重训练/微调（通用 autograd、LoRA）。

### 补记（2026-12-21 再续）：特殊 token 与端到端生成

- `gguf` 现在保留 `tokenizer.ggml.token_type`（`gguf_token_type`）。`hub_bpe` 的
  `bpe_encode_ex(..., parse_special)` 对 CONTROL/USER_DEFINED token 做**最长字面匹配**，
  特殊 token 之间的普通文本仍走原 BPE；`bpe_encode` 保持旧行为（不解析特殊 token）。
  真模型读数：`<|im_start|>` 是 CONTROL、id 151644，解析后 `"<|im_start|>hi"` → `[151644, 6023]`，
  不解析则是 8 个普通 token。
- `hub_qwen` 新增 `qwen_generate`（prompt 建 KV cache → 采样 → 回填，循环）。自包含门禁里
  贪心生成 `[3] → [3,1,1,1]` 与独立 numpy 参考完全一致（最后一步 top1/top2 差 0.18，不怕浮点抖动）。

### 补记（2026-12-21 再再续）：K-quant 反量化已收

- 阻碍原来是**没有权威参考**（本机无 ggml 源码、外网取不回源码）。解法：PyPI 镜像可达，
  下载官方 `gguf` 包（llama.cpp 的 gguf-py），以 `gguf.quants.dequantize` 当独立裁判。
- `hub_gguf` 现在认识 Q4_K（144B/256）、Q5_K（176B/256）、Q6_K（210B/256）：
  `nbytes`、整张/按行反量化、融合点积全通。生成器 `tests/tools/make_kquant_fixture.py`
  把随机量化块 + 裁判反量化结果写成 `tiny_kquant.gguf`；门禁 `tests/cases/kquant.bs`
  逐值对表（1536 个值，容差 0.01，0 不符）并核行点积。夹具入库，门禁不依赖 gguf 包。
- 至此审计最初列的「第 5 步：KV cache 与量化反量化」在 CPU 侧收口；余下是
  权重缓存、chat template 与训练/微调。

### 补记（2026-12-21 四续）：字符串元数据与 ChatML 外壳

- `hub_gguf` 现在也保留**字符串元数据值**（`gguf_meta_str`，如 `tokenizer.chat_template`、
  `general.name`）；过长/分配失败的字符串按长度跳过、不让整份文件打不开。
- `hub_qwen` 新增 `qwen_chatml_prompt(system, user, out, cap)`：Qwen2.5 模板**非工具路径**的
  ChatML 外壳（system 缺省时用模板里的默认系统提示）。**不是通用 Jinja 引擎**。
- 判据：真模型的 `tokenizer.chat_template` 用 jinja2 原样渲染，与 BS 输出**逐字节相同**
  （显式 system 与缺省 system 两种输入）；模板本身也能从 GGUF 读出来。
- 余下：工具调用分支（完整 Jinja）、权重缓存、真权重训练/微调。

### 补记（2026-12-21 五续）：LoRA 微调原语

- `hub_ml_train` 新增 LoRA：`HubLora`（A r×in、B out×r、scale=alpha/r）、
  `hub_lora_create/free/ready`、前向 `hub_lora_ax/delta/forward`、反向 `hub_lora_grad_a/b`。
  基座 W 冻结，A/B 就是普通 `HubTensor`，用现有 SGD/Adam 步进（B 初始 0 ⇒ 增量初始 0）。
- 门禁 `tests/cases/ml_lora.bs`：目标是一个已知的 rank-1 增量，rank-1 LoRA 拟合后
  ① 有效权重回到真值（maxdiff 0.021 < 0.05）② 样本外预测与闭式解一致
  ③ 手写梯度与有限差分对表（A: 2/2，B: 5/5，读数 ×1e-3）。
- 这**不是**通用 autograd：反向仍是逐算子手写；量化微调、真实模型上的 LoRA 尚未做。

### 补记（2026-12-21 六续）：评测原语

- `hub_qwen` 新增 `qwen_eval(g, cfg, ids, n, out)`：教师强制跑一遍序列，out 写
  `[平均 NLL（自然对数）, top-1 命中数]`。这是「评测指标管道」缺口的第一个可执行读数，
  以后 perplexity / 命中率都从它派生。
- 判据：微型模型上 ids `[3,5,11,1]` 的读数 `nll=3286(×1e-3) hits=1` 与独立 numpy 参考
  （3.286234 / 1）相同；n<2 回 -1。
- 训练上下文也补了**早停**：`hub_train_record_epoch` 追踪连续未改善轮数，
  `hub_train_should_stop(ctx, patience)` 给出停止判据（`ml_linear_fit` 里钉住
  「改善 → 两次未改善」的读数）。

### 补记（2026-12-21 七续）：权重缓存

- `hub_gguf` 新增可选权重缓存：`gguf_weight_cache_set(g, bytes)`，`gguf_tensor_cached_f32(g, ti)`
  首次整张访问时反量化并装入，之后直接复用；`gguf_weight_cache_used/entries` 是读数。
  只缓存非 F32 张量（F32 直读更省），预算内先到先得、不淘汰（避免逐 token 抖动）。
  `hub_qwen` 的矩阵乘/偏置/Norm/lm_head 都走它；默认关闭，行为不变。
- 门禁 `tests/cases/kquant.bs`：缓存值与直接反量化一致、二次访问命中、F32 跳过、
  预算不足不装。真模型 0.5B：1GB 预算下缓存 119 个张量 / 953MB，单 token 前向
  **约 19.5s → 11s（≈1.8×）**，argmax 与 top logit 读数不变。
- 余下：完整 Jinja 工具调用分支、通用 autograd / 量化微调。

### 补记（2026-12-21 八续）：批量 prefill

- `hub_qwen` 新增 `qwen_prefill(g, cfg, toks, nt, pos0, cache, logits)`：整批 token 一次
  过层，权重行反量化一次后对整批复用（`qw_mm`），attention 仍按 token 做因果计算，
  只输出最后一个 token 的 logits。`qw_mm` 同样走权重缓存。
- 判据：微型模型上 3-token prefill 的末位 logits 与逐步前向逐值相同（容差 1e-3），
  `2-token prefill + pos0=2 单 token` 也与逐步路径相同；nt=0 / 越界被拒。
- 真模型 0.5B Q8_0（3 token）：prefill **38s** vs 逐步 **58s**（≈1.5×），
  两条路径的 logits **逐位相同**（maxdiff=0）、argmax 相同。增益随 prompt 变长上升
  （权重摊薄），attention 的二次项是长 prompt 的上限。

### 补记（2026-12-21 九续）：生成走 prefill + 采样过滤

- `qwen_generate` 的 prompt 段改用 `qwen_prefill`（此前逐 token 前向）；门禁改成
  2-token prompt，贪心结果 `[3,5,4,1,3]` 与独立 numpy 参考完全一致。
- `hub_nn` 新增两个原地过滤：`nn_apply_rep_penalty`（窗口内去重后惩罚）与
  `nn_apply_min_p`（等价于 logit 阈值 max+ln(min_p)）。`nn_dot` / `nn_softmax`
  的热循环改为直接读写内存（不再逐元素调 `nn_f32`/`nn_set`）。
- 读数：3-token 真模型 prefill/逐步 37s/58s，内联前后基本不变（此规模下 attention
  太小）；内联的收益面在长 prompt 的 attention，尚未单独取数。

### 补记（2026-12-21 十续）：常见量化类型补齐

- 以 gguf-py 为裁判又补齐五种：Q2_K、Q3_K、Q4_1、Q5_0、Q5_1（此前只有 Q4_0/Q8_0 与
  Q4_K/Q5_K/Q6_K）。现在 `hub_gguf` 认识 GGUF 生态里全部常见存储类型。
- 门禁 `kquant` 扩到 8 类：每类 512 个值与裁判逐值对表（4096 个值，容差 0.01，0 不符），
  行点积与参考行和一致。
- 对表当场抓到一个真错：Q3_K 的 hmask 位移我用成了 `(G%8)/2`，正确是 `G/2`（G 是 16 值一组的下标）——
  129/512 个值不符 → 修正后 0 不符。这正是「独立裁判」的价值。
- `row_dot` 的非融合分支改成「其余类型统一先反量化一行再点积」，不再逐个列类型。

### 补记（2026-12-21 十一续）：字节级微型模型夹具

- `tiny_qwen.gguf` 的词表从 16 个占位符升级为 **259 = 256 个字节 token + 3 个 ChatML 控制 token**
  （带 `token_type`），于是夹具能编码/解码**任意文本**，而不是只能喂预定的 id。
- 新门禁 `chat_pipeline`：ChatML 提示词（85 字节）→ 编码（34 个 id = 5 个特殊 token +
  29 个字节 token）→ 解码，**逐字节还原**；`"hi<|im_end|>"` 解析特殊 token 后是
  `[104,105,257]`、不解析是 12 个字节 token；控制序列解码回原文本。
- `qwen` 门禁的所有读数（vocab=259、ref 777 值、贪心生成、评测 NLL）随夹具重生成，
  并与 gguf_ref 的独立读数逐项对过（生成 `[3,5,173,97,97]`、NLL 6325×1e-3 / 命中 0）。
- 真模型整轮对话（探针，不进 tests）：`"Say hi in one word."` → ChatML 167 字节 /
  35 个 id → prefill + 6 个采样 token（temp 0.2, top-k 20, top-p 0.9, 1.2GB 权重缓存）→
  解码出 `Hi<|im_end|>`（未在 EOS 停止，后面继续 `<|endoftext|>I'm`），总耗时 4m37s。
  这是「文本进、文本出」在 0.5B instruct 模型上的完整闭环读数。

### 补记（2026-12-21 十二续）：反向模式自动微分

- 新模块 `hub_autograd.bs`：叶节点 + 加/乘/矩阵乘/ReLU/MSE，反向按节点逆序传播、
  梯度累加，`ag_zero_grads` 后可复用图。逐轮重建（define-by-run），不是 PyTorch 级引擎。
- 门禁 `ml_autograd`：
  ① **交叉裁判**：同一段线性+MSE，autograd 的 dW 与仓里手写的 `hub_grad_linear_w`/`hub_grad_mse`
     **逐位相同**（maxdiff=0）；
  ② **有限差分**：含 ReLU 的两层 MLP，dW1[0] 解析 -0.687500 vs 数值 -0.687122；
  ③ **收敛**：用它训练 MLP 300 步，MSE 0.38565 → 0.005187。
- 这一步把「无通用自动微分」从缺口栏里拿掉；量与质仍是教学级（小算子集、无广播）。

### 补记（2026-12-21 十三续）：autograd 加 softmax 交叉熵

- 新算子 `ag_softmax_ce(g, logits, target)`（target 存类别下标）：前向是批平均
  `-log softmax`，反向是 `(softmax - onehot)/N` 乘上游梯度。
- 门禁在同一案里加二分类：有限差分 解析 -0.507551 vs 数值 -0.507295；
  训练 200 步后 CE 0.487651 → 0.009523，6/6 全对。
- 自动微分现在覆盖 MSE 与 CE 两条最常用的损失路径。

### 补记（2026-12-21 十四续）：autograd 算子集扩到 Transformer 组件

- 新算子：`ag_rmsnorm(x, w, eps 由节点 aux 带)`、`ag_softmax`（行内）、
  `ag_embedding(table, ids)`（反向按行**累加**，重复下标会叠加）、`ag_transpose`。
- 门禁全部用有限差分钉住（解析 vs 数值，读数 ×1e-6）：
  RMSNorm 0.196173/0.196338 · softmax 0.003593/0.003606 ·
  embedding（重复 id）0.200000/0.200331 · transpose 0.100000/0.100181。
- 现在的算子集（add/mul/matmul/relu/softmax/rmsnorm/embedding/transpose + MSE/CE）
  足以在图上搭出一个带注意力和 MLP 的 Transformer 块；缺的是 RoPE 与批维上的 mask。

### 补记（2026-12-21 十五续）：在 autograd 图上训练 Transformer 块

- 新算子 `ag_causal_mask`（上三角压到 -1e9，反向把这些位置的梯度置 0）。
- 新门禁 `ml_transformer`：embedding → RMSNorm → Q/K/V → Q·Kᵀ → 因果 mask → softmax →
  ·V → O → 残差 → RMSNorm → ReLU MLP → 残差 → lm_head → softmax-CE，共 31 个节点。
  ① 对 Wq[0] 的全链解析梯度 0.004294 vs 有限差分 0.004292（一处错则全链红）；
  ② 用 SGD 训练 120 步，交叉熵 **1.908016 → 0.043959**。
- 也就是说：本仓现在能用自研语言、自研自动微分引擎从零训练一个（很小的）
  带注意力的 Transformer 块。缺的仍是 RoPE、批维、以及真实规模的数据与算力。

### 补记（2026-12-21 十六续）：数据管道与指标

- 新模块 `hub_ml_data.bs`：CSV 文本/文件 → F32 矩阵（表头可跳、空行忽略、列数不一致
  回空张量）、训练-验证切分、xorshift32 的 Fisher–Yates 行打乱、mini-batch，
  以及 MAE / 分类准确率。
- 门禁 `ml_data`：夹具 `tests/data/ai_ml/train.csv`（表头 + 6×3）。
  读数：解析 6×3；无表头 7×3；坏列数 ⇒ 空；空行 ⇒ 2×2；切分 4×3/2×3；
  batch 第 1 行起 2 行；越界 batch 回 -1；打乱后的首列顺序
  `-100 200 300 150 100 0` 与独立 Python 复现的 xorshift32 洗牌**完全相同**；
  acc=3/3、MAE=0.6667。
- 现在「数据/评测」这一格有了可执行的最小管道；缺口剩在规模（流式、真实数据集、
  训练循环与指标报表）。

### 补记（2026-12-21 十七续）：autograd 补 RoPE

- 新算子 `ag_rope(g, x, table, head_dim)`：表的每行是前 H 个 cos、后 H 个 sin
  （`nn_rope_table` 生成，同一对 (i,i+half) 同值），head_dim 记在节点 aux 上；
  反向做逆旋转（`dx_i = gy_i·c + gy_j·s`，`dx_j = -gy_i·s + gy_j·c`）。
- `ml_transformer` 的块现在带位置编码：34 个节点，对 Wq[0] 的解析梯度 0.011654
  vs 有限差分 0.011683（差 2.9e-5），训练交叉熵 1.901846 → 0.036281。
- 这个门禁同时钉住 rope 的反向：Wq 的梯度必须穿过 ag_rope 才能对。

### 补记（2026-12-21 十八续）：卷积与池化

- `hub_tensor_ops` 新增 `hub_tensor_conv2d(x, ker, bias, stride, pad)`（NHWC 单样本，
  bias 空张量表示不加）与 `hub_tensor_maxpool2d(x, k, stride)`，参数非法回空张量。
- 门禁 `ml_ops`：3×4×1 输入、2×2 核、stride 1。读数与独立算式逐项相同：
  带偏置卷积 `44.5 54.5 64.5 84.5 94.5 104.5`、无偏置 `44 54 64 84 94 104`、
  2×2 池化 `6 7 8 10 11 12`；三个非法参数组合都回空。
- 写这段时踩到一个只在 C 代码生成后才暴露的优先级错误（`* 4` 落在 `ptr_add(...)` 外面），
  门禁当场红；修正后全对。

### 补记（2026-12-21 十九续）：多头注意力

- 新算子 `ag_slice(g, x, start, len)`（列切片，反向把梯度散射回去）与
  `ag_concat(g, a, b)`（列拼接，反向拆梯度）。
- `ml_transformer` 的块升级成 **2 头注意力**：每头单独 Q·Kᵀ → mask → softmax → ·V，
  再拼接 → O 投影。RoPE 也改成按头（head_dim=2）。
- 读数：46 个节点；对 Wq[0] 的解析梯度 -0.005903 vs 有限差分 -0.005960；
  训练交叉熵 1.885306 → 0.130717。

### 补记（2026-12-21 二十续）：批维（块对角 mask）

- 新算子 `ag_block_causal_mask(g, scores, seq_len)`：行按「序列 0 全部 token、序列 1…」
  堆叠时，只允许同序列且 j ≤ i；反向把这些位置清零。批不需要 3D 算子 ——
  其余算子本来就逐行作用，批就是更多行。
- `ml_transformer` 改成 2 条序列 × 3 token 的批：mask 形状检查
  `masked=10`（4×4 里允许 6 个）、`(0,1)` 被屏蔽为 -1e9、`(1,0)` 保留原值 5；
  整块对 Wq[0] 的解析梯度 0.004356 vs 有限差分 0.004411；训练 CE 1.806354 → 0.368727。
- RoPE 表按序列重置位置（两条序列各 0..2）。

### 补记（2026-12-21 二十一续）：真模型探针入库

- 新增 `tests/probe/qwen_real.bs`（不进 run.sh，需要外部模型文件）：
  `QWEN_GGUF=<model.gguf> [QWEN_GEN=<n>] bin/bshost tests/probe/qwen_real.bs --run`。
  覆盖配置解析、BPE 往返、特殊 token、1GB 权重缓存下的 prefill/解码耗时、可选对话生成。
- 2026-12-21 在 `qwen2.5-coder-0.5b-instruct-q8_0` 上的读数：
  配置 24/896/4864/14:2/64/151936；`"Hello, world! 你好"` 6 个 id、往返一致；
  `<|im_start|>` 解析后 2 个 token（不解析 8 个）；4-token prefill **39s**（冷）；
  缓存预热后解码 **约 12.5s/token**（缓存 119 个张量 / 953MB）；
  ChatML 一轮 + 2 个采样 token 共 **221s**，输出 `Hi<|im_end|>`。整轮 4m46s。

### 补记（2026-12-21 二十二续）：生成早停

- `qwen_generate_ex(..., eos, ...)`：采到 eos 即停（eos 本身写进 out，不再多做一次前向）；
  `qwen_generate` 变成 `eos=-1` 的薄包装。
- 门禁 `qwen`：贪心序列 `[3,5,173,97,97]`，`eos=97` 时返回 `n=4` 且最后一个 id 是 97。
- 真模型探针的对话段改为从 GGUF 读 `tokenizer.ggml.eos_token_id` 并传给生成，显示时去掉 eos。

### 补记（2026-12-21 二十三续）：autograd 的 SiLU 与 SwiGLU 块

- 新算子 `ag_silu`（反向 `gy·σ(x)·(1 + x(1-σ))`）。
- `ml_transformer` 的 MLP 从 ReLU 升级成 **SwiGLU**（`silu(x·Wg) ⊙ (x·Wu)` 再 `·Wd`）：
  与 Qwen 的前馈同形，块现在 = 多头注意力 + RoPE + 批 mask + RMSNorm + SwiGLU 残差。
- 读数：49 个节点；对 Wq[0] 的解析梯度 0.004209 vs 有限差分 0.004292；
  训练交叉熵 1.799810 → 0.218824。
- 过程中先错把旧 `W2(FF×H)` 同时当 up 与 down，图在建到第 30 个算子时返回 -1；
  门禁立刻红，加一个 `Wu(H×FF)` 后恢复。

### 补记（2026-12-21 二十四续）：会话与增量 prefill

- `hub_qwen` 新增 `QwenSession`：持有 cfg、KV cache、logits 与当前位置。
  `qwen_session_feed_ids(s, ids, n)` 只把新 token 接到前缀后面（增量 prefill），
  `qwen_session_generate` 从当前 logits 采样并逐个喂回。多轮对话因此只处理新增后缀。
- 判据（`qwen` 门禁）：同一段 `[3,5,11]`，`2+1` 增量喂入与一次性喂入
  ① 终点 pos 都是 3 ② logits 逐值相同（argmax 161，0 不符）
  ③ 会话贪心生成的两个 id 与 `qwen_generate` 完全相同（161, 123）；
  ④ 超过 max_pos 被拒。
- 这一步把「每轮重算整段 prompt」变成「只算新 suffix」，是真模型对话里最直接的加速项。

### 补注（2026-12-21 二十四点五）：K-quant 融合点积

- `row_dot` 现在对 Q4_K/Q5_K/Q6_K 也走融合循环（此前要先反量化整行再点积），
  Q2_K/Q3_K 仍走通用回退。语义与反量化路径相同，省掉一次整行写读。
- 同时把 `kquant` 门禁的点积检查从全 1 向量换成非均匀向量 `x[k] = k%7+1`，
  期望值改为 `Σ ref[k]·x[k]`：全 1 时置换错误会互相抵消，非均匀后逐元素错误才判得出来。
  八类读数全部 `dot_fail=0`。

### 补记（2026-12-21 二十五续）：在图上跑真 Qwen 前向并训 LoRA

- 新门禁 `ml_qwen_train`：从 `tiny_qwen.gguf` 读权重，在 autograd 图上逐层搭出与
  `hub_qwen` 相同的 Qwen2 前向（GQA 2:1、RoPE、QKV 偏置、SwiGLU、RMSNorm、残差），
  共 129 个节点。
- ① **两份实现互证**：图上最后一个 token 的 logits 与 `qwen_forward` 逐步推理
  **逐位相同**（maxdiff=0，argmax 173）。
- ② **LoRA 训练**：rank-1 适配器加在 `attn_q` 与 `lm_head` 上，SGD(lr=2) 200 步，
  交叉熵 **7.030 → <0.001**。
- ③ **基座不动**：训练后 `blk.0.attn_q.weight[0]` 与直接重新加载的值相同（0.460/0.460）。
- 这一步把推理线与训练线接到同一个架构上：同一套 GGUF 权重既能推理，也能在图里微调。
- 过程中遇到图容量上限（129 > 128）：最后一个算子返回 -1，测试读空张量才崩；
  上限调到 256 并加了「图建失败」守卫。

### 补记（2026-12-21 二十六续）：一轮对话成一个 API

- `hub_qwen` 新增 `qwen_chat_generate(g, cfg, bpe, system, user, n_new, temp, top_k,
  top_p, eos, rng, out, cap)`：ChatML → 特殊 token 编码 → 生成（eos 早停）→ 解码，
  返回写入的文本字节数（eos 本身不解码）。
- 判据在字节级夹具上（`chat_pipeline`）：`n_new=0` 回 0 字节；贪心 2 个 token 回 2 字节
  （`69 177`，逐字节进金标）。随机小模型的输出不是可读文本，所以门禁只钉字节，
  可读性由真模型探针负责。

### 补记（2026-12-21 二十七续）：GGUF 写入器（互通从只读变双向）

- `hub_gguf` 新增写入器：`gguf_writer_new/free/align`、`gguf_writer_u32/f32/str/str_array`、
  `gguf_writer_tensor`、`gguf_writer_write`。做法是先在内存里按规范排好整份文件
  （元数据 → 张量信息 → 对齐 → 数据段），再用 `hub_file_open(...,"wb")` 一次写盘。
  字符串借用，写入前调用方保活。
- 门禁 `gguf_write`：写一份含 4 条元数据（U32/F32/字符串/字符串数组）与 2 个张量
  （F32 6 值、Q8_0 一块）的文件，再用读器逐字段对表（版本、对齐、计数、元数据值、
  张量名/维度/类型/字节数、反量化值、文件大小 354 字节）。
- **外部裁判**：同一份文件用官方 `gguf-py` 的 `GGUFReader` 打开，元数据与张量
  （`w.f32` 3×2 F32、`w.q8` 32 Q8_0）都读对，字符串数组读出 `['a','bc']`。
  读器此前已被 gguf-py 验证，所以这次是「写出的东西两家都认」。

### 补记（2026-12-21 二十八续）：模型导出往返

- 新增 `gguf_export(src, path)`：把读入的上下文原样写成新 GGUF（标量/字符串元数据、
  词表/merges/token_type、全部张量原始字节），并给写器补了 I32 数组元数据。
- 门禁 `gguf_write` 扩写：导出 `tiny_qwen.gguf` 的副本再打开 ——
  键 12/12、张量 28/28、张量名与字节数 0 不符、首个张量逐值最大差 0、
  词表 259/259、`token_type[256]` 3/3。
- 官方 `gguf-py` 也读得通这份副本（28 个张量、15 个字段、`token_type` 前几项为 1、
  `token_embd.weight` 形状 [8,259] F32）。
- 往返当场抓到一个真错：`token_type` 被写成 `type=I32`，而规范要求
  `type=ARRAY` + 元素类型 `I32` + 计数；两家读器都拒收，改正后一致。

### 补记（2026-12-21 二十九续）：训练 → 合并 → 导出 → 推理 的闭环

- 写器加 `gguf_export_replace(src, path, ti, data, nbytes)`：导出时可替换第 ti 个张量。
- `ml_qwen_train` 新增第 ④ 条判据：把训练好的 rank-1 LoRA（`ΔW = B·A`）合并进 `attn_q`，
  导出 GGUF，再用 **`qwen_forward` 推理路径**跑同一段 prompt，与「图上用合并后权重、
  LoRA 置零」的 logits 对表：argmax 173/173、**maxdiff=0**。
- 也就是说：同一个模型可以在这套平台里训练、合并、导出成标准 GGUF，再做推理，
  四条路径的数值逐位一致。

### 补注（2026-12-21 二十九点五）：三套构建下的差分

- 十五个 ai-ml 门禁在 **bshost（自举）与 bscc（C 引导）** 两套编译器下全部
  `PASS=1 FAIL=0`，金标逐字节相同 —— 没有 codegen 分歧。
- 其中六个重案（qwen、ml_qwen_train、ml_transformer、ml_autograd、gguf_write、kquant）
  在 **bscc-asan**（AddressSanitizer 构建、进程内 JIT 运行）下也全过
  （`ASAN_OPTIONS=detect_leaks=0`，因为测试自己会漏打印用的字符串）。

### 补记（2026-12-21 三十续）：GGUF 读器的变异模糊测试

- 新门禁 `tests/gguf_fuzz.sh`（已接入 `all_gates.sh`，默认集第 49 道）：
  拿 `tiny.gguf` / `tiny_qwen.gguf` / `tiny_kquant.gguf` 当种子，Python 生成器做六类破坏
  （截断、翻字节、超大计数、清零区间、全 0xFF 窗口、超大长度），逐个交给
  `tests/probe/gguf_fuzz_open.bs` 打开；每个样例只许「接受或拒绝」，**不许崩/超时**。
- 灵敏度自检：原样样例必须被接受、坏 magic 必须被拒，否则判红（否则「126 个样例全过」
  与「读器永远说拒绝」读数相同）。
- 实测：126 个样例，接受/拒绝都有，**0 崩溃**，全道 1.6 秒。
- 后续加强：执行体对每个能打开的文件再用**越界/非法参数**撞一遍张量 API
  （负下标、负容量、空输出、坏键、随机行号、权重缓存），N=100 时共 306 个样例
  （160 接受 / 146 拒绝）**0 崩溃**。

### 补记（2026-12-21 三十一续）：autograd 加 2D 卷积

- 新算子 `ag_conv2d(g, x, ker, stride, pad)`：前向直接复用 `hub_tensor_conv2d`
  （无偏置），stride/pad 记在节点字段上；反向自己推 `dx`（散播）与 `dker`。
- 门禁 `ml_autograd` 用**中心差分**对表（MSE 对权重是二次的，中心差分在精确算术下无截断误差）：
  `dker[0]` 解析 207.000000 vs 数值 206.998288、`dx[0]` 13.500000 vs 13.498536 ——
  残余差是 F32 相消噪声（约 2e-3），容差取 0.01。
- 过程中先用了 h=1e-3 的前向差分，差值 0.03–0.07，看着像梯度写错；分析后是
  F32 的 `(l1-l2)/(2h)` 相消误差（损失量级 ~1000），换中心差分 + h=0.05 后落到噪声底。
  这说明**门禁本身的量具误差也要算清**，不能把尺子的误差当成实现的错。
- 同轮补了 `ag_scale(g, x, s)`（标量缩放，s 记在 aux），中心差分 16500/16500 完全一致。
  ★写它的反向分支时一次 Python 批量替换**没有报错但也没生效**（锚点不匹配），
  门禁读数 ana=0 当场红；补上分支后恢复。批量改代码必须用门禁验，不能信脚本的「ok」。

### 补记（2026-12-21 三十二续）：autograd 补 LayerNorm 与最大池化

- `ag_layer_norm(g, x, w)`：行内 LayerNorm（eps 记在 aux）；反向按标准式
  `dx = (dz - mean(dz) - z·mean(dz·z))/σ`、`dw += gy·z`。
- `ag_maxpool2d(g, x, k, stride)`：前向复用 `hub_tensor_maxpool2d`；反向把上游梯度
  路由到窗口里**第一个最大值**（与正向 `>` 的扫描顺序一致，平局口径相同）。
- 判据（中心差分）：LayerNorm 对 `w[0]` 解析 479514 vs 数值 479515；
  maxpool 对中心元素（参与全部四个窗口）1500000 vs 1500006。
- 至此 autograd 的算子族覆盖：稠密层 / 归一化（RMS·Layer）/ 激活（ReLU·SiLU·softmax）/
  注意力（多头、RoPE、mask、批）/ 卷积与池化 / MSE·CE。

### 补记（2026-12-21 四十一续）：dropout 与 sum

- `ag_dropout(g, x, p, seed)`：倒置缩放 dropout；p 与种子记在节点上，mask 由 xorshift32
  按元素顺序**确定性重放**，反向不需要存 mask。`ag_sum(g, x)`：全元素求和成单元素。
- 判据（dropout 不可微，用 mask 一致性 + 链式法则解析值，不用有限差分）：
  mask 形状 `11000111`（种子 7）、反向与 `2(out−t)/8 · 1/(1−p)` **0 处不符**、
  p=0 恒等（maxdiff 0）、p=1 被拒；`sum` 的解析梯度 52.0 = 手算 `2(36−10)`。
- 过程：金标测试里变量重名（本语言同作用域不许重定义）被编译器当场拦下，
  两次改名后收口。

### 补记（2026-12-21 四十三续）：全量回归与五处修复

- **整仓全量回归**（`bash tests/run.sh`，含本轮全部改动）：
  `SCOPE=423 PASS=394 FAIL=0 SKIPPED=29`，收尾守恒行自检通过；29 个跳过都是已登记的
  探针/活服务/非确定档（不是欠金标）。
- 回归等待期间做只读审查，找到并修掉五处：
  1. `hub_ml_serve` 非流式响应体只发**合法 UTF-8 前缀**（原来会把半截多字节序列原样塞进 JSON）。
     抽出 `ml_build_chat_body` 并单测：回复 `"A"+0xC3` 的响应体内容是 `"A"`。
  2. `Content-Length` 头改为**大小写不敏感**匹配（HTTP 头名本就如此）。
  3. `hub_data_split` 的输出**跟随输入 dtype**（此前 I32 输入会被按位型拷进 F32 输出）。
     读数 `i32split dtype=0/0 v=1 3 5`。
  4. `hub_model_to_gguf` 遇到**稀疏参数整次失败**（原来静默跳过）。读数 `sparse_rejected=-1`。
  5. `sft_u64` 的低 32 位按无符号读（头长 <2^31 时无差别，但口径要对）。
- 五处都不改变既有成功路径的读数；改完后 20 个 ai-ml 门禁仍全绿。

### 补记（2026-12-21 四十四续）：Jinja 模板子集

- 新模块 `hub_jinja.bs`：区域分配器 + 动态值（undefined/str/int/float/bool/list/map）+
  JSON→值 + 模板切词（含空白控制、引号感知的标签扫描）+ 递归下降表达式求值 +
  作用域链 + if/for/set 渲染。
- 门禁 `ml_jinja`：十二条模板的读数与**真 jinja2** 的输出逐条相同（if/elif/else、
  for + loop.first/last/index0、空白控制、set、属性/下标、and/or/not、比较、
  字符串与整数拼接、is defined、缺失变量）；未闭合 if 与未知语句回 -1；
  `tojson` 是本仓的紧凑写法（与 Jinja 的排序+空格不同，已注明）。
- 真模型验证（探针，不进 tests）：从 `qwen2.5-coder-0.5b-instruct` 的 GGUF 里读出
  `tokenizer.chat_template`（完整 Jinja，含工具分支），我的引擎对
  `[system: sys, user: hi]` 渲染出 85 字节、对无 system 的输入 150 字节，
  与 jinja2 的渲染结果**逐字节相同**。
- 过程中修掉一个真错：`jv_map_put` 把新键值写在第 0 槽而不是第 cnt 槽，
  第二个键会覆盖第一个（表现为 `messages` 变量凭空消失）。

### 补记（2026-12-21 四十五续）：模板接进模型栈

- `hub_qwen` 新增 `qwen_chat_render(g, system, user, out, cap)`：模型带
  `tokenizer.chat_template` 就用 `hub_jinja` 渲染，没有就退回内置 ChatML。
- 夹具 `tiny_qwen.gguf` 里放了一段与内置 ChatML 等价的模板，于是门禁可以同时验两条路：
  `chat_render n=85 85 85 eq=1 1`（无模板 → ChatML、有模板 → Jinja，三者逐字节相同）；
  `chat_esc n=88 88 eq=1`（用户文本里的引号/反斜杠经变量 JSON 转义后原样还原）。
- 真模型上（探针）同一函数渲染 0.5B Qwen2.5-Coder 的完整模板，与 jinja2 逐字节相同。
- 附带发现（平台级，不是 ML）：同名函数重复声明时，`bshost` 给出 E0003 干净诊断，
  而 `bscc` 在较大闭包上直接段错误。已复现（hub_qwen 里故意重名），未能最小化，
  未修 —— 记在这里免得丢。

### 补记（2026-12-21 四十六续）：Jinja 子集扩面

- 新增：方法调用（字符串 `.strip/.lower/.upper/.startswith/.endswith`、map `.get(k, 默认)`）、
  `in` / `not in`、带参数的 filter（`default`、`join`、`length`，含 `lower/upper/strip`）、
  `is string/number/mapping/none` 测试、`for ... else`（空迭代走 else）。
- `null` 与「未定义」分开成两种值（`JV_NULL` vs `JV_UNDEF`）：此前 `missing is none`
  会错判成 True，而 Jinja 里它应是 False。
- 门禁新增七条模板，读数与真 jinja2 逐条相同：
  `hi|True|True|ab|AB`、`d|user`、`1|1,2,3`、`True|False|True`、`user|x`、
  `True|False|True|False`、`none`。

### 补记（2026-12-21 四十七续）：Jinja 再扩面

- 新增：`~` 拼接、`[a:b]`/`[:n]`/`[n:]` 切片（字符串按字节、列表按元素，已注明与 Jinja 码点切法的差别）、
  map `.items()`、for 的元组解包（`{% for k, v in m.items() %}`）、
  filter `replace/first/last/list`。
- 门禁新增三条，读数与 jinja2 相同：`a1True|bc|ab|ef`、
  `role=user;content=hi;`、`a+b+c|1,3,3`。
- 真模型模板复验：仍是 85/150 字节（与 jinja2 逐字节相同）。
- 过程中一处真错：元组解包解析里两个「跳过空白」的循环条件写反（遇到空格就退出），
  把第一个变量名吃掉了；门禁读数（`0 []`）暴露后修正。

### 补记（2026-12-21 四十八续）：namespace 与模板进入生成主路径

- Jinja 补：`namespace(...)` / `dict(...)` 的具名参数，以及 `{% set ns.attr = v %}`
  （属性赋值写回共享的 map）。门禁读数 `found=True cnt=2`，与 jinja2 相同。
- `qwen_chat_generate` 现在也走 `qwen_chat_render`（模型有模板就用模板，没有才退回 ChatML）。
  为此 `qwen_chat_render` 在 system 缺省时**显式**把默认系统提示放进 messages ——
  否则模板会把第一条 user 消息当成 system（chat_pipeline 门禁当场正好抓到这一点，
  加默认系统消息后读数恢复一致）。

### 补记（2026-12-21 四十九续）：LoRA 适配器的持久化

- `hub_ml_train` 新增 `hub_lora_wrap(a, b, alpha)`、`hub_lora_save(l, path)`、
  `hub_lora_load(path)`：适配器存成 safetensors 的 a / b / alpha 三个张量，
  加载时逐个克隆出模型容器的所有权再装回 `HubLora`。
- 判据（`ml_lora` 扩写）：保存后重新加载 `ready=1 in=3 out=2 rank=1 alpha=1.0`，
  A/B 逐值最大差 **0**，同一批样本上前向预测差 **0**。
- 过程：测试里 `l2` 与更早一个 F32 变量重名（本语言函数内扁平平作用域），
  编译器报错的位置落在邻近行上；改名后收口。

### 补记（2026-12-21 四十二续）：训练器件

- `hub_ml_train` 新增：`HUB_OPT_SGD_MOM`（动量 0.9，动量缓冲复用 m_state 槽）、
  `hub_grad_clip_norm(t, max_norm)`（全局范数裁剪，返回裁剪前范数）、
  `hub_lr_cosine` 与 `hub_lr_warmup_cosine`。
- 门禁 `ml_optim`：动量 SGD 拟合 y=2x+3 回到 `w=[2.000,3.000]`（闭式解）；
  `[3,4]` 裁到 1 后为 `[0.6,0.8]` 且返回范数 5.0，再裁一次不动；
  余弦读数 `100 55 10 10 100`（含越界夹取与 total=0 回落）、
  warmup 读数 `0 25 50 100`（线性升到 base 后接余弦）。

### 补记（2026-12-21 三十三续）：多轮对话与前缀等价

- `hub_qwen` 新增 `HubChat`（会话 + tokenizer）：`qwen_chat_new/free/pos`、
  `qwen_chat_prompt`（追加 user 轮与 assistant 前缀）、`qwen_chat_reply`（生成、解码、
  把轮末标记喂回前缀）、`qwen_chat_say`（一问一答）。多轮对话不再重算整段历史。
- 生成出的 token 已经由会话写进 KV，不能再喂一遍 —— 回填只补 `<|im_end|>` 与换行。
- 判据：
  ① `qwen` 门禁里「增量前缀 ≡ 一次性重算」：先喂 [3,5]、生成 2 个、再喂 [1,173]，
  与一次喂 6 个 id 的 logits 相同（argmax 69，0 不符）；
  ② `chat_pipeline` 两轮对话位置 25 → 50，说明第二轮只处理新增后缀。

### 补记（2026-12-21 三十四续）：一次代码审查修掉三处

审查自己写的边界，没有加新算子，只修：
- **导出会静默丢张量**：`gguf_export_replace` 没检查 `gguf_writer_tensor` 的返回值，
  类型写不了（或数据缺失）的张量会被悄悄跳过，而头部计数自动变小、文件仍然「合法」。
  现在整次导出直接失败。
- **CSV 空白行两遍口径不一致**：第一遍当空行、第二遍却当数据行，会吃掉一行真数据
  （`"1,2\n   \n3,4\n"` 读成 `[1,2,0,0]`）。现在第二遍同样按内容判，读回 `1,2,3,4`。
- **`ag_matmul` 不验阶数**：把 3D 张量按 2D 的维度语义去乘，结果没有意义。
  现在非 2D 一律回 -1。
- 三处都有门禁读数：`csv_ws rows=2 cols=2 / 100 200 300 400`、`mm_rank=-1`。

### 补记（2026-12-21 三十五续）：第二轮审查，再修三处

- **行访问的阶数守卫**：`gg_row_offset` 此前对 3D 张量也按「连续行」算偏移（错位）。
  现在 `ndims > 2` 一律回 -1（Qwen 只用 1D/2D）。
- **MSE 反向漏了目标侧**：`dL/dtarget = -dL/dpred`，此前只累加到 pred。
  现在两侧都传播（目标通常是叶标签，但作为计算出来的节点时不再静默缺梯度）。
- **`qwen_chat_reply(n_new=0)` 误报失败**：没有生成 token 是合法请求，
  现在仍把 `<|im_end|>` 与换行收进前缀并返回 0。
- 十五个门禁全绿（这三处不改变任何既有读数）。

### 补记（2026-12-21 三十六续）：最小 HTTP 推理端点

- 新模块 `hub_ml_serve.bs`：`ml_http_read`（请求行/头/Content-Length 体，路径或方法不对回 -2）、
  `ml_serve_handle`（JSON→IR 取 `messages` 最后一条的 `content` → `qwen_chat_generate` →
  chat.completion JSON）、`ml_serve_run`（阻塞 accept 循环）。
- 判据 `ml_serve`（回环真套接字，单线程：先 listen、connect、accept，再收发）：
  ① 合法请求：`HTTP/1.1 200 OK`、Content-Length 135、完整 JSON 体逐字节进金标；
  ② `GET /nope`：`HTTP/1.1 400 Bad Request` 与错误 JSON。
- 诚实边界：单线程、非流式、无 TLS、无并发、只取最后一条消息、不注入历史。
  这是「能对外说一句话」的最小端点，不是生产服务。
- 过程：第一版把 `if` 当关键字（本语言是 `when`）、`Content-Length` 前有空格的解析也写错，
  都在 `--check` 与门禁读数里暴露后修掉。

### 补记（2026-12-21 三十七续）：端点接上历史与 max_tokens

- `qwen_generate_text(g, cfg, bpe, ptext, ...)` 抽成「完整 prompt 文本 → 编码 → 生成 → 解码」的
  唯一入口；`qwen_chat_generate` 变成「ChatML + 它」。
- 端点不再只取最后一条消息：`ml_build_chatml` 把 `messages` 全部拼成 ChatML
  （role 缺省 user、content 缺省空串，末尾补 assistant 前缀），并读可选的 `max_tokens`
  （缺省用调用方值，上限 64）。
- 判据 `ml_serve`：历史拼装读数（83 字节的 system+user 提示词逐行进金标）；
  请求里 `max_tokens=0` 时即使调用方给 8 也只生成 0 个（响应体完全可打印，内容为空）。
- 边界没变：单线程、非流式、无 TLS、无并发。

### 补注（2026-12-21 三十七点五）：请求参数

- `ml_req_i32` / `ml_req_f32` 从请求 JSON 里读 `max_tokens` / `temperature` / `top_k` /
  `top_p` / `seed`（整数与浮点两种 JSON 形状都接受，缺省/类型不对回落），生成时全部生效。
- 门禁读数：`params mt=7 temp=500 tk=3 tp=0 seed=99 def=-5`。
- 顺带确认兼容性：agent 的 `LlmRequest` 默认 `stream=0`，且解析器对缺 `usage` 的响应不报错，
  所以这个非流式端点对 agent 的传输层是可用的形状。

### 补记（2026-12-21 三十八续）：流式（SSE）

- `stream: true` 时回 `text/event-stream`：逐 token 生成（会话 API），把新解出的**合法 UTF-8
  前缀**作为 delta 发出，末尾 finish 帧与 `data: [DONE]`。`ml_utf8_len` 负责切分
  （截断的多字节序列留在下一帧，不把半个字符塞进 JSON）。
- 判据：`utf8 1 3 6 6 0`（"a" / "aé" / "aé中" / 同上+截断 / 空）、`utf8_bad 0`（坏续字节）；
  流式请求 200，收到 1 个 delta（`"E"`）、finish 帧与 `[DONE]`，共 3 帧。
- 端点现在同时支持定长 JSON 与 SSE；仍无并发、无 TLS。

### 补注（2026-12-21 四十点五）：端点活体测试

- 此前 `ml_serve_run`（阻塞 accept 循环）没有任何东西真的启动过：金标案只调
  `ml_serve_handle`。新增 `tests/ml_serve_live.sh`：用 `tests/probe/serve_launch.bs`
  真起一个服务进程，等端口就绪后用 **curl** 发请求，断言响应体逐字节等于预期。
- 这条路径同时覆盖了多连接（就绪探测 + 正式请求）与外部 HTTP 客户端。
- 与网络类活体测试同档：不进 `all_gates.sh` 默认集（需要端口与外部客户端），手动跑。

### 补注（2026-12-21 三十八点五）：autograd 防御面

- `ml_autograd` 新增一组坏参数读数：越界切片、行数不匹配的拼接、奇数 head_dim 的
  RoPE、空节点矩阵乘、对不存在的节点反向/取值、形状错的 CE/RMSNorm/embedding。
- 读数 `defense -1 -1 -1 -1 -1 0 -1 -1 -1`：九个调用全部安全返回
  （只有取值返回空张量、元素数 0），没有崩溃。

### 补记（2026-12-21 四十续）：safetensors 互通

- 新模块 `hub_ml_safetensors.bs`：读 HF 的 safetensors（8 字节头长 + JSON 头 + 数据段），
  头部走 JSON→IR，按 `data_offsets` 取张量并装进 `HubMlModel`：F32 原样、
  F16/BF16 转 F32、U8/I8/I32/U32 数值搬进 I32；不认识的值类型**整次加载失败**，不静默丢。
  数据逐张量复制到自有缓冲，文件读完即释放。
- 夹具由 `make_safetensors_fixture.py` 手写（不依赖 safetensors 包）：F32/F16/BF16/U8 各一，
  外加 `__metadata__`（必须被跳过）与一份截断文件（必须被拒）。
- 门禁读数：4 个参数；`w.f32` 3×2 = 1..6、`w.f16` = 0.5/-1.5、`w.bf16` = 2.0/-0.25、
  `w.u8` = 7/200（I32）；截断文件 `trunc_rejected=1`。
- 门禁当场抓到一个真错：F16/BF16 的值写对了但张量 dtype 被标成 I32
  （读数里 0.5 的位型 0x3F000000 露了出来），修正 dtype 判定后全对。
- 写侧 `hub_safetensors_save(mp, path)`：头 JSON 手工拼（名字转义、8 字节对齐），
  数据段按参数顺序连续写。门禁做「加载 → 保存 → 再加载」往返，名字/dtype/维度/每 4 字节全等；
  并用官方 `safetensors` 包独立读回写出的文件（四个张量 dtype/形状/值一致）。
- 容器互转 `hub_ml_convert.bs`：GGUF → HubMlModel（张量反量化为 F32 参数，名字沿用）、
  HubMlModel → GGUF（维度反转回 ne[]，I32 参数整次失败）。门禁 `ml_convert` 对 tiny_qwen
  做双向对表：参数/张量各 28 个、名字与维度 0 不符、写回后重开 28 个张量且首张量前 8 值逐位相同；
  I32 参数写 GGUF 回 -1。
- 至此三种模型容器（GGUF / safetensors / 原生 BML1）互通的落点都是 `HubMlModel`。

### 补记（2026-12-21 三十九续）：稀疏张量的互转与转置

- `hub_sparse_tensor` 新增：`hub_sparse_csr_to_coo`（行指针展开，值按 4 字节原样搬，
  I32/F32 都不改位型）、`hub_sparse_transpose_coo`、`hub_sparse_transpose`
  （CSR 先转 COO，结果总是 COO）、`hub_sparse_scale`（仅 F32 值）。
- 新门禁 `ml_sparse_ops`：手工矩阵读数全部与手算相同 ——
  COO 3×2 转置成 2×3（`(1,0)=5 (0,2)=-2 (1,1)=3`）、×2.5 后 `12.5 -5 7.5`；
  CSR `[[1,0],[0,2],[3,0]]` → COO `(0,0)=1 (1,1)=2 (2,0)=3`，直接转置
  `(0,0)=1 (1,1)=2 (0,2)=3`；I32 缩放回 -1；对非 COO 调 transpose_coo 回空。

## 四、要做成闭环的最小路径（按依赖排序）

1. **GGUF 元数据/张量表解析**（只读）：magic、版本、KV 元数据、张量名/形状/偏移。
   判据：对一份真实 GGUF 打印出张量清单，与官方工具一致。
2. **BPE tokenizer**：从 GGUF 元数据取 vocab/merges，判据：与参考实现的 token id 逐条相同。
3. **Transformer 前向**：embedding → RMSNorm → RoPE → GQA attention（先无 KV cache）→ SwiGLU → lm_head。
   判据：与 llama.cpp 的同权重 logits 在容差内一致。
4. **贪心采样 + 端到端生成**：判据：同一提示生成前 N 个 token 与参考实现相同。
5. **KV cache 与量化反量化**（Q4_K 等）：判据：同权重、同输出，速度/内存读数。
6. **权重导入 + LoRA + 反向传播**：这一步才谈得上「微调」，需要通用 autograd。

第 1–4 步是数周级工程；第 5–6 步是数量级更大的工程。这不是本仓当前阶段的缺口，
而是明确的能力边界。

## 五、可以如实写进 README/申请书的定位

> **2026-12-21 晚更正**：下面这条是当天早先的判断，同日续作之后「尚不具备」一栏已过时
> （外部权重、tokenizer、attention 都已落地并验证）。保留原文是为了看得见判断的变化，
> 现行口径以本框为准。

- 「已具备」（现行）：自研语言与编译器、跨平台、CPU 张量/稀疏/卷积算子、
  GGUF 读写（全常见量化）、字节级 BPE（特殊 token、解码）、Qwen2 前向/prefill/会话/
  生成/评测/ChatML、数据管道、反向模式 autograd 与 Transformer 块训练、LoRA 与合并导出；
  真正模型（0.5B Qwen2 Q8_0）上跑通过前向、对话与配置/tokenizer 对表。
- 「尚不具备」（现行）：GPU 加速、服务化/并发批调度、完整 Jinja 模板引擎、
  真实规模的数据与训练、量化微调。
- 一句话：ML 这条线现在**在 0.5B 这个量级上是闭环的**（推理 + 训练 + 交付格式），
  但把它讲成「大模型平台」仍会被「多卡/吞吐/长上下文」这类问题戳破。

- （原文，2026-12-21 早先）「已具备」：自研语言与编译器、跨平台、CPU 张量/稀疏算子、
  模型容器与自定义格式、最小训练/推理闭环，且全部有金标门禁。
- （原文）「尚不具备」：外部大模型权重的导入与推理、tokenizer、attention、服务化部署、
  GPU 加速、真实任务的端到端训练。
- （原文）一句话：**ML 这条线是「地基的一块砖」，不是「闭环平台」**；把它讲成后者会被
  任何一次「能加载 Qwen 吗」的问题戳破。

## 六、读数

```bash
wc -l L4-domain/ai-ml/*.bs        # 2245 total（6 支）
bash tests/run.sh ml_linear_fit   # PASS=1 FAIL=0
bash tests/run.sh ml_dense_sparse # PASS=1 FAIL=0
curl -m 30 https://huggingface.co # 超时（本机不可达）
```


### 补记（2026-12-21 五十续）：Jinja 子集一次性扩到「聊天模板够用」的上限

- 新增语句：`macro/endmacro`（带默认参数、可调用）、`filter` 块、`with`、`do`、`raw`。
- 表达式：完整优先级链（`or and not 比较 ~ +- */ // % ** 一元 | 后缀`）、
  列表/字典/元组字面量、条件表达式 `a if b else c`、`range()`。
- 过滤器新增：`int float string trim abs round min max sum sort reverse unique
  capitalize title items dictsort attr escape safe`；
  测试新增：`undefined none integer float boolean sequence iterable odd even
  divisibleby eq ne lt gt le ge in`。
- 门禁新增十一条模板，读数与真 jinja2 逐条相同：
  `7|9|3|1|1024|3.5`、`3|1|2`、`y`、`0,1,2,2,3,4,`、`113`、`{{ not evaluated }}`、
  `ABC`、`3[]`、`True|True|True|True`、`1,2,3|3,2,1|6|1|3`、`3|2.6|3|3.0`。
- 修掉两处语法缺口：`//` 与 `**` 没有被切成两字符运算符；filter 的优先级位置
  （`-3|abs` 必须是 3，不是 -3）。
- 仍不支持（如实声明）：模板继承 `extends/block/include/import`、`call`、
  `{% autoescape %}`、自定义 filter/test。


### 补记（2026-12-21 五十一续）：模板继承与包含

- `jinja_render_ex(tpl, vars_json, loader_json, out, cap)`：loader 是「模板名 → 模板文本」
  的 JSON 映射；`jinja_render` 是 loader=0 的薄包装。
- 支持 `{% extends %}` + `{% block %}`（子模板的 block 覆盖基模板，其余文本忽略）、
  `{% include %}`（名字可以是任意表达式）。找不到模板时**整次失败**，不静默留空。
- 判据（与真 jinja2 + DictLoader 相同）：
  `T[kid]B[Xuser]`（继承覆盖）、`APuserPZ`（include，含表达式名）、
  非继承模板里的 `{% block %}` 渲染为 `v`。
- 仍不支持：`import/from`、`call`、`super()`、`{% autoescape %}`、自定义 filter/test。


### 补记（2026-12-21 五十二续）：宏库 import / from

- 宏定义解析抽成 `jm_parse_macro`（名字与 endmacro 下标经单元格输出），
  新增 `jm_collect_macros`（把一段模板里的宏收成 map）与 `jt_find_word`。
- `{% import "x" as m %}` 绑定整个宏 map；`{% from "x" import a, b %}` 逐个绑定。
- 修一个真错：`m.greet(1)` 被后缀解析当成 **map 方法**（`.名字(` 一律走方法分派），
  而它应是「取属性得到一个宏，再调用」；`jv_method` 现在先看 map 里的值是不是宏。
- 判据（与真 jinja2 + DictLoader 相同）：`G1!zz`、`G2!yy`。


### 补记（2026-12-21 五十三续）：super() 与 call

- `{% block %}` 有覆盖时，基模板那一段被包成宏绑到 `super`，覆盖体里 `{{ super() }}` 即可渲染基块。
- `{% call m(x) %}body{% endcall %}`：body 做成 caller 宏，调用前把**当前作用域快照**塞进它的参数表
  （外层先放、内层覆盖），所以 caller 体里能看见循环变量等上下文。
- 判据（与真 jinja2 相同）：`T[<base>]B[body]`（super）、`(BODY)`（call）、
  `(1)(2)`（call 体里引用循环变量）。


### 补记（2026-12-21 五十四续）：autoescape 与 recursive for

- `{% autoescape expr %}…{% endautoescape %}`：块内 `{{ }}` 输出做 HTML 转义；
  `|safe` 把值标成安全串（不再转义），`|escape` 强制转义并把结果标安全（不会二次转义）。
- `recursive` for：`loop` 变成可调用值（闭包 = 当前作用域快照 + 循环变量名），
  `{{ loop(子树) }}` 递归渲染 body。
- 判据（与真 jinja2 相同）：`&lt;b&gt;<b><b>`（含块外不转义）、`&lt;b&gt;`（escape 不二次转义）、
  `a(b()c(d()))`（两层递归）。
- Jinja 子集到此只剩「自定义 filter/test」一项未做（要设计函数表进 API 的形状）。


### 补记（2026-12-21 五十五续）：稀疏张量推广到 N 维

- `HubSparseTensor` 增加 `shape_ptr`（2D 老布局为 0），结构 72→80 字节。
- 新 API：`hub_sparse_coo_create_nd(dims, rank, nnz, dtype)`、`hub_sparse_rank/shape`、
  `hub_sparse_coo_index/set_nd`、`hub_sparse_to_dense_nd`、`hub_sparse_from_dense_nd`。
  索引布局统一为 nnz×rank 个 I32，rank=2 时与老布局逐字节相同。
- 判据（新门禁 `ml_sparse_nd`）：3 维 2×3×2 三个非零，摊平读数
  `0 30 50 0 0 0 0 0 0 0 0 -20`（行主序偏移 1/2/11），回填扫描序三项下标正确，
  往返 maxdiff=0；1 维 `0 0 0 70 0`。
- 局限：CSR 仍限二维；N 维稀疏参数进 BML1 时 shape 不会序列化（BML1 布局未动）。


### 补记（2026-12-21 五十六续）：优化器 checkpoint

- `hub_ml_train` 新增 `hub_optimizer_save(o, path)` / `hub_optimizer_load(path)`：
  超参（kind/lr/beta/eps/wd）、step 与每槽 m/v 都存进 safetensors，读回时克隆出容器所有权。
- 判据（`ml_optim`）：Adam 在最小二乘上跑 30 步 → 存盘 → 再跑 20 步得参考权重；
  从盘恢复（权重回到 30 步时、优化器从 checkpoint 读）再跑 20 步，与连续 50 步的权重
  **逐位相同**（maxdiff=0），且 `ck_load kind=1 step=30 slots=1 lr=50`。
- 一个真错：`hub_optimizer_load` 里 `get_dense_ptr(...) as HubTensor` 少写了 `*`，
  JIT 报 `pointer expected`；这类形状错误在 `--check` 下是静的，只有生成 C 才暴露。


### 补记（2026-12-21 五十七续）：广播

- `hub_tensor_ops` 新增 `hub_tensor_add_bc` / `hub_tensor_mul_bc`：b 可以是标量、
  行向量(N)、列向量(M) 或同形；`hub_tensor_bc_mode` 是唯一的形状分类口径。
- `hub_autograd` 新增 `ag_add_bc`：前向走同一个广播口径，反向把上游梯度按广播轴**归约**
  （标量求和、行/列分别沿另一轴求和、同形直传）。
- 判据：`ml_ops` 的四种模式读数 `110 120 130 140 150 160` / `110 220 330 140 250 360` /
  `1010 1020 1030 2040 2050 2060` / `20 40 60 80 100 120`，乘广播
  `100 400 900 400 1000 1800`，不兼容形状 -1；
  `ml_autograd` 对列向量做中心差分：解析 700000 vs 数值 699997。


### 补记（2026-12-21 五十八续）：端点的 usage 与 stop

- 响应补上 OpenAI 的 `usage`（prompt/completion/total tokens）：`qwen_generate_text` 增加一个
  可选的 stats 输出（prompt 长度、生成数），端点把它写进 JSON。
- 请求支持 `stop` 字符串：生成后在解码文本里找到即截断（`ml_find`）。
- 判据（`ml_serve` 金标）：max_tokens=0 → `usage 21/0/21`；生成 1 个 → `21/1/22`；
  `stop="E"` 时同样生成一个 token 但内容被截成空串（`21/1/22`）。
- 边界：`stop` 只支持单个字符串（不是数组），且截断发生在解码文本上、不影响 token 计数。


### 补记（2026-12-21 五十九续）：ONNX 权重导入

- 新模块 `hub_ml_onnx.bs`：手写最小 protobuf 线格式（varint / 长度定界 / 跳过），
  走 ModelProto.graph(7) → GraphProto.initializer(5)* → TensorProto，
  把每个 initializer 装成 `HubMlModel` 的命名稠密参数。
- 值类型：FLOAT/FLOAT16/BFLOAT16/DOUBLE → F32；INT32/INT64/UINT8/INT8/BOOL → I32；
  其它整次失败。int32/int64 数据同时支持 packed 与逐元素 varint 两种形状。
- 夹具用官方 `onnx` 包生成（F32 2×3 / F16 raw / I32），门禁读数
  `w1 1..6`、`w2 0.5,-1.5`、`w3 7,-9`，截断文件被拒。
- 过程中抓到的都是真问题：protobuf 字符串不带 NUL（名字必须按长度拷）、
  packed 数组里是变长 varint（不能按 4 字节槽读）、以及夹具生成器把 f16 的**数值**
  当成了位型（用 `raw=True` 修正）。


### 补记（2026-12-21 六十续）：Jinja 自定义 filter / test

- `JHooks` / `JFilterHook`：函数指针只放在 view 字段里（与 `hub_cli` 同一模式），
  注册表每项 `{名字, JFilterHook 地址}`；`jinja_render_full(..., hooks, ...)` 在渲染期间
  用模块级状态把钩子表交给求值器（与 json.bs 的模块级状态同一用法，单线程）。
- 判据：自定义 `bump`（值 +1）与 `big`（值 >10）：
  `{{ 5 | bump }}|{{ 5 is big }}|{{ 15 is big }}|{{ 3 | nope }}` → `6|False|True|`
  （未注册的 filter 输出空）。
- 至此 Jinja 子集的清单项全部落地；剩下的差别只在「与 Jinja 语义的细节」（切片按字节、
  tojson 写法等），都已在 README 里逐条写明。
