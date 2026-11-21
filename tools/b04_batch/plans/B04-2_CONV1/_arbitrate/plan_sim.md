# PCB 布局模拟仿真报告

芯片数: 25 ; 板框(实测) x[0,3937] y[-3228,0]

## 1. 约束矩形(焊盘外沿×本体长)重叠  [必须=0]
  OVERLAP U7049 <-> U7054 面积=8719
  OVERLAP U7051 <-> U7054 面积=8015
  OVERLAP U7052 <-> U7059 面积=8719
  OVERLAP U7052 <-> U7060 面积=347
  OVERLAP U7053 <-> U7054 面积=347
  OVERLAP U7053 <-> U7060 面积=8719
  OVERLAP U7054 <-> U7055 面积=2568
  OVERLAP U7055 <-> U7060 面积=5815
  OVERLAP U7056 <-> U7059 面积=3615
  OVERLAP U7056 <-> U7060 面积=4768
  OVERLAP U7057 <-> U7059 面积=6968
  OVERLAP U7087 <-> U7186 面积=1634
  OVERLAP U7088 <-> U7186 面积=18
  结果: 13 处重叠 FAIL

## 2. 焊盘外沿间隙 <6mil  [DRC 必须=0]
  TOO CLOSE U7049 <-> U7054 gap=0.0mil
  TOO CLOSE U7051 <-> U7054 gap=0.0mil
  TOO CLOSE U7052 <-> U7059 gap=0.0mil
  TOO CLOSE U7053 <-> U7060 gap=0.0mil
  TOO CLOSE U7054 <-> U7055 gap=0.0mil
  TOO CLOSE U7055 <-> U7060 gap=0.0mil
  TOO CLOSE U7056 <-> U7059 gap=0.0mil
  TOO CLOSE U7056 <-> U7060 gap=0.0mil
  TOO CLOSE U7057 <-> U7059 gap=0.0mil
  TOO CLOSE U7058 <-> U7077 gap=4.0mil
  TOO CLOSE U7061 <-> U7077 gap=4.0mil
  TOO CLOSE U7061 <-> U7078 gap=4.0mil
  TOO CLOSE U7062 <-> U7078 gap=4.0mil
  TOO CLOSE U7063 <-> U7078 gap=4.0mil
  TOO CLOSE U7064 <-> U7088 gap=3.0mil
  TOO CLOSE U7079 <-> U7085 gap=0.1mil
  TOO CLOSE U7079 <-> U7186 gap=4.6mil
  TOO CLOSE U7080 <-> U7186 gap=4.6mil
  TOO CLOSE U7085 <-> U7086 gap=2.4mil
  TOO CLOSE U7087 <-> U7186 gap=0.0mil
  结果: 20 处焊盘间隙违规 FAIL

## 3. 塑料本体(Body)重叠  [必须=0]
  结果: 0 处本体重叠 PASS

## 4. 板框越界  [必须=0]
  结果: 0 处越界 PASS

## 5. 排针J / LED 避让 (焊盘外沿间隙>=6mil)
  结果: 0 处冲突 PASS

## 6. 丝印外框重叠统计 (仅提示, 不影响电气/物理)
  丝印重叠对数: 36（仅提示）
    U7085<->U7086: 10318 mil^2
    U7051<->U7054: 9498 mil^2
    U7087<->U7186: 9113 mil^2
    U7052<->U7059: 8866 mil^2
    U7053<->U7060: 8866 mil^2
    U7049<->U7054: 8866 mil^2
    U7057<->U7059: 8278 mil^2
    U7079<->U7080: 7083 mil^2
    U7077<->U7078: 7083 mil^2
    U7055<->U7060: 6934 mil^2

## 结论: FAIL（需修复上面 FAIL 项）
