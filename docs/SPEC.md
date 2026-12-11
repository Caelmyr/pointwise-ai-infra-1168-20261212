# 复验操作和档案

工作档由 `--state PATH` 指定。单档只包含一个料厢，每条命令可以在独立的进程运行。成功返回 JSON，`deliver`、`read`、`bundle` 和 `snapshot` 返回字节，失败返回 2 并在标准错误打印原因。

## 输入

`intake` 接收 `name`、`anchor`、`limit` 和 `panels`。每板需有 `id`、`bench` 和 `reference`，标识区分大小写，签名与排序记录原符号。清册有唯一首件和 2 到 32 件随访。整数 `reference` 是完整归档参照，现场的 `measure` 独立记录数值。`batch` 接收 `measurements` 数组，每项 `panel` 和 `loss`，一次全成或全退。确认过的实测只能按相同内容重试。

`install` 接收具名表 `name`、若干 `rows`。每个条目给两件不同随访板的 `pair` 和正整数 `weight`。同成对组合并权重，不分输入方向。先按成对标签顺序排签，签段连续、起始包含、末界排除。每件随访必须至少出现一次。相同名称不可换内容，等价登记可重试。测量 0 是实际值。

## 流程

| 操作 | 命令 |
|---|---|
| 清册与参考追查 | `intake FILE`、`manifest`、`references`、`anchor-card` |
| 表与路径 | `install FILE`、`assess NAME`、`table-profile NAME`、`ranges NAME`、`compare OLD NEW`、`preview-ticket NAME N` |
| 首件交割 | `begin`、`measure ANCHOR LOSS`、`deliver anchor`、`read anchor` |
| 续领与收值 | `amend NAME`、`draw N`、`measure PANEL LOSS`、`batch FILE`、`estimate` |
| 采样见证 | `deliver tail`、`deliver bench-pair`、`deliver crate` |
| 验证与归档 | `status`、`audit`、`verify FILE`、`bundle anchor tail`、`verify-bundle FILE`、`snapshot` |

`amend` 需已有首件见证且还未锁定尾签。不能替换相同名称表的定义。`draw` 重试同一个签号返回同一签段，再改表或改签均失败。`tail` 需要已完成两件随访，`bench-pair` 还要求它们来自同一个台面，`crate` 需要参考风险通过门限。原签发按见证类型重取。

见证使用三条 LF 结尾的行。首行为 `GLAZE/1`，第二行为第三行不含 LF 的 SHA-256 十六进制值，第三行为 ASCII JSON。归档验证独立比对首件实测、尾件签段和已签发字节。HTTP 从 `/routes` 查真实入口，`/read?kind=anchor` 返回相同的二进制。
