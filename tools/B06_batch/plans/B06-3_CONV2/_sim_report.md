# PCB 布局模拟仿真报告

芯片数: 31 ; 板框(实测) x[0,3937] y[-3228,0]

## 1. 约束矩形(焊盘外沿×本体长)重叠  [必须=0]
  OVERLAP U15004 <-> U15006 面积=756
  OVERLAP U15004 <-> U15011 面积=1914
  OVERLAP U15004 <-> U8122 面积=4516
  OVERLAP U15006 <-> U15013 面积=643
  OVERLAP U15006 <-> U8107 面积=2279
  OVERLAP U15013 <-> U8122 面积=4583
  OVERLAP U15013 <-> U8123 面积=1217
  结果: 7 处重叠 FAIL

## 2. 焊盘外沿间隙 <6mil  [DRC 必须=0]
  TOO CLOSE U15001 <-> U8110 gap=4.1mil
  TOO CLOSE U15001 <-> U8111 gap=4.1mil
  TOO CLOSE U15002 <-> U8111 gap=4.1mil
  TOO CLOSE U15003 <-> U8109 gap=4.1mil
  TOO CLOSE U15003 <-> U8110 gap=4.1mil
  TOO CLOSE U15004 <-> U15011 gap=0.0mil
  TOO CLOSE U15004 <-> U8113 gap=0.2mil
  TOO CLOSE U15004 <-> U8122 gap=0.0mil
  TOO CLOSE U15006 <-> U8100 gap=1.7mil
  TOO CLOSE U15006 <-> U8107 gap=0.0mil
  TOO CLOSE U15013 <-> U8112 gap=0.2mil
  TOO CLOSE U15013 <-> U8122 gap=0.0mil
  TOO CLOSE U15013 <-> U8123 gap=0.0mil
  结果: 13 处焊盘间隙违规 FAIL

## 3. 塑料本体(Body)重叠  [必须=0]
  结果: 0 处本体重叠 PASS

## 4. 板框越界  [必须=0]
  结果: 0 处越界 PASS

## 5. 排针J / LED 避让 (焊盘外沿间隙>=6mil)
  结果: 0 处冲突 PASS

## 6. 丝印外框重叠统计 (仅提示, 不影响电气/物理)
  丝印重叠对数: 49（仅提示）
    U15013<->U8112: 19813 mil^2
    U15013<->U8122: 17061 mil^2
    U15004<->U8122: 16815 mil^2
    U15004<->U8113: 16164 mil^2
    U15002<->U8111: 14941 mil^2
    U15001<->U8110: 14523 mil^2
    U15003<->U8109: 14106 mil^2
    U8111<->U8115: 13337 mil^2
    U8110<->U8114: 10159 mil^2
    U8107<->U8113: 9078 mil^2

## 结论: FAIL（需修复上面 FAIL 项）
