# G10　半导体制造与供应

[项目首页](../../README.md) · [研究约定与资料索引](../../research/README.md)

本行业研究核算机器人系统和既有服务的芯片订单，按工艺、产品及交付时限检查生产能力，再核算半导体生产体系自身的设备更新和无人维护需求。

## 阶段研究

**[第 46 册　全球机器人集群半导体生产方案 v0.1](../../reports/G10-semiconductors/G10-001_全球机器人集群半导体生产方案_v0.1.md)**

从给定的设备清单推导主控、存储和驱动器件订单。另以三地晶圆厂为例，核对封测、备件、工艺设备更新和中断期间的库存。

| 研究内容 | 工程依据 | 复算程序 |
|---|---|---|
| 控制系统与终端数量 | [第 39 册　控制系统硬件与用电需求](../../systems/control/S01-002_控制系统硬件与用电需求试算_v0.1.md) | [S01_301_control_resources.py](../../tools/S01_301_control_resources.py) |
| 主芯片及存储器 | [第 40 册　晶圆产能测算](studies/G10-002_机器人主芯片与内存的晶圆产能测算_v0.1.md) | [G10_301_semiconductor_capacity.py](../../tools/G10_301_semiconductor_capacity.py) |
| 第一阶段　全球需求与现有产能 | [第 41 册　全球半导体需求与晶圆产能分配](studies/G10-003_全球半导体需求与晶圆产能分配_v0.1.md) | [G10_302_semiconductor_balance.py](../../tools/G10_302_semiconductor_balance.py) |
| 第二阶段　DRAM 晶圆厂运营 | [第 42 册　DRAM 晶圆厂无人化运营规划](studies/G10-004_DRAM晶圆厂无人化运营规划_v0.1.md) | [G10_303_dram_fab.py](../../tools/G10_303_dram_fab.py) |
| 第三阶段　封装测试与交付保障 | [第 43 册　DRAM 封装测试与交付保障](studies/G10-005_DRAM封装测试与交付保障_v0.1.md) | [G10_304_dram_backend.py](../../tools/G10_304_dram_backend.py) |
| 第四阶段　设备更新与耗材 | [第 44 册　DRAM 设备更新与耗材需求](studies/G10-006_DRAM设备更新与耗材需求_v0.1.md) | [G10_305_dram_upkeep.py](../../tools/G10_305_dram_upkeep.py) |
| 第五阶段　上游制造需求 | [第 45 册　DRAM 上游设备制造需求与供应核算](studies/G10-007_DRAM上游设备制造需求与供应核算_v0.1.md) | [G10_306_dram_supply.py](../../tools/G10_306_dram_supply.py) |

第 42、43 册的单厂恢复方案保留为对照。行业核算以设备、材料、工单和服务要求为交付内容。维护能力由共享维护网络统一配置。
