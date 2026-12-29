# 海克斯大乱斗助手

适用于 Windows 10 / 11 x64 国服简体中文界面。选人时在可选英雄旁显示胜率，局内识别海克斯选项，按画面顺序显示推荐和核心装备。操作由玩家自己完成。

![选人预览，标记可选英雄中的国服胜率最高者](docs/champion-select.png)

![局内预览，按卡片位置给出海克斯选择参考](docs/in-game.png)

## 使用

拿到免安装版 ZIP 后，先全部解压，双击 `海克斯大乱斗助手.exe`。打开「选人预览」和「全屏预览」即可检查显示效果，按 Esc 退出预览。保留「选人胜率」和「局内悬浮」勾选，可将主窗口最小化。

- 游戏建议使用无边框模式，分辨率与桌面一致。独占全屏可能导致悬浮层不可见。
- 在游戏或选人窗口按 **Ctrl + Alt + H** 暂停并隐藏，再按一次恢复。
- 英雄未同步时可手动选中并锁定。卡牌识别位置有偏差时，使用「校准」导入完整游戏截图。
- [图文手册](docs/使用手册.html) 可下载后用浏览器离线打开。GitHub 的「Download ZIP」下载的是源码，编译方法见下文。

![主窗口，展示数据来源、海克斯统计和核心装备](docs/assistant.png)

## 装备窗

![本机装备窗示例](docs/equipment.png)

对局中按 Ctrl + Alt + E 开关独立装备窗。拖动标题栏左侧的英雄名称即可移动，锁定、折叠、关闭均可直接点击。位置已锁时先点「解锁」。装备列表默认穿透，点「选装」后可点行锁定路线或滚轮缩放，点「完成」恢复穿透。也可按住 Alt 临时操作。全屏预览可试用 30 秒，主界面「装备设置」可调整透明度和重置位置。选牌时自动收为一行。关闭装备窗不影响原有的英雄与核心装备条。

每行展示核心三件的胜率、出场率和局数，后三件依据英雄单件统计推算（包括适用的鞋子）。相同装备集合去重，核心路线不足三套时标记补装变体为「备选」。评分不是六件套胜率。核心和单件分别按 65% 平滑胜率、25% 出场率平方根、10% 样本可信度打分，平滑先验为英雄基础胜率，权重 1000 局。路线总分核心占 80%，后三件均分占 20%。版本不匹配时回退核心推荐。

使用 `python tools/index_items.py 素材目录` 可从同版 champion.json 及 aramhex-data 的 hero_items、hero_item_holdings、equipment_heroes、equipment_recommendation_heroes 四份 JSON 重建索引。装备图标来自腾讯游戏素材 CDN（见 item_metadata.json），权利归原权利人所有。

「已购」通过只读本地接口检查当前英雄物品栏。标记已购、下一件、可合成散件和冲突装备。购买或卖出后更新优先路线，点「选装」后点击某行可锁定路线，再点取消。不可用时退回静态推荐。物品栏数据仅在内存处理。

「联动」使用已确认的海克斯调整装备参考分。命运之武器首件参考使用同版本 hero_augment_items.json 统计（重建索引时也需提供此文件）。升级目标与属性偏好采用规则加分，不修改统计胜率。锁定路线后维持原有搭配，取消锁定后重新计算。

## 本局已选

进入游戏后，海克斯标题稳定显示时（或消失后 8 秒内）按 Ctrl + Alt + 1 至 4，按画面从左到右记录**实际获得**的选项。Ctrl + Alt + 0 撤销最后一项。关闭「组合胜率」可恢复原来的单项显示。

首次记录后按需查询当前英雄的 [ARAMKit](https://aramkit.cn/zh-CN/champions) 组合榜，按版本与英雄在本机缓存。AK 双选表示同英雄同时持有两项的历史胜率，不区分顺序。未收录或断网时保留单项推荐。多项分别展示，无法据此推算完整多项胜率。

「推测已选」只在前台观察已识别卡片主体上的鼠标点击，并等待连续两次选项消失。跳过模糊读数、刷新和超时，不能保证识别所有点击。可用上述热键纠正或撤销。推测结果不改变排序。手动确认后可勾选「组合排序」，仅当所有选项与已选项均有配对数据时，综合国服平滑胜率（70%）和 AK 配对均值（30%）排序，仍分别展示来源。

## 本机战绩与完整组合

可在「本机战绩」打开持久记录，默认关闭。无需开启存储即可确认、撤销或补记本局的海克斯。开启后以 SQLite 存储首次记录时间、随机本机编号、数据版本、英雄、选择顺序、确认状态与胜负。文件位于 `%LOCALAPPDATA%\HexAssistant\matches.sqlite3`，不含玩家身份、战绩明细以外的客户端数据或截图。关闭开关停止自动写入与查询，已保存的记录保留。

助手只在游戏前台尝试读取本局结束事件。若结算太快、接口未返回结果或退出助手，请从最近记录中选中该局，核实顺序后手动补录胜负。重启助手、重连或改变手动锁定的英雄可能拆分记录，未完整记录的局不要确认。只有已确认且有胜负的其他对局计入本机统计。按同数据版本、同英雄和相同的已记顺序筛选，分别统计紧接着选各候选项的胜局和场次。少于 30 场提示小样本。未命中就只展示已有来源，不影响国服排序。

「经典模式」关闭本次运行的新增功能，并关闭本机持久记录。重新启动会恢复增强功能的默认开关，本机持久记录需自行重新打开。

## 数据和推荐

初始数据为 16.24 常规模式，覆盖 173 位英雄、238 个海克斯。各来源单独展示，点击「更新榜单」可尝试获取新数据。网站布局、游戏版本、窗口比例和动画均可能影响结果。

| 来源 | 用途 |
| --- | --- |
| [国服统计 aramhex-data](https://github.com/czgreat/aramhex-data) | 英雄胜率、海克斯胜场与场次、核心装备组合 |
| [ARAMKit](https://aramkit.cn/zh-CN/champions) | 英雄胜率与排名，可按需读取装备和海克斯详情 |
| [OP.GG ARAM Mayhem](https://op.gg/lol/modes/aram-mayhem) | 全球梯队与排名，可按需读取出装和海克斯详情 |
| [OP.GG Brawl](https://op.gg/lol/modes/brawl) | 独立模式的分组，单独列出 |

选人高亮依据已识别选项中的国服胜率。海克斯排序采用 `(该组合胜场 + 300 × 英雄基础胜率) / (该组合场次 + 300)`，减少小样本波动。原始胜率与场次同时显示。装备统计受成装时间和局势影响，推荐不考虑个人熟练度和阵容。

## 本地运行与构建

使用包含 Tcl/Tk 的 Windows x64 Python 3.12，在仓库根目录执行以下 PowerShell 命令。离线识别模型、字体和头像索引已随源码提供。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -X utf8 src/assistant.py
```

如只需运行源码，可安装 `requirements.txt`。关闭助手后执行以下命令验证并生成免安装版。

```powershell
.\.venv\Scripts\python.exe -X utf8 src/assistant.py --self-test --bundled-font
.\.venv\Scripts\python.exe -X utf8 tools/build.py
```

构建脚本运行 PyInstaller，将 EXE、快速说明、图文手册与第三方许可打包，在临时目录解压并用空白用户目录重新自测。成功后 ZIP 位于 `dist/`。自测成功时退出码为 0。以下测试应在有可见桌面的 Windows 环境中运行，部分测试会短暂显示模拟窗口。

```powershell
.\.venv\Scripts\python.exe -X utf8 src/test_combos.py
.\.venv\Scripts\python.exe -X utf8 src/test_routes.py
.\.venv\Scripts\python.exe -X utf8 src/test_inventory.py
.\.venv\Scripts\python.exe -X utf8 src/test_history.py
.\.venv\Scripts\python.exe -X utf8 src/test_gear.py
.\.venv\Scripts\python.exe -X utf8 src/test_panel_input.py
.\.venv\Scripts\python.exe -X utf8 src/test_ui.py
.\.venv\Scripts\python.exe -X utf8 src/test_picks.py
.\.venv\Scripts\python.exe -X utf8 src/test_live.py
.\.venv\Scripts\python.exe -X utf8 src/test_fullscreen.py
```

## 代码和资源

- `src/assistant.py` 为界面入口。`engine.py` 与 `sites.py` 负责统计、排序及外部网站解析。
- `live.py` 协调选人、对局和预览。`picks.py` 负责头像和英雄称号匹配。`vision.py` 与 `localocr.py` 识别海克斯。`hud.py` 和 `native.py` 负责绘制、窗口定位和取图。
- `src/build_portraits.py` 可从 Data Dragon 的 `champion.json`、精灵图和可选的 CommunityDragon 头像重建索引，参数为素材目录。格式见脚本开头。
- `tools/makefont.py` 可用 FontTools 从 Noto Sans CJK SC Regular 生成改名后的字体子集，参数为原始 OTF 路径。

识别在本机完成。助手读取前台游戏窗口的指定区域，或玩家手动导入的截图。对局内通过 Riot [Live Client Data API](https://developer.riotgames.com/docs/lol#live-client-data-api) 的本机端口 2999 匹配当前英雄。程序不上传截图，不自动点击，不注入游戏。网站详情和数据更新需要联网。免安装版缓存与校准文件位于 `%LOCALAPPDATA%\HexAssistant`，源码运行时数据更新写入 `src/data`。

## 致谢与贡献

选人坐标、头像匹配思路和海克斯布局参考 [czgreat/aramhex](https://github.com/czgreat/aramhex/tree/85281b203e6122e14311ce0cd6ee25181c618c3f)。国服数据来自 czgreat 的 aramhex-data，采用 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)，请保留署名及许可，仅限非商业使用。识别模型为 RapidOCR 提供的 PP-OCRv4，推理由 ONNX Runtime 执行。头像来源为 Riot Data Dragon 和 CommunityDragon。

详见[第三方许可](docs/第三方许可.txt)。本项目为非官方玩家工具，与 Riot Games 和腾讯无隶属关系。第三方资源各自的许可不适用于整个项目。

欢迎从功能分支或 fork 提交面向 `master` 的 Pull Request。请说明修改内容、验证步骤及适用分辨率。涉及界面时请使用不含个人信息的截图。合并需要仓库所有者审核。
