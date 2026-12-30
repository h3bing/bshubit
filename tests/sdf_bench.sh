#!/usr/bin/env bash
# ================================================================
# hub_sdf 性能基准（非门禁）：模块 L4-domain/media/hub_sdf.bs：求值 / 追踪 / BVH / 两种网格化，固定工作量计时。
# 读数随机器变化，只用于同日同机回归对比；不参与 all_gates 判定。
# 用法: bash tests/sdf_bench.sh   （BSCC=bin/bscc 可切 C 引导器）
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
BSCC=${BSCC:-bin/bshost}
exec "$BSCC" tests/bench/sdf_bench.bs --run --quiet
