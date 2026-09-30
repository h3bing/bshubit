# bshubit 渲染管线完善（9 条需求）实施方案

## Context

`/root/bshubit` 是自研 .bs 语言库。现有渲染代码：
- `L4-domain/media/hub_color.bs` — r8g8b8a8、OVER 混合、灰度、RGB/GRAY 读取
- `L4-domain/media/hub_image.bs` — HubImage（format 原始字节 + pixel_color 适配）、blend、to_gray
- `L4-domain/media/hub_render.bs` — 全局视口、点/Bresenham 线/折线、trifill 扫描线（丢 alpha）、凸多边形扇形三角化、粗线（L1 近似法向、无端帽接头）
- `L4-domain/font/hub_font.bs` — 位图图集字体（无 TrueType）

缺口：图层、统一绘制原语、凹多边形/带孔填充与裁剪、曲线离散化、线宽真三角化、字形轮廓栅格化、SVG、TTF+三级 LRU 缓存、图像特效/蒙板/平铺/直接内存初始化。

**已确认决策**：不做 AA（二值覆盖，纯整数）；SVG 一期最小子集（跳过 A 弧线、rotate/skew/matrix、text、渐变、滤镜，未支持项返回错误码）；下载一个含中文的开源 TrueType 字体（首选 LXGW WenKai 或 Noto Sans SC 的 TTF/glyf 版，cmap fmt4 可覆盖 BMP 汉字）保存到 `resource/` 作为测试资产；下载失败则回退复制系统 DejaVuSans.ttf 并在报告中说明。

**需求 2 答复口径**：HubImage 像素存储维持"按 format 存原始字节"，不改为 HubColor 数组——灰度/RGB 图按 color 存浪费 4 倍内存，编解码按字节流零转换；对外统一以 HubColor 读写（现有 `hub_image_pixel_color/set_pixel_color`），RGBA 目标内部走打包 U32 直写快路径。

## 语言硬约束（实现时必须遵守）

- 无浮点、无复合赋值、无 `~`（用 `x ^ 0xFF`）、无 for/while（只有 `loop`+`break/continue`、`when/else when/else`）、零隐式转换（`as`）
- 无数组字面量；连续内存用 `Ptr+ptr_add` 或 HubSlice（`slice_create(elem_size,cap)`，push 自动扩容）
- view 字段必须显式偏移；结构体传参=拷贝语义（同对象不可同作两实参）；栈 view 地址不逃逸；递归/互递归合法
- HubMap 字符串键（码点转 `hub_string(cp)`），有 iter_first/next；HubDeque 8 字节槽
- 每个 .bs 头部 @title/@layer/@description 注释块；测试 `bin/bshost x.bs --run`，`chk2/P=/F=` 风格，配 `tests/expected/<name>.out` 进门禁，`bash tests/run.sh <filter>` 过滤运行

几何统一约定：像素坐标 I32、x 右增 y 下增；路径顶点用 1/256 定点（I32）；视口/裁剪为含端点矩形。

## 文件规划

| 文件 | 动作 | 内容 |
|---|---|---|
| `L4-domain/media/hub_color.bs` | 修改 | a) 打包/预乘补丁 |
| `L4-domain/media/hub_path.bs` | 新建 | d) HubPath 容器 + 曲线离散化 + 变换 |
| `L4-domain/media/hub_gfx.bs` | 新建 | c/e/f) HubContext + 扫描线填充内核 + 描边离散化 |
| `L4-domain/media/hub_layer.bs` | 新建 | b) 图层与合成 |
| `L4-domain/media/hub_image_fx.bs` | 新建 | i) 特效/蒙板/平铺/from_buffer |
| `L4-domain/font/hub_ttf.bs` | 新建 | g) TrueType 解析 + 字体/字号/字形三级 LRU |
| `L4-domain/font/hub_font.bs` | 修改 | TTF→位图集桥接 `hub_font_from_ttf` |
| `L4-domain/codec/document/svg.bs` | 新建 | h) SVG 最小子集解析+渲染 |
| `L4-domain/media/hub_render.bs` | 修改 | 兼容壳：旧 API 转调 hub_gfx，trifill/thick_line 原样保留 |
| `resource/`（新目录） | 新增 | 中文字体 ttf |

`L5-pipe/render_pipe.bs` 本次不动（rp_render_media 桩保留）。

## 分模块设计

### a) hub_color.bs 补丁（追加）
- `hub_color_pack_rgba(c)->U32 / unpack`，另 `_bgra/_argb/_abgr` 四组（小端内存字节序为语义，逐字节 `v / 256^n % 256` 拆）；`hub_color_write_bgra / from_ptr_bgra` 等指针版
- `hub_color_premultiply / unpremultiply`（unpre 时 a==0 返全 0，rgb*255/a 钳 255）
- `hub_color_scale_alpha(c, k256)`（layer.opacity / SVG opacity 用）
- `hub_color_blend_premul(src,dst)`：`out = src + dst*(255-sa)/255` 无除法快路径
- 现有 `blend/blend_simple` 保留不改

### b) hub_layer.bs
- `view HubLayer`（SIZE=176）：header@0、img:HubImage@32、ox/oy:I32@152/156、opacity:U8@160、visible:U8@161、blend_mode:U8@162（本期仅 OVER=0）、dirty@163
- `view HubLayerStack`（SIZE=208）：header@0、canvas:HubImage@32、layers:HubSlice@152（8 字节槽存 HubLayer* 堆指针，避免 176B 大元素搬移）
- `hub_layer_create(w,h)`（RGBA 透明黑）、`hub_layers_create/push/pop/set_active/get/free`
- `hub_layers_flatten(stack)`：canvas clear 后自底向上逐像素 `blend(scale_alpha(px,opacity))` 到 canvas，ox/oy 偏移 + 边界交集钳制。全量合成，增量脏区留后续
- `hub_layers_flatten_to(img)` 支持合成到任意外部 RGBA 目标；gfx 的 target 可为层（需求 3：绘制切目标，层间混合在 flatten 时 OVER）

### c) hub_gfx.bs — HubContext（统一绘制原语，需求 4）
- `view HubCtx`（约 SIZE=128）：header@0、target:Ptr@32、target_kind:U8@40（0=HubImage* 1=HubLayer*）、视口 vp_x0/y0/x1/y1:I32@44..56、平移 tx/ty:I32@60/64、缩放 sx256/sy256:I32@68/72（256=1.0）、pen 四通道 U8@76..79、width:I32@88、line_cap@92/line_join@93/fill_rule@94（0=nonzero 1=evenodd）、clip 矩形栈:HubDeque@96（16B 堆矩形指针入 8B 槽）
- API：`hub_ctx_create(target)/free`、`gfx_set_viewport`（钳到 target 尺寸）、`gfx_clip_push/pop`（与视口求交）、`gfx_set_pen/set_width/set_transform/set_fill_rule`
- 原语入口（需求 5）：`gfx_point`、`gfx_line`、`gfx_polyline`、`gfx_fill_rect`（行 memset 快路径）、`gfx_clear(ctx,c)`、`gfx_fill_path`、`gfx_stroke_path`、`gfx_blit(img,x,y,src)`；RGBA 目标内部 `gfx_put_fast` 打包直写 + pen.a<255 时 `hub_color_blend_premul`

### d) hub_path.bs — 曲线离散化
- `view HubPath`（SIZE=72）：pts:HubSlice@0（元素 8B：I32 x,y 定点 1/256；contour 分隔哨兵 `(0x7FFFFFFF,0)`）、closed@64
- `hub_path_create/free/reset`、`path_move_to/line_to/quad_to/cubic_to/close`
- 贝塞尔：de Casteljau 自适应细分（互递归合法），平坦性判据=控制点到首末连线叉积平方 `cross² ≤ tol²·len²`（tol=16/256px），深度上限 8 强制拉直；中点 `(a+b)/2` 定点无漂移
- 圆/椭圆/圆弧：90°弧→三次贝塞尔 κ 定点 `r*36191/65536`，整圆 4 段，任意弧切 ≤90° 段；椭圆=单位圆路径定点缩放；圆角矩形=4 直线+4 圆角
- `path_transform(path, tx,ty,sx256,sy256)`：离散期一次性应用

### e) 描边离散化（hub_gfx 内 `gfx_stroke_path`，需求 5）
- `gfx_isqrt(U64)->U64` 逐位开方（≤32 轮减法，无除法）；真欧氏法向 `(-dy,dx)*hw*256/len`
- 端帽 butt/square/round（round 复用 d 的半圆弧）；接头 miter（叉积解 2×2，平方比较判 miter 超限退化 bevel）/bevel/round
- 整条 path 偏移为**单一轮廓多边形**（左链+帽/接头+右链）交给 fill_path —— 避免逐段四边形在 pen.a<255 时接头二次混合变深
- width≤1 且 butt：退化 Bresenham 快路径

### f) 多边形填充内核（hub_gfx `fill_path`，需求 5/6 共用）
- 扫描线 + AET 环绕数（非耳切）：凹多边形、带孔（反向绕 contour）、自交天然支持；与字形填充零特判复用
- 双倍整数空间：顶点 y×2，像素中心落奇扫描线 `2c+1`，避免分数除法；跳过水平边；交点插入排序合并求 winding；nonzero≠0 或 evenodd 奇偶成段填充
- 视口裁剪：y 钳 [vp_y0,vp_y1]，交点段 x 钳 [vp_x0,vp_x1]（需求 5 的"多边形填充和裁剪"）
- 像素写走 ctx 通道（pen.a<255 混合、=255 直写）；`gfx_fill_tri`=3 点 path 委托本内核

### g) hub_ttf.bs — TrueType + 三级缓存（需求 6/8）
- 大端读取自建 `tt_u16/tt_u32`（`b0*256+b1`）；sfnt 表目录检索 head/cmap/loca/glyf/hmtx/hhea/maxp
- cmap format 4（(3,1)/(0,3)）：endCode 二分→startCode→idRangeOffset；format 12 留二期；loca short(×2)/long 双模式
- glyf 简单字形：numberOfContours/endPts/flags 行程解码/x-y 增量（same/sign 两态）；复合字形：递归分量仅平移+等比缩放近似；hinting 整体跳过
- unitsPerEm→字号缩放 `px = val*size*256/unitsPerEm`（I64 中间量）；二次贝塞尔 on/off-curve（TrueType 隐式 on=相邻 off 中点）→ 复用 d 的 quad 细分 → HubPath → 复用 f 的 fill_path（y 轴翻转统一坐标系，nonzero 自动处理内孔，如 'o'/回字）
- 三级 LRU（tick 时戳 + 超上限线性扫最旧逐出并 free，容量小可接受；entry 内保留键字符串 Ptr 以便从 map 删除）：
  - L1 字体：`let TTF_FONTS: HubMap`（路径键）上限默认 4
  - L2 字号：每字体 `sizes: HubMap`（hub_string(px) 键）上限默认 8
  - L3 字形：每字号 `glyphs: HubMap`（hub_string(cp) 键，值=灰度位图+advance/bearing）上限默认 512
  - `hub_ttf_set_cache_limits(max_fonts, max_sizes, max_glyphs)` 可设限轮动
- API：`hub_ttf_load(path)->Ptr`（hub_file 读原始字节进 HubSlice）、`hub_ttf_glyph(ttf,cp,size)->glyph entry`、`hub_ttf_measure`、`hub_ttf_draw_text(ctx,ttf,size_px,x,y,str)`（UTF-8 码点迭代，行高取 hhea）
- `hub_font.bs` 追加 `hub_font_from_ttf(ttf,size)`：把常用码点字形烘成位图集 HubFont，桥接现有图集接口

### h) codec/document/svg.bs — SVG 最小子集（需求 7）
- 轻量自写扫描器（不强依赖 xml.bs tokenizer）：解析 `<svg>` 内 g/rect/circle/ellipse/line/polyline/polygon/path；样式继承用递归渲染参数栈（fill/stroke/stroke-width/opacity/transform 下传）
- 数字→1/256 定点（整数×256 + 小数 `frac*256/10^n`）；颜色 `#rgb/#rrggbb`/命名色小表/`none`=a0；长度仅支持无单位 px（% 需 viewBox，一期不做）
- path d：`M/m L/l H/h V/v C/c Q/q S/s T/t Z/z`；`A/a` 返回 UNSUPPORTED 错误码
- transform：translate/scale；rotate/skew/matrix 返回 UNSUPPORTED
- 全部形状归一化 HubPath → `gfx_fill_path/gfx_stroke_path`；fill-rule 属性映射 ctx
- 入口 `svg_render(ctx, src: Ptr, len: I32) -> I32`（错误码；未支持元素跳过不中断，致命语法错返 -1）

### i) hub_image_fx.bs（需求 9，hub_image.bs 不动）
- `hub_image_from_buffer(buf,len,w,h,ch,depth,fmt)`（拷贝进像素区）；`hub_image_wrap_buffer`（引用外部堆内存，reserved 字节记 borrow 标志，free 不释放）
- `hub_image_blit(dst,dx,dy,src,sx,sy,w,h)`（含 alpha 混合+边界钳制）、`hub_image_blit_copy`（按行 memcpy 快路径）
- `hub_image_tile(dst,dx,dy,dw,dh,src)`：取模寻源，行内连续段 memcpy 优化
- `hub_image_mask(dst,mask)`（dst.a*mask/255）、`hub_image_blend_masked(base,overlay,mask)`
- `hub_image_opacity / invert(^0xFF) / brightness(delta 钳位) / tint(c,k256)`
- `hub_image_flip(hv) / rot90 / scale_nearest / scale_bilinear`（权重 256 定点）
- `hub_image_scale_bilinear / blur3x3` 放二期（blur 两趟分离核 /9）

### 兼容壳（hub_render.bs）
- 旧签名全部保留；`set_viewport/disable/clip` 同步镜像到进程默认 ctx；`point/line/polyline/bg/fan_triangulate` 转发 gfx 等价实现
- `hub_render_trifill`（唯一带顶点色插值的原语）与 `thick_line` 原实现保留不动，头注释加 "新代码用 hub_gfx"；保证现有 `render_png.out` 门禁输出逐字节不变

## 实施顺序（每阶段独立可测）

1. hub_color 补丁 + 测试
2. hub_gfx：HubCtx + isqrt + fill_path 扫描线内核 + point/line/rect/clear + 测试
3. hub_path：容器 + 贝塞尔/圆/椭圆/圆角 + 测试
4. 描边离散化（cap/join）+ 测试
5. hub_layer + flatten + 测试
6. hub_image_fx + 测试
7. hub_ttf 解析/缓存/字形栅格化 + `hub_font_from_ttf` + 测试（含中文码点）
8. svg.bs + 测试
9. hub_render 兼容壳改造 + 全量回归（`bash tests/run.sh` 全绿）

## 测试（tests/cases/*.bs + tests/expected/*.out 进门禁）

沿用 `chk2`/`P=.. F=..` 风格（参照 render_trifill.bs）、像素断言用 `px(img,x,y,ch)`：

| 用例 | 关键断言 |
|---|---|
| color_pack_flow | 四布局 pack/unpack 回环；premultiply 精确值；blend_premul 与 blend 在 a∈{0,128,255} 一致 |
| gfx_context_flow | 视口钳制、clip_push/pop 恢复、pen 状态回环 |
| gfx_fill_poly | L 形凹多边形内外采样；带孔方形 nonzero/evenodd 对照；越界三角形裁剪后边缘像素 |
| gfx_curves | 贝塞尔端点落点精确；整圆四象限无洞；圆角矩形角外无墨；scale=2 包围盒×2 |
| gfx_stroke | width=5 边界行；正方形四角 miter/bevel 差异；round cap 覆盖；pen.a=128 接头无双深 |
| gfx_layers | 两层 opacity=128 合成通道值；ox/oy 偏移钳边；visible=0 不参与 |
| gfx_image_fx | from_buffer 逐字节回读；tile 2×2 四点取样；mask 半灰→alpha 减半；invert 0x5A→0xA5 |
| ttf_parse_flow | 加载 resource/ 中文字体：unitsPerEm/numGlyphs/cmap ASCII+'中' 非 0、advance>0；缺表错误码 |
| ttf_cache_lru | 上限设 2 时第 3 次请求逐出最旧；hit 刷新改变逐出序 |
| gfx_glyph_flow | 'A' 栅格非空且列对称抽查；'o'/'中' 内孔中心无墨（验证需求 6 复用） |
| svg_render_flow | 三角形 path 填充；rect 圆角；相对命令与绝对等价；stroke-width 生效；A 命令/rotate 返错不崩溃 |

字体下载：`curl -L` 取开源中文 TTF（LXGW WenKai / Noto Sans SC，须 glyf 轮廓）存 `resource/`，记录来源与许可（OFL 允许再分发）。

**验证命令**：`bash tests/run.sh color` / `gfx` / `ttf` / `svg` / `render`（旧用例回归），最终 `bash tests/run.sh` 全量；PNG 冒烟参照 render_png.bs 把 SVG/字形光栅结果 `png_encode` 存 tests/*.png 人工抽查。

## 风险与对策

- bshost 编译器对递归/互递归、view 拷贝语义有坑（bug.md 有先例）→ 每阶段先 `--check` 再小步 `--run`，复杂结构体避免同对象双实参
- HubMap 无按键删除迭代保证 → entry 内保留键字符串 Ptr，逐出时显式 `hub_map_del`
- I32 溢出：叉积/平方比较一律 I64 中间量；坐标钳 ±2^29
- 大字形（中文笔画多）细分后 contour 点数大 → fill_path 交点插入排序 O(k²) 在 k≈百级仍可用；字形经 L3 位图缓存后不重复栅格化
