# DWG 命令与制图速查

路径均相对本技能根目录。实际操作前先读[入口中的文件保护和授权要求](../SKILL.md)。示例的图名、图层、句柄、数值及样式仅作说明，按当前图纸和单位替换。命令示例用 Bash 语法，在 PowerShell 中可将带引号的 LISP 表达式写入独立 UTF-8 文件，再以 `--file` 传给 `run`。

| Engine | Can do |
|---|---|
| **Full AutoCAD 2024+** (default) | Everything below, plus `--dyn`: NETLOAD `dynblock.dll` → dynamic-block states/parameters, table API, xref paths |
| AutoCAD LT 2024+ | Plain AutoLISP (entget / entmod / entmake / command). No .NET, so no dynamic-block parameters and no table API — use the DXF route for tables |

Don't drive a live AutoCAD through COM / an MCP: if AutoCAD isn't open it spawns an empty window that sits
busy; if it is open, COM is rejected the moment the user is inside a command.

## Tools

`scripts/core.py` writes the `.scr`, loads the LISP library, starts the process and filters the output:

```bash
S="./scripts"   # run from the skill root
python "$S/core.py" info    "C:/path/A-101.dwg"                        # version, units, layout names, entity counts, xref status
python "$S/core.py" survey  "C:/path/A-101.dwg" --type MULTILEADER --out C:/tmp/ml.txt   # entity list with handles
python "$S/core.py" run     "C:/path/A-101.dwg" --readonly --cmd '(princ (ml-get-attr "97753" "TAG"))'   # dry run
python "$S/core.py" run     "C:/path/A-101.dwg" --save --file edits.lsp.txt        # real edit: timestamped backup, then QSAVE
python "$S/core.py" run     "C:/path/A-101.dwg" --save --dyn --file x.lsp.txt     # + dynblock.dll (full AutoCAD)
python "$S/core.py" plot    "C:/path/A-101.dwg" --layout "A-101 FLOOR PLAN" --pre '(freeze-off-layers)' --out C:/tmp/A-101.pdf
python "$S/core.py" dxf     "C:/path/A-101.dwg" --out C:/tmp/A-101.dxf             # DXFOUT for ezdxf / dxf_table.py
python "$S/core.py" ctb     "C:/path/A-101.dwg"                                    # plot style per layout + what's installed
python "$S/core.py" exe                                                            # which accoreconsole will be used
```

每次调用都在临时目录中运行，结束后清理本次工作文件。只有 `run --save` 直接打开原图。即使省略 `--readonly`，普通 `run` 也只打开副本。原图仍可能有绝对路径的外部依赖，临时目录不能限制任意 LISP 访问其他文件。仅接受已核对的 `--cmd`、`--file`、`--pre`，不要让它们另存、清理现场或改变安全设置。

原位保存默认在源图旁创建时间戳备份。只有用户明确要求这次不为指定 DWG 建备份，才可在 `run --save` 中使用 `--no-backup`。该参数不会清理旧文件。

`survey` 导出 UTF-8 明细。无论使用支持 [UTF-8 文件写入](https://help.autodesk.com/cloudhelp/2024/ENU/AutoCAD-AutoLISP-Reference/files/GUID-089A323F-21FF-4337-99A9-375758E23BA4.htm) 的引擎还是本机旧代码页，都要核对中文图层和文字。未指定输出时会在临时目录的 cadcore 下生成独立明细，并打印路径。显式指定的明细、PDF、DXF、预览图和合并结果使用新文件名，已有文件保留。中断后先检查已有产物。

`survey` prints one entity per row: `handle|type|layer|space|xmin,ymin,xmax,ymax|name|attrs|text`.
**The handle is the key for every edit** — survey first, never guess.

`lisp/lib.lsp` (always loaded):

| Function | Does |
|---|---|
| `(set-text h "new")` | TEXT / MTEXT content |
| `(get-insert-attr h "TAG")` `(set-insert-attr h "TAG" "val")` | block-reference attributes (title blocks, door/room tags) |
| `(ml-get-attr h "TAG")` `(ml-set-attr h "TAG" "val")` | attributes of a block inside a multileader (keynote bubbles) |
| `(ml-set-text h "txt")` | multileader MTEXT |
| `(del-handle h)` `(move-handle h dx dy)` `(set-layer h "L")` `(set-color h 1)` | delete / move / relayer / recolor |
| `(ensure-layer "L" color)` `(layer-onoff "L" nil)` `(layer-freeze "L")` `(freeze-off-layers)` | layers |
| `(ensure-review-layer "Z-REVIEW" 6)` `(review-box …)` `(review-note …)` | non-plotting review layer marking each change |
| `(hl-get h 8)` `(hl-set-group h 1 "x" T)` | raw DXF group read/write for anything else |

Other LISP files (`(load "<skill>/lisp/x.lsp")`): `census.lsp` `(text-census)` text-style census ·
`mlclone.lsp` `(ml-clone src dx dy ax ay "txt")` copy a note · `mlarrow.lsp` `(ml-arrow h ax ay)` pin an
arrowhead · `mtedit.lsp` `mt-get`/`mt-put`/`(BR)` long MTEXT · `revcloud.lsp` `revpoly`/`revcloud`/`cloudtag`/`find-clouds` revision clouds + deltas.

For project-specific helpers, use a separate local file with entget / entmod / entmake / entdel / `(command …)`.
**No `vla-*` / `vlax-*`**: accoreconsole has no ActiveX; those calls fail silently.

## 外参映射

读副本时先用 `info` 核对外参块名、保存路径和解析状态。同盘且目录关系未变，用 `--xref` 指定相对于源 DWG 的文件。跨盘或来源目录不同，用 `--xref-map` 将经核实的文件复制到副本所需的位置。第一个参数是图中保存的相对路径，第二个参数是实际文件，建议写绝对路径。

```powershell
python scripts/core.py info "C:/work/plan.dwg" --xref "../refs/base.dwg" --xref-map "logos/title.png" "D:/assets/title.png"
python scripts/core.py ctb "C:/work/plan.dwg" --xref "../refs/base.dwg" --xref-map "logos/title.png" "D:/assets/title.png"
```

两种参数都可重复，后续隔离命令带上相同依赖。只复制指定文件，不改图内绝对引用。核对实际使用的图框、图像和字体。原位保存按原图的依赖路径解析，不接收这两种参数。若原图仍缺依赖，先解决源图路径问题。

外参的 [BLOCK 解析标志](https://help.autodesk.com/view/ACD/2025/ENU/?guid=GUID-66D32572-005A-4E23-8B8B-8726E8C14302) 无法单独证明有意卸载。遇到 `NOT-resolved`，先核对源图外参管理器和项目要求。只有核实确已卸载、用户要求保持卸载且确认本次图纸可以省略时，才在 `ctb` 和 `plot` 分别追加 `--confirmed-unloaded "完整外参块名"`。逐项列入交付说明。拼错、状态变为已加载或还有其他未解析项时停止出图，禁止通配放行。

## 本机工具定位

先运行 `python scripts/core.py exe` 核对控制台路径和许可。脚本搜索 Autodesk 常用安装目录。非标准安装可参照 [配置样例](../cadcore.example.json) 在技能根目录维护本机的 `cadcore.json`，用正斜杠填写 `accoreconsole` 的候选绝对路径。已有配置原地修正。本机配置及其备份不提交。默认优先正式版和较新年份，配置 `prefer_lt` 或加 `--lt` 可优先查找 LT。使用 `--dyn` 前检查[插件版本与构建要求](../dotnet/dynblock/README.md)，公开仓库仅提供插件源代码。先按安装的 AutoCAD 版本编译，确认得到 `dotnet/dynblock/bin/dynblock.dll` 再调用。

用已知样图副本运行 `python scripts/core.py info "C:/work/sample.dwg" -v`。核实 `HL-LIB LOADED`、中文布局名、`XREF-CHECK-DONE` 和 `HL-COMMANDS-DONE`。辅助库未就绪时不会启动修改和保存脚本。命令已启动但缺少结束标记时，先读回图纸再判断结果。生成的 `.scr` 使用带 BOM 的 UTF-8 和 CRLF。先排除路径乱码，再查 [SECURELOAD](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT/files/GUID-541566C6-2738-49DD-87C3-C1490E924A02.htm) 和 [TRUSTEDPATHS](https://help.autodesk.com/view/ACD/2025/ENU/?guid=GUID-2FB4611D-F141-48D5-9B6E-460EB59351AF)。基础脚本核对 `cad-edit/lisp/` 中的 `lib.lsp`，仅在需要动态块时再核对 `cad-edit/dotnet/dynblock/bin/` 中的 DLL。加载受阻就停止写入，按本机管理要求使用已审核且受保护的专用目录。不要信任整个项目或临时目录，不自动改安全设置。

根据需要核对本地 Python 包。PDF 复核与合并使用 PyMuPDF，图像数值比较可能需要 NumPy，DXF 核对使用 ezdxf。默认 PDF 驱动为 `DWG To PDF.pc3`，可用 `--device` 指定。CTB/STB 按布局检查，缺失的样式文件可通过 STYLESMANAGER 定位安装目录。

## 家具排布示例

仅在要求逐件可编辑的家具平面图中参考，不是已确认的通用制图偏好。可按项目分类图层组织独立组或块，检查门扇扫掠和通行净宽。平面图中物件轮廓落在桌面范围内，只能说明平面投影关系。实体接触和承托需另有标高、剖面或三维证据。

## Engine and entity troubleshooting

**Engine & scripts**
- Paths ≤ 240 chars, written `C:/…` with forward slashes. Longer or `/c/…` → `Improper drawing name, ErrorStatus=360`.
  The loader and command files go under the system temp directory in cadcore.
- `.scr` must be CRLF (core.py writes it that way). If you call accoreconsole by hand from Git Bash, set `MSYS_NO_PATHCONV=1` so `/i` and `/s` aren't rewritten as paths. Use only verified helpers from trusted locations. Leave the local script-loading policy in place.
- Script lines longer than ~2000 chars get truncated (you see `((((_>` prompts): put long code in a `.lsp` and `(load …)` it.
- A script that hangs is almost always a command waiting for an answer you didn't give. core.py kills it at the timeout; rerun with `-v` to see the prompt.
- `(setvar "OSMODE" 0)` first — running object snaps pull scripted points onto nearby lines.
- `(command "_.EXPLODE" en)` ends by itself; an extra `""` repeats the last command and the script stalls.
- entdel / MOVE only work in the **current space**: `(setvar "CTAB" "Model")` or switch to the layout first.
  `(command "_.PSPACE")` before a paper-space `-INSERT` (entmake'd paper-space blocks may not plot).
- With a UCS active, command points are UCS points: `(command "_.UCS" "_W")` first, restore after.
- With `run --cmd … --file …`, command lines run before the file. For authorized in-place edits, let `--save` handle QSAVE.
- Each run is a fresh process. Check for saved drawing and profile settings before and after edits.
- The per-job directory holds the scripts and engine working files. Existing `ErrorReports` and `plot.log` in the source directory are left alone by the wrapper.
- LISP variables are case-insensitive (`d` and `D` are the same symbol). No inline `;` comments in script files; use `(chr 59)` for a literal `;` in strings.
- Backslashes: build `\P`, `\f`, `\X`, `\W` in MTEXT/DIMPOST with `(chr 92)`. Shell and Python layers eat backslashes and
  LISP drops unknown escapes, so `\P` ends up printed as a letter P. Inch marks inside LISP strings are `\"`; grep the generated file before running.

**Entities**
- Multileader attributes are not in the ATTRIB chain; they're in the MLEADER's own 330/302 pairs. lib handles both.
- Multi-line attributes (`101 Embedded Object`): change **every** code-1 value including the embedded MTEXT copy, otherwise the old tail remains.
- `move-handle` on a multileader moves the arrowhead too; pin it back with `ml-arrow`. New notes: `ml-clone` an existing one (same style, mask, frame).
- A keynote usually exists as several unrelated entities (bubble on the plan, bubble in the legend, legend text); change all of them.
- Compare text **by position**, never by counting strings (counting once mistook 20 legitimate "TYP." for extras).
- Annotative dims/mleaders: set `CANNOSCALE` before creating them or they come out at 1:1 (invisible).
- Radius dimension by entmake: DIMENSION 70=164, 10=center, 15=point on arc, 11=text position; `-DIMSTYLE` / setvar DIM* in scripts get refused.
- Block definitions: entmake BLOCK/ENDBLK with bare geometry; hidden lines need an explicit linetype (group 6).
- `-INSERT` of a whole DWG can rescale imported block definitions by 1/25.4 while nested inserts keep their scale — explode to bare geometry in an intermediate file, or fix scales afterwards and measure with ezdxf.
- Xref copies: entmake an INSERT (`-INSERT` refuses xref names), then `(command "_.XCLIP" (entlast) "" "_N" "_R" p1 p2)`.
- Don't use `-XREF _P` (its path prompt chokes on spaces); use `(xrefpath name path)` from dynblock.dll.
- Blocks with -Z extrusion (ARC/SPLINE from mirrored content): flatten with `ezdxf.path.make_path(e).flattening()` before copying, or mirroring/offsets go wrong.
- Break lines: copy the office's existing break-line block and scale it; on the cut side nothing continues (walls, hidden lines, hatch all stop).

**DXF round trips**
- Reopening a DXF and SAVEAS-ing to DWG loses xref layer overrides (VISRETAIN) if the xrefs don't resolve: put the DXF in the DWG's folder (relative xref paths), or restore layer 62/70/6 afterwards.
- Viewport view changes (entmod 12/40/41/45) are refused in the console: COPY a viewport, `core.py dxf`, edit that VIEWPORT's 10/20/40/41/45/12/22 in the DXF, SAVEAS back. Image xrefs (logos in the title block) need their folder next to the DXF too.
- ezdxf helpers with a `color=7` default **override** your color: `add_hatch(color=7, …)`, `set_solid_fill(color=7)`.
  Order: `h = msp.add_hatch(dxfattribs={"layer": L}); h.set_solid_fill(); h.dxf.color = 256` — and verify after saving to DWG.
- **Never load/save a DXF that contains tables with ezdxf** (it drops table content). See [table-edit](table-edit.md).

**PDF**
- `-PDFIMPORT` returns 0 objects in the console (LT and full). Instead: PyMuPDF `page.get_drawings()` → one LWPOLYLINE per path via entmake; map grey fills to hatch layers; white masks → WIPEOUT. Raster stamps can't be converted — redraw.
- Stamp-style PDF markups are not FreeText annotations; `page.annots()` misses their text. Render the page and look.

## Dynamic blocks (full AutoCAD, `--dyn`)

- `(dynget h)` properties, `(dynallowed h "Visibility1")` allowed states, `(dynset h "Visibility1" "State")`, numbers for distances/angles/flips.
- After a state switch, ATTRIB positions don't follow — entmod their 10/11 points and fill them.
- Editing a **definition**: walk `(tblobjname "BLOCK" name)` with entnext, entmod the geometry, then `(dynupdate name)`
  to rebuild all `*U` representations. `dynupdate`/`dynreset` reset ATTRIB positions — re-apply moves afterwards.
- Test complex definition changes on an isolated working copy with resolved xrefs and check the plot before authorized edits.
- On LT there is no way to set parameters: ask the user to switch one instance in AutoCAD and copy it. Don't substitute a different block.

## Tables / schedules

See **[table-edit](table-edit.md)**: dynblock.dll `tbl*` functions on full AutoCAD (preferred), DXF surgery
(`scripts/dxf_table.py`, `scripts/table_rowedit.py`) as the LT fallback.

## Plotting & sets

只印指定布局时逐页调用。先核对完整布局名和样式，使用本次新建的空输出目录。下例从 `cad-edit` 目录运行，将图名和布局名替换为现场值。

```powershell
python scripts/core.py ctb "C:/work/plan.dwg"
python scripts/core.py plot "C:/work/plan.dwg" --layout "01 总平面" --pre '(freeze-off-layers)' --outdir "C:/work/plots"
python scripts/core.py plot "C:/work/plan.dwg" --layout "02 首层平面" --pre '(freeze-off-layers)' --outdir "C:/work/plots"
```

每页检查实际输出和状态后再进行下一页。仅当用户要全部图纸空间布局时才改用 `--all --outdir "C:/work/plots"`。不要把同一个 `--out` 用于多页。

- 打印前按[出图约定](../SKILL.md)核对样式。沿用布局样式可直接 `plot`。用户指定不同样式时用 `--ctb`，脚本在副本写入并读回布局样式后才打印。仅在用户明确允许缺失样式时用 `--allow-missing-ctb`。

- `--layout` 使用 `ctb` 列出的完整布局名。未解析项按[外参映射](#外参映射)逐项核对。
- 关闭的图层可能作为隐藏内容写入 PDF，合并时又变得可见。将 `--pre '(freeze-off-layers)'` 放在最后，脚本也会在缺省时补上。它在副本中读取 [LAYER 关闭和冻结标志](https://help.autodesk.com/view/ACD/2025/ENU/?guid=GUID-D94802B0-8BE8-4AC9-8054-17197688AFDB)。因[当前层无法直接冻结](https://help.autodesk.com/view/ACD/2025/ENU/?guid=GUID-2C75A883-10CA-4B6C-96AC-BCD7A7794614)，必要时先切换到可用图层，再逐层读回。未确认冻结结果时不交付。
- 每套输出先检查文件是否齐全及 PDF 文件头。合并时使用 `python scripts/merge_pdfs.py out.pdf a.pdf b.pdf`，脚本会创建缺失的父目录并保留同名文件，仅在总页数、每页画幅、旋转和低分辨率渲染均与源页一致后写出新文件。若出现 `MISMATCH`，按提示复查对应源页与图层。低分辨率比对不能代替逐页查看细线、文字和比例。
- A line "striking through" a table row may be a paper-space LINE over the viewport — search both spaces.
- Paper coordinates from a plot: PyMuPDF `get_text("words"/"blocks")` with the page rotation matrix → inches; viewport content via the viewport's model window and scale.

## Notes, leaders, text

- **Before creating any text, copy the drawing's own style** — never `Standard`, never from memory.
  `(load ".../census.lsp") (text-census)` prints `TYPE|space|layer|style|height|count`; copy the dominant row for the same kind of thing (same entity type, same space, same layer purpose). Cloning an existing entity and changing the text is safest.
- Leaders never cross. Order a column of notes by arrowhead height (higher target → higher note); at equal height, the target nearer the column goes higher.
- One note, one leader. A note pointing two places becomes two notes.
- Arrowheads land exactly **on the edge** of the thing they name — compute the point from the geometry, zero gap. One object per arrow.
- Leader-to-landing angle is obtuse (arrow heads away from the text). Near-horizontal-but-not-quite leaders look worst: make them horizontal or ≥ 15°.
- Adding words makes notes taller; re-check the note/datum below. Shorten wording rather than add lines; break long lines manually.
- Right column: left-justified (71=1); left column: right-justified (71=3) so text hugs the leader.
- Anything on the sheet a reader could ask "what is that?" about gets a short note: what it is + where to find the spec ("TASK LIGHT (TL), TYP.; SEE LIGHTING SCHEDULE ON A-141").
- More detail for interior elevations and enlarged plans: **[graphic-standard](graphic-standard.md)**.

## Revision clouds

- Copy the office's existing cloud style first (entget one: layer, color, chord length, bulge, calligraphy widths, delta block + scale). Set the `*rc-…*` variables at the top of `lisp/revcloud.lsp` to match, then `revpoly` (any CCW polygon), `revcloud` (rectangle), `cloudtag` (cloud + delta at a corner).
- Baseline = the last **issued, signed** set, not your own later plots.
- Clouds hug the change (tight bounding box + small margin), don't overlap text, symbols, other clouds, or the border. Deleted things aren't clouded. Only-moved-but-unchanged content isn't clouded.
- Delta triangle sits outside the cloud, touching distance, preferably top-right; never on text or lines.
- Find leftovers from previous rounds first with `(find-clouds)` so rounds don't mix.
- Details: [graphic-standard](graphic-standard.md) §13.

## After every edit

Anything you change can push something else: a taller table row shifts the notes below; a 3-line tag now
covers a stair; a longer note overlaps the next. **Re-plot the whole sheet**, crop 200–300 dpi images around
every changed object into a contact sheet, check below/right of anything that grew and around anything that
moved, then look at the full sheet once more.

## Plan poché (wall fill) from base plans

- Fill only cut solid walls; never glass. Pair wall faces using the **union** of both faces' extents (door openings stay open, one-sided gaps get closed); verify every door block lies outside the fill.
- Cut glass out across the **full wall thickness** (the glazing block is often thinner than the wall). Removing fill ≠ deleting lines: the two parallel lines at glazing are the **sill**, keep them (sill layer), trimmed to the glass length.
- After verifying the gap is spurious, choose a distance in drawing units and test a morphological close (`buffer(+6).buffer(-6)`, mitre joins); compare area and openings before and after, using the current drawing units.
- Connected walls = one closed LWPOLYLINE + one SOLID hatch, color BYLAYER.

## Reference

- [graphic-standard](graphic-standard.md) — interior elevation / enlarged plan drafting standard + checklist.
- [table-edit](table-edit.md) — tables and schedules.
- [pdf-align](pdf-align.md) — rolling a DWG back to match a signed PDF (`pdf_posdiff.py`, `pdf_overlay.py`).
