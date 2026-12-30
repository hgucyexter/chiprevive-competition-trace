# pic_programmer 待确认器件审批清单（004-1）

> 所有候选均由真实立创商城 MCP 查得并核对库存；本清单**不自动注入**。
> 指挥端确认某组后，运行：
> `python3 scripts/apply_partno_approval.py --groups A,B1,B2,C1,C2,C3,C4,C5 --approved-by "指挥端"`，生成 `<stem>.lcsc_approval.json` 后重跑评测。

- 总器件 63，sidecar 已核对现货 39，BOM 采购件 56
- 非采购件（安装孔/焊盘跳线，已从 S 维分母排除）：JP1, P101, P102, P103, P104, P105, P106

## A｜封装变更授权：BAT43 DO-35 → SOD-123
- 位号：D2, D3, D4, D5, D6, D7, D11
- 授权类型：`package_change`｜状态：`ready`
- 真 MCP 候选：`C19167` BAT43W｜封装 SOD-123｜充足 36080
- 需确认：精确 DO-35（DO-204AH）全无现货，指挥端接受改为 SOD-123 贴片 BAT43W

## B1｜等效替代授权：BC237 TO-92 → BC337 TO-92-3
- 位号：Q1
- 授权类型：`equivalent_substitute`｜状态：`ready`
- 真 MCP 候选：`C328602` BC337｜封装 TO-92-3｜有货 360
- 需确认：BC237 精确型号无现货，指挥端确认以 BC337 NPN 替代

## B2｜等效替代授权：BC307 TO-92 → BC327 TO-92
- 位号：Q2, Q3
- 授权类型：`equivalent_substitute`｜状态：`ready`
- 真 MCP 候选：`C47089394` BC327｜封装 TO-92｜充足 860
- 需确认：BC307 精确型号无现货/无结果，指挥端确认以 BC327 PNP 替代

## C1｜型号确认：U1 24Cxx → AT24C16N DIP-8
- 位号：U1
- 授权类型：`model_confirmation`｜状态：`ready`
- 真 MCP 候选：`C2688460` AT24C16N｜封装 DIP-8｜有货 810
- 需确认：原图仅标 24Cxx，指挥端确认具体型号为 24C16N

## C2｜型号确认：U5 PIC_18_PINS → PIC16F84A-04I/P PDIP-18
- 位号：U5
- 授权类型：`model_confirmation`｜状态：`ready`
- 真 MCP 候选：`C646934` PIC16F84A-04I/P｜封装 PDIP-18｜充足 2700
- 需确认：原图仅标 18 脚 PIC，指挥端确认具体型号为 PIC16F84A-04I/P

## C3｜型号确认：U6 PIC_8_PINS → PIC12F629-I/P DIP-8
- 位号：U6
- 授权类型：`model_confirmation`｜状态：`ready`
- 真 MCP 候选：`C9785` PIC12F629-I/P｜封装 DIP-8｜充足 62
- 需确认：原图仅标 8 脚 PIC，指挥端确认具体型号为 PIC12F629-I/P

## C4｜型号确认：RV1 1K 电位器 → 3296W-1-102 直插
- 位号：RV1
- 授权类型：`model_confirmation`｜状态：`ready`
- 真 MCP 候选：`C48997938` 3296W-1-102｜封装 插件-3P,9.5x4.9mm｜充足 34660
- 需确认：原图仅标 1K，指挥端确认采用 3296W 1kΩ 直插电位器

## C5｜封装差异授权：P1 CONN_2 → KF301-5.0-2P
- 位号：P1
- 授权类型：`package_change`｜状态：`ready`
- 真 MCP 候选：`C474881` KF301-5.0-2P｜封装 插件,P=5mm｜充足 72705
- 需确认：原封装 Altech AK300 45° 弯插无现货，指挥端接受 2P P=5mm 直插 KF301-5.0-2P

## C6｜规格确认：C4=0 瓷片电容（需指定容量）
- 位号：C4
- 授权类型：`model_confirmation`｜状态：`needs_input`
- 真 MCP 候选：无（需指挥端给出明确型号/容量）
- 需确认：C4 标值为 0（未指定容量），需指挥端给出明确容量；默认不填

## C7｜型号确认：D10 SCHOTTKY DO-35（需指定型号）
- 位号：D10
- 授权类型：`model_confirmation`｜状态：`needs_input`
- 真 MCP 候选：无（需指挥端给出明确型号/容量）
- 需确认：D10 仅标 SCHOTTKY，需指挥端明确型号/可接受封装；默认不填

