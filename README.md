# AI Commons · 共同餐桌

**One verified contribution, one meal.** An open, local-first pilot for cooperative meal planning. A local model suggests tomorrow's preparation quantity. A member reviews the figures, a kitchen makes the decision and an independent reviewer handles disputes. No token, fundraising contract or automatic purchase. The first field trial is still needed.

[合作邀请 / Pilot call](docs/outreach.md) · [试行章程 / Charter](CHARTER.md) · [空白协议](docs/agreements.md) · [Apache-2.0](LICENSE)

首版支持一个社区、一家商户、一处自提点。将一餐与一份合约绑定，记录建议、人工决定、凭证、核销和下一轮误差。AI 预测不构成备餐指令。当前是本地试点工具，不宜直接对公网开放。

## 本地启动 / Run locally

Python 3.11+，SQLite，Flask。首次启动数据库为空。推荐独立虚拟环境。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python app.py
```

打开 http://127.0.0.1:5271 。每次重启默认使登录失效，账目保留。业务库在 `instance/commons.db`，限制本机访问并加密备份。仅在受控环境下运行，跨设备需另配 HTTPS、生产 WSGI、稳定的 `COMMONS_SESSION_KEY` 与 `COMMONS_HTTPS=1`，并完成数据保护、运维及合规审查。不得公开 Flask 开发服务器。

AI 使用 Ollama 本地服务 `127.0.0.1:11434`。可先运行 `ollama pull qwen2.5:0.5b`，确认 `ollama list` 有对应模型。本地模型从上次观察需求、商家原计划和有前轮数据时的两轮需求均值中选择，完整候选与选择记录可在导出中查看。小模型仅用于管线验证，实际采用前应校准。模型失败会留下失败事件，可以重试。时间与 token 数不等于电费，用电和单价需凭电表和账单另记。建议与已知需求偏差超过 20% 且超过 1 份时提示复核，这个阈值是试点选项。

## 首单操作

1. 先落实当地责任主体、申诉渠道、食品资质、成本上限和备用餐。线下签署 A、B、C，约定可公开的任务说明。未核实前只用临时测试库。真实参与者各自注册。不要把敏感数据写入公开任务或凭证索引。
2. 登记员当面核对去重、回避关联方，在本机运行 `python -m flask --app app:create_app verify 昵称 角色 已签A协议编号`。角色为 `member`、`shop`、`review`，每人可作为普通贡献者，工作人员不能接自己的单。仅限本机授权登记员执行，确认后不能自助更改。
3. 商户登记一份任务，B 协议编号和餐位号分别唯一，餐位号来自同一份供餐清册（批次加份序号），独立复核员需按原单核对，不能自行换号，标题固定为相同菜名。先在草稿运行本地 AI，再由独立复核员核对实际凭据和供餐保障，批准公开。不要在可公开字段写经营明细。会员按线下 C 单号锁定任务并交付复核意见。线上系统不验证纸质凭证真伪，真实试点不得只看编号。
4. 商户登记采纳决定，验收或说明拒收。48 小时未验收转独立复核。会员拒收后 7 天内可申诉，复核超过 3 天暂停新单。期限在服务收到请求时计算，人员通知由运营方负责。复核员只能凭双方同意和结算记录取消预留。
5. 商户验收入库，会员现场确认餐食后出示领取码，商户核销。断网先保留权益。缺货、损坏、未到场依约补领，作废旧码，贡献者确认替代方案后，用全新的入库凭证补餐。食品安全异常须现场停用，不能靠软件替代召回和法定责任。
6. 商户登记当天实绩，下一次同商户同标题推理会读取上次已录结果的数字。按时间顺序操作，同一菜品不要交叉录入多个营业日。模型只读取汇总数字与日期。销售加未满足份数为观察需求，误差为建议减观察需求。包括拒绝采纳的情况，不能把单日差额当作节省金额。
7. 账目按承担方、凭证行逐条录入，金额填总分数，数量用整数克、瓦时、分钟等。免费抵扣、实付、估算、外部资助、内部转账分列。内部转账填一次，备注双方，不重复计入外部现金。缺凭证记录待核，查清后冲销再重记。独立复核员核对原票，确认 AI、人工、食材、物流、设备五类均有未冲销的成本或估算凭据再结账，零成本也要记录依据，例如自提无需配送费。确保无漏项、无重复分摊后结账。结账后有调整须重新确认。完整成本为本单已核实付加估算，免费抵扣单列。按单导出 JSON 用于私下对账，不能公开。跨方抵销、盘点、完整性核定及表决仍需人工执行。

## 公开存证 / Timestamp

`CHARTER.md.ots` is an OpenTimestamps proof for the exact bytes of `CHARTER.md` only. A pending calendar receipt is not a Bitcoin confirmation. Verification requires the original file and a trusted, synchronized Bitcoin node. A timestamp does not prove a meal was served.

```sh
uvx --from opentimestamps-client ots info CHARTER.md.ots
uvx --from opentimestamps-client ots upgrade CHARTER.md.ots
uvx --from opentimestamps-client ots verify CHARTER.md.ots
```

仅章程存证。没有在链上发布会员数据、财务记录或可转移凭证。保留原版文件及其回执，新版本单独存证。`python release.py` 生成白名单源码包与 SHA256SUMS，已有文件不会覆盖。
