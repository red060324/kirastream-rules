# KiraStream Rules (`kirastream-rules`)

KiraStream 自有规则索引仓库（兼容 Kazumi XPath / JSON API / 混合规则格式）。

## 维护规则

主干按 scripts/tracked.json 顺序提供目录和规则。时间取固定提交，不依赖工作区时间。正文和目录必须在同一 PR 一起评审。原有六条保留顺序，后续新增追加。上游为 [KazumiRules](https://github.com/Predidit/KazumiRules)，上游版权和 MIT 许可见 [LICENSE.upstream](LICENSE.upstream)。

### 手动维护

由维护者在独立分支手动选择文件，工作流只校验提交内容。没有定时任务、自动同步或机器人 PR。用户在客户端主动检查并选择更新，自定义仓库保持不变。

先确认原始仓库、提交、许可和本地副本无改动。运行 `python3 -B scripts/rules.py --upstream ../upstream --select 名称一 名称二`。此命令只使用本地文件，不选择任何文件时拒绝执行。未选择的来源不自动更新或删除。验证码配置按原样保存，不单独决定是否可安装。

运行 `python3 -B -m unittest discover -s scripts` 和 `python3 -B scripts/rules.py` 核对结果。手工检查变更，再通过普通 PR 同批提交清单、索引、正文、许可和测试证据。上线新版 Android 之前要核对默认地址与镜像的全部文件摘要。

对每个变更的规则提供 evidence/名称.json。新增或更新时 digest 是清单的 local 值，upstream 是固定提交；date、region、client、authorization、search、empty、episode、route、firstFrame 分别填实际日期、地区、客户端、授权依据、正负检索、集数、线路和首帧的脱敏记录。确认失效需要移除旧规则时，使用 `python3 -B scripts/rules.py --remove 名称`，并在 evidence/名称.json 记录 `action: "remove"`、原规则 digest、date、region、client、authorization 与失效原因 reason。运行 `python3 -B scripts/rules.py --base ../baseline` 对照最新主干副本。程序校验记录是否齐全，维护者核实内容真实性和站点独立性。缺授权、未验证、校验失败时保留旧版。

出现故障时暂停发布。用已验证内容准备更高的修订版本，更新清单的 local 和 lastUpdate，保留 accepted 记录上游值。手工修复后用 build 重新生成目录并同批复核，后续遇到上游改动需人工解除分叉。

## KiraStream 客户端默认订阅地址

```text
https://raw.githubusercontent.com/red060324/kirastream-rules/main/index.json
```

客户端开启「规则仓库镜像加速」后，会自动按 `gh-proxy.org` -> `ghfast.top` -> `GitHub 直连` 顺序多镜像容灾拉取。
