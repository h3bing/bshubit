# ai-ml — 机器学习领域模块

## 定位

`L4-domain/ai-ml/` 提供 ByteStream Hub 体系下的机器学习基础能力，面向**稠密模型**与**稀疏模型**的统一表示、部署、训练、微调与调用（推理）。

## 两条线

| 线 | 链路 | 代表门禁 |
|---|---|---|
| **推理** | GGUF 读写（`hub_gguf`）→ 字节级 BPE（`hub_bpe`）→ Qwen2 前向/prefill/会话（`hub_qwen` + `hub_nn`）→ 采样/生成/评测 → ChatML / 多轮对话 / HTTP 端点（`hub_ml_serve`） | `gguf kquant bpe nn qwen chat_pipeline ml_serve` |
| **训练** | 数据管道（`hub_ml_data`）→ 反向模式 autograd（`hub_autograd`）→ 优化器/裁剪/调度/早停/LoRA（`hub_ml_train`）→ Transformer 块 / CNN / 真 Qwen 图 | `ml_data ml_autograd ml_transformer ml_lora ml_qwen_train ml_ops ml_optim` |
| **基础** | 稠密/稀疏张量与算子、模型容器与 BML1、推理运行时（`hub_tensor*` / `hub_ml_model` / `hub_ml_runtime`）、容器互转（`hub_ml_convert` / `hub_ml_safetensors`） | `ml_dense_sparse ml_linear_fit ml_sparse_ops ml_convert ml_safetensors` |

- 统一头部：所有对象首字段为 `HubHeader @ 0`，类型码注册于 `core.bs`（900 段）
- 稠密数据：`HubTensor`（`HUB_TENSOR=900`），I32/F32 连续行主序存储
- 稀疏数据：`HubSparseTensor`（`HUB_SPARSE_TENSOR=902`），COO/CSR 二维格式
- 模型容器：`HubMlModel`（`HUB_MODEL=901`），支持 dense / sparse / mixed 参数，BML1 二进制部署格式
- 训练与微调：`HubTrainCtx` / `HubOptimizer`（`HUB_TRAIN_CTX=904` / `HUB_OPTIMIZER=903`），SGD / 动量 SGD / Adam
- 推理与部署：`HubInferCtx`（`HUB_INFER_CTX=905`），从文件或内存模型部署并调用

## 类型常量（core.bs，AI/ML 900 段）

| 常量 | 编号 | 对象 | 说明 |
|---|---:|---|---|
| `HUB_TENSOR` | 900 | `HubTensor` | 稠密张量（I32/F32，任意阶，行主序） |
| `HUB_MODEL` | 901 | `HubMlModel` | ML 模型容器（稠密/稀疏/混合参数） |
| `HUB_SPARSE_TENSOR` | 902 | `HubSparseTensor` | 稀疏张量（COO/CSR，2D） |
| `HUB_OPTIMIZER` | 903 | `HubOptimizer` | 优化器状态（SGD / 动量 SGD / Adam） |
| `HUB_TRAIN_CTX` | 904 | `HubTrainCtx` | 训练/微调上下文 |
| `HUB_INFER_CTX` | 905 | `HubInferCtx` | 推理/部署/调用上下文 |

## 模块划分

| 文件 | 职责 |
|---|---|
| `hub_tensor.bs` | 稠密张量：创建/索引/填充/克隆/拷贝/序列化与反序列化 |
| `hub_sparse_tensor.bs` | 稀疏张量：COO/CSR 创建与访问，**N 维 COO**（形状数组、摊平/回填），dense↔COO 互转，COO↔CSR，转置，原地缩放，稀疏×稠密矩阵乘 |
| `hub_tensor_ops.bs` | 稠密算子：逐元素运算、归约、激活（ReLU/Sigmoid/Tanh/Softmax）、matmul/transpose/linear、MSE/交叉熵 |
| `hub_ml_model.bs` | 模型容器：命名参数槽（dense/sparse）、可训练标记、查找/读取、BML1 保存与加载（部署） |
| `hub_ml_train.bs` | 训练与微调：SGD/动量 SGD/Adam、梯度裁剪、余弦/warmup 调度、早停、训练/微调上下文、冻结/解冻、线性层与激活/损失反向辅助、LoRA 低秩适配（前向/梯度） |
| `hub_autograd.bs` | 反向模式自动微分：叶节点 + 加/乘/缩放/矩阵乘/ReLU/SiLU/卷积/池化/dropout/sum/MSE/softmax-CE/RMSNorm/LayerNorm/softmax/embedding/转置/因果与批 mask/RoPE/切片/拼接，梯度累积，`ag_backward` / `ag_zero_grads` |
| `hub_ml_data.bs` | 数据管道：CSV 解析/加载、训练-验证切分、确定性打乱、mini-batch；指标 MAE、分类准确率 |
| `hub_ml_serve.bs` | 最小 HTTP 推理端点：请求读取、JSON→IR 拼 ChatML 历史、采样参数、chat.completion 与 SSE 响应（单线程、无 TLS） |
| `hub_ml_safetensors.bs` | safetensors（HF 权重格式）读写：F32/F16/BF16/U8/I8/I32/U32 → 命名稠密参数，写侧输出 F32/I32 |
| `hub_ml_convert.bs` | GGUF ↔ HubMlModel 互转（张量逐个反量化为 F32 参数；写回时只收 F32） |
| `hub_ml_onnx.bs` | ONNX 权重（initializer）导入：最小 protobuf 解析，F32/F16/BF16/F64 → F32、I32/I64/U8/I8/Bool → I32 |
| `hub_jinja.bs` | Jinja 模板子集解释器（if/for/set、属性/下标、比较、and/or/not、拼接、tojson、空白控制） |
| `hub_ml_runtime.bs` | 推理与部署：从文件或模型指针部署、线性/MLP/matmul 参数调用、稀疏参数支持、批量辅助、状态描述 |
| `hub_gguf.bs` | GGUF 容器读写：头部/元数据（标量/字符串）/张量表/tokenizer 数组；十二种常见类型反量化、融合点积、权重缓存、写入器与导出 |
| `hub_bpe.bs` | GPT-2 字节级 BPE：全 256 字节映射，编码（文本 → token id，可选特殊 token）与解码（token id → 文本） |
| `hub_nn.bs` | 前向原语：点积、向量-矩阵乘、RMSNorm/LayerNorm、RoPE（含 cos/sin 表）、SiLU/GELU、softmax；xorshift32 随机数、top-k/top-p 采样、重复惩罚、min-p |
| `hub_qwen.bs` | Qwen2：配置解析、单 token 前向（KV cache/GQA/SwiGLU）、批量 prefill、会话、生成（可早停）、评测、ChatML、多轮对话、文本级生成 |

## 核心 API 摘要

### 稠密张量（`hub_tensor.bs`）

- 生命周期：`hub_tensor_create(dims, rank, dtype)` / `hub_tensor_create_1d` / `hub_tensor_create_2d` / `hub_tensor_free`
- 访问：`hub_tensor_offset`、`hub_tensor_get/set_int|float`、`hub_tensor_get/set_flat_f32|i32`
- 查询：`hub_tensor_rank/elems/dim/dtype/data_ptr/nbytes`
- 数据：`hub_tensor_fill_f32/i32`、`hub_tensor_zero`、`hub_tensor_clone`、`hub_tensor_copy_data`
- 序列化：`hub_tensor_serial_size`、`hub_tensor_serialize`、`hub_tensor_deserialize`

张量序列化格式：`[rank:U8][dtype:U8][reserved:U16][elems:U32][dims:rank*I32][data:elems*4]`

### 稀疏张量（`hub_sparse_tensor.bs`）

- 格式常量：`HUB_SPARSE_COO=0`，`HUB_SPARSE_CSR=1`
- 生命周期：`hub_sparse_coo_create` / `hub_sparse_csr_create` / `hub_sparse_free`
- COO 访问：`hub_sparse_coo_set/set_i32/row/col/val_f32`
- CSR 访问：`hub_sparse_csr_set_row_ptr/set_entry/row_ptr`
- 互转与计算：`hub_sparse_from_dense_coo`、`hub_sparse_to_dense`、`hub_sparse_coo_to_csr`、`hub_sparse_csr_to_coo`、`hub_sparse_transpose`、`hub_sparse_scale`、`hub_sparse_dense_matmul`
- N 维 COO：`hub_sparse_coo_create_nd(dims, rank, nnz, dtype)`、`hub_sparse_rank/shape`、`hub_sparse_coo_index/set_nd`、`hub_sparse_to_dense_nd`、`hub_sparse_from_dense_nd`

`hub_sparse_dense_matmul(sp, dense)` 计算 `sp(MxK) * dense(KxN) -> dense(MxN)`，支持 COO/CSR。

### 稠密算子（`hub_tensor_ops.bs`）

- 逐元素：`hub_tensor_add/sub/mul`、`hub_tensor_scale_inplace`、`hub_tensor_add_scalar_inplace`、`hub_tensor_axpy`；广播版 `hub_tensor_add_bc/mul_bc`（标量/行/列/同形）
- 归约：`hub_tensor_sum_f32`、`hub_tensor_mean_f32`、`hub_tensor_max_f32`、`hub_tensor_argmax_f32`
- 激活：`hub_tensor_relu/sigmoid/tanh/softmax_inplace`
- 矩阵：`hub_tensor_matmul`、`hub_tensor_transpose2d`、`hub_tensor_linear`
- 损失：`hub_tensor_mse_loss`、`hub_tensor_cross_entropy`

### 模型容器与部署格式（`hub_ml_model.bs`）

- 模型类型：`HUB_ML_MODEL_DENSE(0)` / `HUB_ML_MODEL_SPARSE(1)` / `HUB_ML_MODEL_MIXED(2)`
- 参数类型：`HUB_ML_PARAM_DENSE(0)` / `HUB_ML_PARAM_SPARSE(1)`
- 推荐使用**堆上模型指针** + `_p` API 进行可变操作：
  - 创建：`hub_ml_model_create(name, kind)` 返回值，调用方应放入堆内存并以 `Ptr` 传递（如 `ptr_calloc` 后写入）
  - 参数：`hub_ml_model_add_dense_p` / `hub_ml_model_add_sparse_p` / `hub_ml_model_find`
  - 查询：`hub_ml_model_param_count/kind/param_kind/param_name/get_dense/get_dense_ptr/get_sparse`
  - 训练属性：`hub_ml_model_set_trainable` / `hub_ml_model_is_trainable`
  - 释放：`hub_ml_model_free(m: Ptr)`
- 部署持久化（BML1）：`hub_ml_model_save_path(m, path) -> I32`，`hub_ml_model_load_path(path) -> Ptr`

BML1 布局：头 12 字节 `[magic 'BML1'][ver:U8][kind:U8][pad:U16][param_count:U32]`；每参数 `[kind:U8][dtype:U8][trainable:U8][name_len:U8][name bytes][payload]`。dense payload 为张量序列化；sparse payload 为 `[format:U8,pad3,rows:U32,cols:U32,nnz:U32]` 后接索引/值数组（COO: indices(nnz*2 I32)+values(nnz*4)；CSR: indptr((rows+1)*4)+indices(nnz*4)+values(nnz*4)）。

### 训练与微调（`hub_ml_train.bs`）

- 优化器：`hub_optimizer_create(HUB_OPT_SGD|HUB_OPT_SGD_MOM|HUB_OPT_ADAM, lr, n_params)`；SGD / 动量 SGD / Adam 单参数与模型级步进
- 训练器件：`hub_grad_clip_norm(t, max_norm)`、`hub_lr_cosine(step, total, base, min)`、`hub_lr_warmup_cosine(step, warmup, total, base, min)`
- checkpoint：`hub_optimizer_save(o, path)` / `hub_optimizer_load(path) -> HubOptimizer`（超参 + step + 每槽 m/v，safetensors）
- 上下文：`hub_train_ctx_create(model, opt_kind, lr)`（训练，mode=0）/ `hub_finetune_ctx_create`（微调，mode=1）
- 控制：`hub_train_ctx_set_epochs/set_lr`，`hub_train_record_epoch`，`hub_train_ctx_epoch/last_loss`
- 早停：`hub_train_record_epoch` 追踪连续未改善轮数，`hub_train_should_stop(ctx, patience)`
- 参数冻结（微调常用）：`hub_train_freeze_param/unfreeze_param`、`hub_train_freeze_all/unfreeze_all`
- 反向辅助：`hub_grad_linear_x/w/b`、`hub_grad_relu`、`hub_grad_mse`、`hub_grad_softmax_ce`
- LoRA（低秩适配，基座冻结）：`hub_lora_create(in, out, rank, alpha)` / `hub_lora_free` / `hub_lora_ready`
  - 前向：`hub_lora_ax(l, x)`（x·Aᵀ）、`hub_lora_delta(l, ax)`（scale·ax·Bᵀ）、`hub_lora_forward(l, x, w)`（x·Wᵀ + delta）
  - 反向：`hub_lora_grad_a(l, x, dy)`、`hub_lora_grad_b(l, ax, dy)`；A/B 是普通 `HubTensor`，用现有 SGD/Adam 步进
  - `B` 初始为 0 ⇒ 初始增量 0；`scale = alpha / rank`
  - 持久化：`hub_lora_save(l, path)` / `hub_lora_load(path) -> HubLora`（safetensors，含 a / b / alpha）

### 自动微分（`hub_autograd.bs`）

- 图：`ag_new(cap)` / `ag_free` / `ag_count`
- 前向：`ag_leaf(g, t)`、`ag_add`、`ag_add_bc(g, a, b)`（广播）、`ag_mul`、`ag_scale(g, x, s)`、`ag_matmul`、`ag_relu`、`ag_silu`、`ag_conv2d(g, x, ker, stride, pad)`、`ag_maxpool2d(g, x, k, stride)`、`ag_mse(g, pred, target)`、`ag_softmax_ce(g, logits, target)`、`ag_rmsnorm(g, x, w)`、`ag_layer_norm(g, x, w)`、`ag_softmax(g, x)`、`ag_embedding(g, table, ids)`、`ag_transpose(g, x)`、`ag_causal_mask(g, scores)`、`ag_block_causal_mask(g, scores, seq_len)`（批）、`ag_rope(g, x, table, head_dim)`（表由 `nn_rope_table` 生成）、`ag_slice(g, x, start, len)`、`ag_concat(g, a, b)`、`ag_dropout(g, x, p, seed)`、`ag_sum(g, x)`
- 反向：`ag_backward(g, root)`（root 为单元素标量）、`ag_zero_grads(g)`（清梯度、保留图，可跑下一轮）
- 读数：`ag_value(g, i)`、`ag_grad(g, i)`
- 边界：算子集小、稠密 F32、无广播；逐轮重建图（define-by-run）

### 数据管道与指标（`hub_ml_data.bs`）

- 载入：`hub_data_parse_csv(text, has_header) -> HubTensor`、`hub_data_load_csv(path, has_header)`（失败回空张量 `elems==0`）
- 切分/批：`hub_data_split(t, val_rows, a_out, b_out)`、`hub_data_shuffle(t, rng)`、`hub_data_batch(t, start, bs, out)`
- 指标：`hub_metric_mae(pred, target)`、`hub_metric_accuracy(logits, labels)`
- 边界：数值只认十进制（符号/小数），不支持引号或字段内逗号

### Jinja 模板子集（`hub_jinja.bs`）

- `jinja_render(template, vars_json, out, cap) -> I32`：变量以 JSON 对象传入，结果写进 out
- `jinja_render_ex(template, vars_json, loader_json, out, cap) -> I32`：多一个「模板名 → 模板文本」的 JSON loader（`include`/`extends` 用）
- `jinja_render_full(template, vars_json, loader_json, hooks, out, cap) -> I32`：再加自定义 filter/test 的钩子表（`JHooks` / `JFilterHook`，与 `hub_cli` 同形的函数指针注册）
- 支持：
  - 输出 `{{ expr }}`（含 `{{- -}}` 空白控制）
  - 语句：`if/elif/else`、`for`（`loop.first/last/index/index0`、`{% else %}`、`k, v` 解包）、`set`（含 `ns.attr`）、`macro/endmacro`（含默认参数）、`filter` 块、`with`、`do`、`raw`、`block/extends/include`、`import/from`（配 loader）、`call/endcall`（配 `caller()`）、块内 `super()`、`autoescape/endautoescape`（配 `|safe`）、`recursive` for、注释
  - 表达式：字面量（字符串/整数/浮点/布尔/none/列表/字典/元组）、变量、`.属性`、`[下标]`/切片、方法调用、函数调用（宏、`range`、`namespace`、`dict`）、算术 `+ - * / // % **`、比较、`in`、`and/or/not`、`~`、条件表达式 `a if b else c`
  - filter：`tojson length default join replace first last list int float string trim lower upper strip abs round min max sum sort reverse unique capitalize title items dictsort attr escape safe`
  - test：`defined undefined none string number integer float boolean mapping sequence iterable odd even divisibleby lower upper eq ne lt gt le ge in`
- 边界：`escape`/`safe` 在默认（不转义）环境下是恒等；`tojson` 为紧凑写法且保留插入序；字符串切片按字节（Jinja 按码点）。

### ONNX 导入（`hub_ml_onnx.bs`）

- `hub_onnx_load(path) -> Ptr`：读 ModelProto 的 initializer 成 `HubMlModel` 参数（失败回 0）
- 支持的值类型：FLOAT/FLOAT16/BFLOAT16/DOUBLE（→ F32）、INT32/INT64/UINT8/INT8/BOOL（→ I32）
- 边界：只取权重，不读计算图（没有 ONNX 运行时）；其它值类型整次失败

### HTTP 推理端点（`hub_ml_serve.bs`）

- `ml_serve_handle(sock, g, cfg, bpe, n_new, eos)`：处理一个已 accept 的连接（读请求 → 生成 → 回 chat.completion）
- `ml_serve_run(port, g, cfg, bpe, n_new, eos)`：阻塞服务循环
- `ml_http_read(sock, body, cap)`：读请求（方法/路径不对回 -2）
- `ml_build_chatml(arena, root, buf, cap)`：把请求里的 `messages` 历史拼成 ChatML
- 请求支持可选 `max_tokens` / `temperature` / `top_k` / `top_p` / `seed` / `stop`（缺省用调用方值与 0.2 / 20 / 0.9 / 42）；响应带 `usage`（prompt/completion/total tokens）；`stream: true` 时走 SSE（`text/event-stream`，逐 token delta + finish + `[DONE]`）
- 边界：单线程、非流式、无 TLS

### safetensors 互通（`hub_ml_safetensors.bs`）

- 读：`hub_safetensors_load(path) -> Ptr`（得到 `HubMlModel`，失败回 0；`__metadata__` 跳过）
- 写：`hub_safetensors_save(mp, path) -> I32`
- 支持的值类型：读 F32/F16/BF16/U8/I8/I32/U32；写 F32/I32（其它类型整次失败，不猜）

### 容器互转（`hub_ml_convert.bs`）

- `hub_model_from_gguf(g) -> Ptr`：GGUF 的张量反量化成 `HubMlModel` 的 F32 稠密参数（只搬张量，不搬元数据）
- `hub_model_to_gguf(mp, path) -> I32`：模型参数写成 GGUF v3（维度反转为 ne[]；I32 参数整次失败）

### 推理与部署（`hub_ml_runtime.bs`）

- 部署：`hub_infer_deploy_path(path)`（加载 BML1 并接管模型所有权）/ `hub_infer_deploy_model(model)`（不接管）
- 状态：`hub_infer_status`（INIT/READY/ERROR）、`hub_infer_model`、`hub_infer_invoke_count`、`hub_infer_is_sparse_model`、`hub_infer_describe`
- 调用：`hub_infer_linear` / `hub_infer_linear_named`、`hub_infer_matmul_param`（dense/sparse 参数）、`hub_infer_mlp` / `hub_infer_mlp2`、`hub_infer_batch_linear`
- 释放：`hub_infer_free`

### GGUF 读取与反量化（`hub_gguf.bs`）

- 打开/释放：`gguf_open(path) -> Ptr`（整个文件读入内存，`gguf_free` 归还）/ `gguf_free(c)`
- 头部：`gguf_version` / `gguf_align` / `gguf_data_offset` / `gguf_tensor_count`
- 元数据：`gguf_key_count` / `gguf_key` / `gguf_meta_type` / `gguf_meta_i64` / `gguf_meta_f32` / `gguf_meta_str`（标量与字符串值保留；大数组跳过）
- tokenizer：`gguf_vocab_count` / `gguf_vocab_token` / `gguf_merges_count` / `gguf_merge`
- 张量表：`gguf_tensor_name/ndims/dim/type/offset/nbytes`
- 数据：`gguf_tensor_data`、`gguf_tensor_f32`（整张反量化）、`gguf_tensor_row_f32`（只取一行）、`gguf_tensor_row_dot`（一行与向量点积，反量化与乘加融合，不落中间行）
- 权重缓存（可选）：`gguf_weight_cache_set(g, bytes)` / `gguf_weight_cache_used` / `gguf_weight_cache_entries` / `gguf_tensor_cached_f32(g, ti)`（只缓存非 F32 张量；预算内先到先得、不淘汰）
- 写入：`gguf_writer_new/free/align`、`gguf_writer_u32/f32/str/str_array/i32_array`、`gguf_writer_tensor(w, name, dims, ndims, type, data, nbytes)`、`gguf_writer_write(w, path)`（生成 GGUF v3）
- 导出：`gguf_export(src, path)` / `gguf_export_replace(src, path, ti, data, nbytes)`（把已读入的上下文原样写出：标量/字符串元数据、tokenizer 词表/merges/token_type、全部张量原始字节；可选替换第 ti 个张量）
- 支持的类型：F32 / F16 / Q8_0 / Q4_0 / Q4_1 / Q5_0 / Q5_1 / Q2_K / Q3_K / Q4_K / Q5_K / Q6_K（未知类型如实报 -1，不猜）

### BPE 编解码（`hub_bpe.bs`）

- 建表/释放：`bpe_create(g) -> Ptr`（借用 GgufCtx，调用方必须晚于它释放）/ `bpe_free(b)`
- 编码：`bpe_encode(b, text, out_slice) -> I32`（HubSlice，元素 I32；任意字节输入）
- 特殊 token：`bpe_encode_ex(b, text, out_slice, parse_special)`（token_type 为 CONTROL/USER_DEFINED 的 token 最长匹配；段间照常 BPE）
- 解码：`bpe_decode(b, ids, n, out, cap) -> I32`（写进调用方缓冲，cap 含结尾 0；失败 -1 且前缀可读）

### 前向原语与采样（`hub_nn.bs`）

- 算子：`nn_dot`、`nn_matvec`、`nn_rmsnorm`、`nn_layer_norm`、`nn_rope`、`nn_silu`、`nn_gelu`、`nn_softmax`
- 随机数：`nn_rng_new(seed)` / `nn_rand_u32` / `nn_rand_f32` / `nn_rng_free`（xorshift32，状态由调用方持有）
- 采样：`nn_sample(logits, n, temp, top_k, top_p, rng) -> I32`（temp≤0 贪心；top_k≤0 不截断；top_p∈(0,1) 核采样）
- 采样前过滤（原地改 logits）：`nn_apply_rep_penalty(logits, n, recent, n_recent, penalty)`、`nn_apply_min_p(logits, n, min_p)`

### Qwen2 前向（`hub_qwen.bs`）

- 配置：`qwen_cfg_from_gguf(g, out_cfg) -> I32`（读 qwen2.block_count/embedding_length/feed_forward_length/attention.head_count(+_kv)/layer_norm_rms_epsilon/rope.freq_base/vocab_size）
- KV cache：`qwen_cache_new(cfg, max_pos)` / `qwen_cache_free`
- 会话（增量 prefill，多轮复用前缀）：`qwen_session_open(g, max_pos)` / `qwen_session_free` / `qwen_session_pos` / `qwen_session_logits` / `qwen_session_feed_ids(s, ids, n)` / `qwen_session_generate(s, n_new, temp, top_k, top_p, eos, rng, out)`
- 多轮对话：`qwen_chat_new(g, bpe, max_pos)` / `qwen_chat_free` / `qwen_chat_pos` / `qwen_chat_prompt(c, user)` / `qwen_chat_reply(c, n_new, temp, top_k, top_p, eos, rng, out, cap)` / `qwen_chat_say(c, user, n_new, temp, top_k, top_p, eos, rng, out, cap)`（前缀跨轮复用）
- 前向：`qwen_forward(g, cfg, tok, pos, cache, logits) -> I32`（单 token；`output.weight` 缺省时与词嵌入共享）
- 批量前向：`qwen_prefill(g, cfg, toks, nt, pos0, cache, logits) -> I32`（一次处理 nt 个 token，权重行对整批复用，只输出最后一个 token 的 logits）
- 生成：`qwen_generate(g, cfg, prompt_ids, nprompt, n_new, temp, top_k, top_p, rng, out_ids) -> I32`（KV cache 跨步复用；贪心或采样）
- 带早停：`qwen_generate_ex(..., eos, rng, out_ids)`（采到 eos 即停，eos 写进 out；eos<0 不早停）
- 评测：`qwen_eval(g, cfg, ids, n, out) -> I32`（教师强制；out=F32[2]：[平均 NLL, top-1 命中数]）
- 对话外壳：`qwen_chatml_prompt(system, user, out, cap) -> I32`（内置 ChatML）与 `qwen_chat_render(g, system, user, out, cap) -> I32`（优先用模型自带的 `tokenizer.chat_template`，经 `hub_jinja` 渲染；缺模板时退回 ChatML）
- 一轮对话：`qwen_chat_generate(g, cfg, bpe, system, user, n_new, temp, top_k, top_p, eos, rng, out, cap) -> I32`（模型模板或 ChatML → 特殊 token 编码 → 生成 → 解码，遇 eos 停）
- 文本生成：`qwen_generate_text(g, cfg, bpe, ptext, n_new, temp, top_k, top_p, eos, rng, out, cap) -> I32`（调用方给已带标记的完整 prompt）
- 取词：`qwen_argmax(logits, n)`

## 稠密与稀疏支持矩阵

| 能力 | 稠密 | 稀疏 | 说明 |
|---|---:|---:|---|
| 张量表示 | `HubTensor` | `HubSparseTensor` (COO/CSR) | 稀疏当前面向 2D 矩阵/权重 |
| 模型参数存储 | ✓ | ✓ | `HubMlModel` 支持 dense/sparse/mixed |
| 部署持久化 (BML1) | ✓ | ✓ | 保存/加载保留参数类型与 trainable 标记 |
| 推理调用 | ✓ | ✓ | `hub_infer_matmul_param`/`hub_infer_linear` 支持稀疏参数分支；`hub_sparse_dense_matmul` |
| 训练/微调优化步进 | ✓ | △ | 优化器步进与梯度辅助当前面向稠密参数；稀疏参数可冻结/作为常量权重参与前向 |

## 验证

```bash
# 语法检查
./bin/bscc L4-domain/ai-ml/hub_tensor.bs --check --quiet
./bin/bscc L4-domain/ai-ml/hub_sparse_tensor.bs --check --quiet
./bin/bscc L4-domain/ai-ml/hub_tensor_ops.bs --check --quiet
./bin/bscc L4-domain/ai-ml/hub_ml_model.bs --check --quiet
./bin/bscc L4-domain/ai-ml/hub_ml_train.bs --check --quiet
./bin/bscc L4-domain/ai-ml/hub_ml_runtime.bs --check --quiet
./bin/bscc L4-domain/ai-ml/hub_gguf.bs --check --quiet
./bin/bscc L4-domain/ai-ml/hub_bpe.bs --check --quiet
./bin/bscc L4-domain/ai-ml/hub_nn.bs --check --quiet
./bin/bscc L4-domain/ai-ml/hub_qwen.bs --check --quiet

# 综合回归
bash tests/run.sh ml_dense_sparse
bash tests/run.sh ml_linear_fit
bash tests/run.sh ml_lora
bash tests/run.sh ml_optim
bash tests/run.sh ml_autograd
bash tests/run.sh ml_transformer
bash tests/run.sh ml_qwen_train
bash tests/run.sh ml_data
bash tests/run.sh ml_ops
bash tests/run.sh ml_jinja
bash tests/run.sh ml_sparse_ops
bash tests/run.sh ml_sparse_nd
bash tests/run.sh ml_serve
bash tests/run.sh ml_safetensors
bash tests/run.sh ml_convert
bash tests/run.sh ml_onnx
bash tests/run.sh gguf
bash tests/run.sh kquant
bash tests/run.sh bpe
bash tests/run.sh nn
bash tests/run.sh qwen
bash tests/run.sh chat_pipeline

# 解析器模糊测试（变异坏输入不许崩）
bash tests/gguf_fuzz.sh 40

# 真模型探针（需要外部模型文件，不进 run.sh）
QWEN_GGUF=/path/to/model.gguf QWEN_GEN=2 bin/bshost tests/probe/qwen_real.bs --run

# 端点活体测试：真起服务进程，curl 当外部客户端
bash tests/ml_serve_live.sh
```
