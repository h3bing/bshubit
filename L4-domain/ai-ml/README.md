# ai-ml — 机器学习领域模块

## 定位

`L4-domain/ai-ml/` 提供 ByteStream Hub 体系下的机器学习基础能力，面向**稠密模型**与**稀疏模型**的统一表示、部署、训练、微调与调用（推理）。

- 统一头部：所有对象首字段为 `HubHeader @ 0`，类型码注册于 `core.bs`（900 段）
- 稠密数据：`HubTensor`（`HUB_TENSOR=900`），I32/F32 连续行主序存储
- 稀疏数据：`HubSparseTensor`（`HUB_SPARSE_TENSOR=902`），COO/CSR 二维格式
- 模型容器：`HubMlModel`（`HUB_MODEL=901`），支持 dense / sparse / mixed 参数，BML1 二进制部署格式
- 训练与微调：`HubTrainCtx` / `HubOptimizer`（`HUB_TRAIN_CTX=904` / `HUB_OPTIMIZER=903`），SGD 与 Adam
- 推理与部署：`HubInferCtx`（`HUB_INFER_CTX=905`），从文件或内存模型部署并调用

## 类型常量（core.bs，AI/ML 900 段）

| 常量 | 编号 | 对象 | 说明 |
|---|---:|---|---|
| `HUB_TENSOR` | 900 | `HubTensor` | 稠密张量（I32/F32，任意阶，行主序） |
| `HUB_MODEL` | 901 | `HubMlModel` | ML 模型容器（稠密/稀疏/混合参数） |
| `HUB_SPARSE_TENSOR` | 902 | `HubSparseTensor` | 稀疏张量（COO/CSR，2D） |
| `HUB_OPTIMIZER` | 903 | `HubOptimizer` | 优化器状态（SGD/Adam） |
| `HUB_TRAIN_CTX` | 904 | `HubTrainCtx` | 训练/微调上下文 |
| `HUB_INFER_CTX` | 905 | `HubInferCtx` | 推理/部署/调用上下文 |

## 模块划分

| 文件 | 职责 |
|---|---|
| `hub_tensor.bs` | 稠密张量：创建/索引/填充/克隆/拷贝/序列化与反序列化 |
| `hub_sparse_tensor.bs` | 稀疏张量：COO/CSR 创建与访问，dense↔COO 互转，COO→CSR，稀疏×稠密矩阵乘 |
| `hub_tensor_ops.bs` | 稠密算子：逐元素运算、归约、激活（ReLU/Sigmoid/Tanh/Softmax）、matmul/transpose/linear、MSE/交叉熵 |
| `hub_ml_model.bs` | 模型容器：命名参数槽（dense/sparse）、可训练标记、查找/读取、BML1 保存与加载（部署） |
| `hub_ml_train.bs` | 训练与微调：SGD/Adam 优化器、训练/微调上下文、冻结/解冻、梯度应用、线性层与激活/损失反向辅助 |
| `hub_ml_runtime.bs` | 推理与部署：从文件或模型指针部署、线性/MLP/matmul 参数调用、稀疏参数支持、批量辅助、状态描述 |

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
- 互转与计算：`hub_sparse_from_dense_coo`、`hub_sparse_to_dense`、`hub_sparse_coo_to_csr`、`hub_sparse_dense_matmul`

`hub_sparse_dense_matmul(sp, dense)` 计算 `sp(MxK) * dense(KxN) -> dense(MxN)`，支持 COO/CSR。

### 稠密算子（`hub_tensor_ops.bs`）

- 逐元素：`hub_tensor_add/sub/mul`、`hub_tensor_scale_inplace`、`hub_tensor_add_scalar_inplace`、`hub_tensor_axpy`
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

- 优化器：`hub_optimizer_create(HUB_OPT_SGD|HUB_OPT_ADAM, lr, n_params)`；SGD/Adam 单参数与模型级步进
- 上下文：`hub_train_ctx_create(model, opt_kind, lr)`（训练，mode=0）/ `hub_finetune_ctx_create`（微调，mode=1）
- 控制：`hub_train_ctx_set_epochs/set_lr`，`hub_train_record_epoch`，`hub_train_ctx_epoch/last_loss`
- 参数冻结（微调常用）：`hub_train_freeze_param/unfreeze_param`、`hub_train_freeze_all/unfreeze_all`
- 反向辅助：`hub_grad_linear_x/w/b`、`hub_grad_relu`、`hub_grad_mse`、`hub_grad_softmax_ce`

### 推理与部署（`hub_ml_runtime.bs`）

- 部署：`hub_infer_deploy_path(path)`（加载 BML1 并接管模型所有权）/ `hub_infer_deploy_model(model)`（不接管）
- 状态：`hub_infer_status`（INIT/READY/ERROR）、`hub_infer_model`、`hub_infer_invoke_count`、`hub_infer_is_sparse_model`、`hub_infer_describe`
- 调用：`hub_infer_linear` / `hub_infer_linear_named`、`hub_infer_matmul_param`（dense/sparse 参数）、`hub_infer_mlp` / `hub_infer_mlp2`、`hub_infer_batch_linear`
- 释放：`hub_infer_free`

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

# 综合回归
bash tests/run.sh ml_dense_sparse
```
