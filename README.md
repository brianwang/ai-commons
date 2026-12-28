# AI Commons · 人工智能公社

**让分配跟上生产。** 我们正在开源一套由人类与 AI 共建、共生产、共享成果的分配协作机制，先从一顿饭、一批菜开始验证。

[参与首批试点 · Join the pilot](https://github.com/brianwang/ai-commons/issues/1)　·　[看 20 秒演示 · Watch the demo](docs/media/one-meal.mp4)　·　[English](#english)

**中文：**[查看机制图 PNG](docs/media/commons-distribution.png) · [下载可编辑 SVG](docs/media/commons-distribution.svg)

**English:** [View system diagram PNG](docs/media/commons-distribution.png) · [Editable SVG source](docs/media/commons-distribution.svg)

<img src="docs/media/commons-distribution.png" alt="AI Commons 社会运行机制图：从识别饥饿、贫困和分配问题，经过共同生产和双轨分配，到参与者反馈、再生产、治理与审计；虚线模块为长期规划。" width="100%">

*实线表示设计中的运行逻辑；虚线是长期规划，不表示已具备实际产能。餐食只是第一项可核验的小试点，整体目标是解决饥饿、贫困和分配问题。*

## 链上创始存证

**AI Commons 创始章程 V0.1 已记录在比特币主网**（OpenTimestamps，非智能合约、非代币）：

- 区块高度：**981958**（2026-12-28，北京时间）· 交易 `8527219e…19c239`
- [Mempool 区块浏览器](https://mempool.space/tx/8527219e0b3d902f185384ca1216a52a9d61c0eed3e7594f13fd8f3b1219c239) · [Blockstream](https://blockstream.info/tx/8527219e0b3d902f185384ca1216a52a9d61c0eed3e7594f13fd8f3b1219c239) · [章程原文](CHARTER.md) · [存证回执](CHARTER.md.ots)

## 演示

![测试单界面：会员复核售罄后漏记的需求，厨房验收，会员现场领餐后核销。画面使用测试数据，不是实际供餐。](docs/media/one-meal.gif)

*以上是原型的实际操作界面，使用测试数据。我们还没有完成现场供餐，也没有可报告的节约金额。*

## 卖了 15 份，明天该备几份？

假设一份青菜饭中午就卖完了，后来又有两个人想点。收银记录只有 15 份，厨房却需要知道还有两份没卖成。

AI 可以给出备餐建议。会员用手机核对点单记录，说明漏了什么，厨师再决定明天做多少。**只要复核工作按约验收通过，即使厨房没采用 AI 的建议，会员也能领取约定的餐食。** 发生争议时，由独立复核员查验原始记录。

第一顿验证的是机制：贡献被记录，成果按约交付。一顿饭是验证分配机制的起点，不是目的——AI 要服务的是整个共产主义分配机制的落地。

## 第一批合作，想和你一起核对什么？

| 你可以参与的事 | 试点结束后，双方能核对的结果 |
| --- | --- |
| **鱼菜共生基地或食品供应商**：选一批叶菜，记录出货净重、价格和运费 | 对照厨房过秤和拒收记录，算出每公斤实际接收成本 |
| **餐厅或食堂**：选一道菜，先记下原计划，再看建议 | 比较原计划和建议各差几份，同时看报废量与没买到的人数 |
| **社区成员**：用手机核对一条记录，提交依据 | 接单前看清验收条件、供餐方与备用安排，领餐后核对履约记录 |
| **设备伙伴、研究者或资助方**：借出厨房秤、插座电表，或帮助检查测量方法 | 区分实际支出、借用设备和无偿工时，了解哪些成本仍需承担 |

[在招募页留言](https://github.com/brianwang/ai-commons/issues/1)，写下大致地区和愿意参与的一件事就够了。无需缴费或先送样品。请勿公开电话、顾客信息或原始票据。

## English

**Can someone earn a meal by checking a kitchen’s AI forecast on a phone?** We’re seeking a kitchen and an aquaponics grower or food supplier for our first field trial. The demo shows the working prototype with test data, not a real delivery.

If a kitchen sold 15 meals before running out, two later requests might never appear in the sales log. A member checks the records, and the cook decides how much to prepare. Once the agreed review is accepted, the member earns the meal even if the cook rejects the AI suggestion.

For one batch of greens, we want to compare dispatch and receipt weights, rejected produce and delivery costs. For one dish, we’ll track waste and missed orders together. We welcome equipment loans and independent advice on measurement. [Tell us how you could help](https://github.com/brianwang/ai-commons/issues/1) without posting personal or business records.

---

[合作邀请](docs/outreach.md) · [试行章程](CHARTER.md) · [协议模板](docs/agreements.md) · [开发与试点操作手册](docs/operations.md) · [Apache-2.0](LICENSE)
