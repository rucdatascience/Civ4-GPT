# 代码与构建来源

本项目基于 [noreff/civai](https://github.com/noreff/civai)。原项目实现了允许大语言模型接管文明的游戏引擎补丁、按文明视野导出状态的桥接层、事件回调和行动接口。原始函数和文件名中的 Claude 来自该项目。

这里提供 Windows 构建与安装、Codex 控制器、游戏席位选择、外交与还价、对局记忆与用量统计、侦察路线复用、出局终止和相应的差异文件及测试。未将原作源码整体重新发布，也未给上游代码重新指定许可证。各依赖的权利与使用条款由其各自来源决定。

| 构建输入 | 固定版本 | 用途 |
| --- | --- | --- |
| [noreff/civai](https://github.com/noreff/civai/tree/a2a64bbd19b1eb4f95aaef1fe56473b1c90312c9) | `a2a64bb` | CIVAI 引擎补丁及模组基础文件 |
| [FinalFrontierPlus/CvGameCoreDLL](https://github.com/FinalFrontierPlus/CvGameCoreDLL/tree/5f45fed689f750c42ae3ea1facea6af64f56293a) | `5f45fed` | BtS 3.19 SDK、Boost 与 Python 头文件及导入库 |
| [f1rpo/BtSGameCoreDLLDepends](https://github.com/f1rpo/BtSGameCoreDLLDepends/tree/26746eaf91d036bdb9835a43f6d1ca1cce405e85) | `26746ea` | 社区存档的 VC++ 2003 SP1 与 Windows SDK 6.0 构建环境 |

## 从源码构建

在 Windows 上安装 Node.js 24。先阅读 [固定提交和 ZIP 摘要](../scripts/sources.json) 与 [下载和组装代码](../scripts/assemble.mjs)。安装过程将运行第三方存档中的旧编译器和链接器。摘要能验证下载内容与所选版本相同，不能证明工具没有风险。只在信任这些来源并接受相应条款时执行，使用普通用户权限。

```powershell
node .\scripts\build.mjs "$env:TEMP\Civ4-GPT-build"
```

这个命令只在指定目录生成缓存、工作区和 `build-xxxxxx\dist\CIVAI`，不会安装或启动游戏。每次构建使用新工作区。旧版链接器会写入时间等信息，比较重建结果时应对照源码，DLL 文件摘要可能不同。

1. Windows 自带的 curl 和 tar 获取并校验固定归档。检查失败就停止。不要关闭证书验证或随意更改摘要。GitHub 重新打包归档也可能触发校验失败，须重新审查来源。
2. 逐段核对并应用上游引擎补丁。用 [变更清单](../changes/index.json) 验证改动前后的内容。每个 `.changes` 段头 `@@ 起点 删除数 插入数 @@` 中的起点是原文件从零开始的行偏移，随后仅包含插入的行。按 LF 规范化换行，保留原字节编码。
3. 用 [编译脚本](../scripts/compile.mjs) 生成模组专用 x86 DLL。运行时只需要游戏、模组及本机 Node 和 Codex，玩家无需另装 Python。

## 回归检查

```powershell
node --test model-runner/*.test.mjs scripts/*.test.mjs
node .\windows-setup\check-launcher.mjs
```

若 PowerShell 未展开通配符，可直接运行 `node --test`。游戏桥接层测试可在 Windows 上利用正版 BtS 附带的 Python 2.4。在下面的命令中填入实际目录，前者包含游戏 EXE，后者包含新生成的 CIVAI.ini。

```powershell
.\game-plugin\verify-python24.ps1 -GameDirectory $gameDir -ModDirectory $modDir
```

本项目是非官方单人模组，未获 Firaxis、2K、Take-Two、OpenAI 或上游项目的官方背书。游戏商标和素材归其各自权利人所有。
