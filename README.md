# GlazeAudit 釉色模型复验台

操作员装入视觉模型的参考面板清册和复查抽签表，首件预检后领取两件随访，向整厢或同台复验工位签出可读的见证。

## 本机启动

使用 Python 3.11 标准库。在仓库根目录运行。

```bash
export PYTHONPATH="$PWD/src"
python3 -m unittest discover -s tests -v
work=$(mktemp -d)
python3 -m glazeaudit --state "$work/demo.json" demo
python3 -m glazeaudit --state "$work/demo.json" read anchor > "$work/anchor.glaze"
python3 -m glazeaudit --state "$work/demo.json" verify "$work/anchor.glaze"
python3 -m glazeaudit --state "$work/fault.json" fault-replay
python3 -m glazeaudit bench --rounds 3
python3 -m glazeaudit --state "$work/demo.json" serve
```

演练使用只含一条合法路线的抽签表。先取得首件见证，再测两件随访。整厢输出实时估计 `13`，用独立的 `verify` 验证原票。`fault-replay` 检查越界签位未锁死工单，之后正常收件。

- [操作与数据格式](docs/SPEC.md)
- [模块和持久边界](docs/DESIGN.md)
- [运行数据](fixtures/README.md)

## Docker Compose

```bash
docker compose up --build -d
docker compose exec -T app python -m glazeaudit --state /data/tray.json demo
curl -fsS http://127.0.0.1:23761/routes
curl -fsS http://127.0.0.1:23761/audit
docker compose down
```

演练使用一份空的新档。标准关闭保留卷内档案，随后仍可独立读取见证。
