# PCB 布局模拟仿真报告

芯片数: 25 ; 板框(实测) x[0,3937] y[-3228,0]

## 1. 约束矩形(焊盘外沿×本体长)重叠  [必须=0]
  OVERLAP U7052 <-> U7053 面积=2
  OVERLAP U7055 <-> U7060 面积=4183
  OVERLAP U7059 <-> U7060 面积=2
  OVERLAP U7062 <-> U7078 面积=5737
  OVERLAP U7063 <-> U7078 面积=6385
  OVERLAP U7064 <-> U7080 面积=9919
  OVERLAP U7077 <-> U7079 面积=15333
  OVERLAP U7078 <-> U7079 面积=534
  OVERLAP U7078 <-> U7080 面积=2648
  OVERLAP U7079 <-> U7085 面积=3763
  OVERLAP U7080 <-> U7186 面积=499
  OVERLAP U7087 <-> U7186 面积=9432
  OVERLAP U7088 <-> U7186 面积=60
  结果: 13 处重叠 FAIL

## 2. 焊盘外沿间隙 <6mil  [DRC 必须=0]
  TOO CLOSE U7049 <-> U7054 gap=4.1mil
  TOO CLOSE U7051 <-> U7054 gap=3.5mil
  TOO CLOSE U7054 <-> U7055 gap=2.5mil
  TOO CLOSE U7055 <-> U7060 gap=0.0mil
  TOO CLOSE U7056 <-> U7059 gap=0.5mil
  TOO CLOSE U7057 <-> U7059 gap=4.5mil
  TOO CLOSE U7062 <-> U7078 gap=0.0mil
  TOO CLOSE U7063 <-> U7078 gap=0.0mil
  TOO CLOSE U7064 <-> U7080 gap=0.0mil
  TOO CLOSE U7064 <-> U7088 gap=5.0mil
  TOO CLOSE U7077 <-> U7079 gap=0.0mil
  TOO CLOSE U7078 <-> U7080 gap=0.0mil
  TOO CLOSE U7079 <-> U7085 gap=0.0mil
  TOO CLOSE U7079 <-> U7186 gap=2.6mil
  TOO CLOSE U7087 <-> U7186 gap=0.0mil
  结果: 15 处焊盘间隙违规 FAIL

## 3. 塑料本体(Body)重叠  [必须=0]
  BODY OVERLAP U7052 <-> U7053 面积=1
  BODY OVERLAP U7059 <-> U7060 面积=1
  结果: 2 处本体重叠 FAIL

## 4. 板框越界  [必须=0]
  结果: 0 处越界 PASS

## 5. 排针J / LED 避让 (焊盘外沿间隙>=6mil)
  TOO CLOSE U7086 <-> LED_DATA6 gap=0.0mil
  TOO CLOSE U7086 <-> LED_DATA7 gap=0.0mil
  结果: 2 处冲突 FAIL

## 6. 丝印外框重叠统计 (仅提示, 不影响电气/物理)
  丝印重叠对数: 34（仅提示）
    U7087<->U7186: 17124 mil^2
    U7077<->U7079: 15371 mil^2
    U7064<->U7080: 11460 mil^2
    U7079<->U7085: 9754 mil^2
    U7063<->U7078: 7866 mil^2
    U7077<->U7078: 7083 mil^2
    U7087<->U7088: 6743 mil^2
    U7062<->U7078: 6715 mil^2
    U7086<->U7087: 6163 mil^2
    U7085<->U7086: 5520 mil^2

## 结论: FAIL（需修复上面 FAIL 项）
