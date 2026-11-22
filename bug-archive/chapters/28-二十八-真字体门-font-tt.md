# 二十八、真字体门 `font_ttf`：cmap 的错只有真实字体能照出来（2026-09-24 会话）

（只读归档副本；正本 bug.md）

G1～G5 的门禁此前一律用**程序化轮廓**（方环 / 圆环），从没加载过一个真实 `.ttf`。
把仓库里的 `resource/LXGWWenKai-Regular.ttf`（18 MB、36548 glyph、upem 1000）接进门禁，
一次照出四处。

1. **`idRangeOffset` 的基准算错**。规范里它是**相对本条 idRangeOffset 条目自身地址**的
   字节偏移；旧代码按「相对 `glyphIdArray` 起点」算，两者差 `segCountX2 - 2j` 字节 ——
   只有正中间那一段碰巧对上。后果是凡走 glyphIdArray 的码点全查错，走 idDelta 的倒是对的：
   `A`(gid 36，delta 路径) 正常，`汉`(gid 10401，array 路径) 错。
   **变异检验**：把那一行换回旧公式 → `F300 F605 P=36 F=2`，门禁确实咬得住。
2. **endCode 有两种真实布局**。规范写作紧随 `segCountX2`（子表内 +8），而实测 LXGW 与
   DejaVu 都在其后多带一组二分查找表头（searchRange / entryCount / rangeShift，共 6 字节），
   endCode 落在 +14。判据取「末段 endCode 必为 0xFFFF」这一哨兵：认错基址不会崩，
   只会整个 cmap 查不出字 —— 这种「安静地一律返回 0」的失败最难定位，所以两种都试。
3. **非 BMP 完全没实现**。format 12 是 CJK 扩展 B 以上、区段符号一类码点唯一的来源，
   `U+1D300`、`U+1F210` 此前一律返回 0。补 `_tt_cmap12_lookup`（组三元组二分），
   分工写死：BMP 先 format 4、miss 再问 format 12（有的字体 4 只覆盖半个 BMP）；
   超出 BMP 只可能由 12 答。
4. **字体字节可越界读**。`_tt_u8` 原先无条件下标；表里的偏移一旦被截断或恶意构造，
   就读到 `HubSlice` 之外。现在越界回 0 —— `_tt_be16`/`_tt_be32` 都从它长出来，一处收口。

**记下没做的**：复合字形（`numberOfContours < 0`）不展开，只回空轮廓带前进量，
LXGW 里不少部件字是复合的，这一格还欠着；字距调整（kerning）本库字体放在 GPOS，
移植 `kern` 表对它没有意义，GPOS 查表是另一件大事。

期望值出处：`resource/LXGWWenKai-Regular.ttf` 按 OpenType 规范用 python 独立解析
（cmap 4/12、loca、glyf、hmtx）得出，不是从被测程序输出反推；`bin/bscc` 与 `bin/bshost`
跑出同一份 `P=43 F=0`。文档同步：`hub_truetype.bs` 头部改写（cmap 覆盖面、两种 endCode
布局、边界检查、复合字形边界、推荐走 `hub_font_render` 的定点路），
`L4-domain/README.md` 的 media/font 两行补齐真实模块。
