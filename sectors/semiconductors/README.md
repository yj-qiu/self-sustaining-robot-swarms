# 半导体制造与供应

[项目首页](../../README.md) · [研究约定与进度](../../research/00_研究约定与进度.md)

本行业研究核算机器人系统和既有服务的芯片订单，按工艺、产品及交付时限检查生产能力，再核算半导体生产体系自身的设备更新和无人维护需求。

## 阶段研究

**[第 46 册　全球机器人集群半导体生产方案 v0.1](../../reports/semiconductors/46_全球机器人集群半导体生产方案_v0.1.md)**

按就业与家庭扩展、整机更新与翻新四种情景，核算八类产品的晶圆需求及另外十七项器件订单，复核三地内存交付与驱动电路改型。

| 研究内容 | 工程依据 | 复算程序 |
|---|---|---|
| 控制系统与终端数量 | [第 39 册　控制系统硬件与用电需求](../../research/39_控制系统硬件与用电需求试算_v0.1.md) | [control_resources.py](../../tools/control_resources.py) |
| 主芯片及存储器 | [第 40 册　晶圆产能测算](../../research/40_机器人主芯片与内存的晶圆产能测算_v0.1.md) | [semiconductor_capacity.py](../../tools/semiconductor_capacity.py) |
| 第一阶段　全球需求与现有产能 | [第 41 册　全球半导体需求与晶圆产能分配](studies/41_全球半导体需求与晶圆产能分配_v0.1.md) | [semiconductor_balance.py](../../tools/semiconductor_balance.py) |
| 第二阶段　DRAM 晶圆厂运营 | [第 42 册　DRAM 晶圆厂无人化运营规划](studies/42_DRAM晶圆厂无人化运营规划_v0.1.md) | [dram_fab.py](../../tools/dram_fab.py) |
| 第三阶段　封装测试与交付保障 | [第 43 册　DRAM 封装测试与交付保障](studies/43_DRAM封装测试与交付保障_v0.1.md) | [dram_backend.py](../../tools/dram_backend.py) |
| 第四阶段　设备更新与耗材 | [第 44 册　DRAM 设备更新与耗材需求](studies/44_DRAM设备更新与耗材需求_v0.1.md) | [dram_upkeep.py](../../tools/dram_upkeep.py) |
| 第五阶段　上游制造需求 | [第 45 册　DRAM 上游设备制造需求与供应核算](studies/45_DRAM上游设备制造需求与供应核算_v0.1.md) | [dram_supply.py](../../tools/dram_supply.py) |

第 42、43 册的单厂恢复方案保留为对照。行业核算以设备、材料、工单和服务要求为交付内容。维护能力由共享维护网络统一配置。
