# KiraStream Rules (`kirastream-rules`)

KiraStream 自有规则索引仓库（兼容 Kazumi XPath / JSON API / 混合规则格式）。

## 使用方式

1. 将任意单条规则保存为 `<规则名>.json` 放到本仓库根目录（确保 JSON 内的 `"name"` 字段与文件名一致，例如 `MyRule.json` -> `"name": "MyRule"`）。
2. 提交并推送到 `main` 分支（或直接在 GitHub 网页上 `Add file -> Upload files`）。
3. GitHub Actions (`Build Rules Index`) 会自动校验 JSON 并重新生成根目录的 `index.json`。

## KiraStream 客户端默认订阅地址

```text
https://raw.githubusercontent.com/red060324/kirastream-rules/main/index.json
```

客户端开启「规则仓库镜像加速」后，会自动按 `gh-proxy.org` -> `ghfast.top` -> `GitHub 直连` 顺序多镜像容灾拉取。
