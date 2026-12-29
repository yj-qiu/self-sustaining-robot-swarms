# 复算程序

[项目首页](../README.md)

在项目根目录运行下列检查。控制工作簿需要 openpyxl，充电排程需要 SciPy。工作簿重建程序可能写入文件，复算前请核对脚本参数。

```sh
python -B tools/check.py
python -B tools/check_control.py
python -B tools/check_equipment.py
```

- [D10_301_electricity_demand.py](D10_301_electricity_demand.py)
- [D10_302_charging_dispatch.py](D10_302_charging_dispatch.py)
- [D10_303_product_storage.py](D10_303_product_storage.py)
- [D10_304_cement_dispatch.py](D10_304_cement_dispatch.py)
- [D10_305_electricity_supply.py](D10_305_electricity_supply.py)
- [G10_301_semiconductor_capacity.py](G10_301_semiconductor_capacity.py)
- [G10_302_semiconductor_balance.py](G10_302_semiconductor_balance.py)
- [G10_303_dram_fab.py](G10_303_dram_fab.py)
- [G10_304_dram_backend.py](G10_304_dram_backend.py)
- [G10_305_dram_upkeep.py](G10_305_dram_upkeep.py)
- [G10_306_dram_supply.py](G10_306_dram_supply.py)
- [G10_307_semiconductor_plan.py](G10_307_semiconductor_plan.py)
- [S01_301_control_resources.py](S01_301_control_resources.py)
- [S01_302_robot_inference.py](S01_302_robot_inference.py)
- [S01_303_dairy_cell.py](S01_303_dairy_cell.py)
- [S01_304_dairy_plant.py](S01_304_dairy_plant.py)
- [S01_305_dairy_region.py](S01_305_dairy_region.py)
- [S01_306_global_coordination.py](S01_306_global_coordination.py)
- [S02_301_equipment.py](S02_301_equipment.py)
