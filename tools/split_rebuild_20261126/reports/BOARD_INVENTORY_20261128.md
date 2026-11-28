# 74CNN-BRD 板卡资产盘点（2026-11-28）

本报告为只读盘点。数据来源：本次实测 EDA `sch pages --project 74CNN-BRD`（.work_inventory_20261128/pages.json，185 页）、.work_20261128/boards.json（93 块板）；器件数来自离线网表快照（来源见第 2 节脚注）。本次查询期间 EDA 连接器 `windows=0`，因此没有新增 EDA 写入或新导出。

## 1. 分类统计

| 分类 | 数量 | 说明 |
|---|---|---|
| A 原设计板 | 46 | 47 个原始名字中 46 个仍在工程内；B04-2_CONV1 已被拆分成 B04-2A/B04-2B |
| B 拆分板（数字后缀） | 42 | _1/_2/_3/_4/_6；无 _5 |
| C 特殊命名 | 3 | B04-2A_CONV1、B04-2B_CONV1、B10-1A_ARGMAX |
| D 可疑/废弃 | 2 | B10-1_ARGMAX_1（无 PCB）、B10-2_ARGMAX_2（无快照且 EDA 不可读） |

页面总数 185：88 块板 2 页，2 块板 3 页，3 块板 1 页。器件数为网表组件数，不是页面 sch list 计数（别名会造成差异）。

## 2. 93 块板完整清单

器件数来源简写：SIM93=.work_20261128/sim_boards_93/<名>.txt；SIM47=Simulation/eda_export/boards/<名>.txt；ENET=.work_20261128/enets 或 enets2/<名>.enet；ART=.easyeda/artifacts/*.enet。单引脚网数与器件数取自同一快照（sim 为全部网表单引脚网，enet 为具名单引脚网）。

| 板名 | schematicUuid | 页面数 | 器件数 | 有PCB? | 分类 | 单引脚网 | 来源 |
|---|---|---:|---:|:---:|:---:|---:|---|
| B13_LUT_REF | cb48ed9c1e928322 | 1 | 104 | Y | A | 26 | SIM93 |
| B02_TIMING | 986bb9b4d58e9e0a | 2 | 102 | Y | A | 19 | SIM93 |
| B01_SUPERVISOR | bc2b7e7c4ae566c3 | 2 | 125 | Y | A | 25 | SIM93 |
| B04-2A_CONV1 | 676a3d61d2c7e3ce | 1 | 45 | Y | C | 5 | SIM93 |
| B10-1_ARGMAX_1 | 4a4f64445c9b8bd8 | 2 | 103 | N | D | 3 | SIM93 |
| B04-2B_CONV1 | d41911ec2148a283 | 1 | 65 | Y | C | 7 | SIM93 |
| B09-6_FC2_1 | ee6c330043f9b83a | 2 | 43 | Y | B | 12 | SIM93 |
| B10-1A_ARGMAX | 9d040855d7ff72d0 | 2 | 70 | Y | C | 28 | SIM93 |
| B06-3_CONV2_2 | 3729c963e8d8f588 | 2 | 72 | Y | B | 19 | SIM93 |
| B09-3_FC2_2 | cae761d8bb02f34c | 2 | 63 | Y | B | 0 | SIM93 |
| B09-3_FC2_1 | fdab775ae07b6c65 | 2 | 46 | Y | B | 0 | SIM93 |
| B09-4_FC2_1 | 9ad5f3909281bb0c | 2 | 48 | Y | B | 44 | SIM93 |
| B09-4_FC2_2 | 301089e3126b6b8e | 2 | 66 | Y | B | 13 | SIM93 |
| B09-5_FC2_1 | 3fde7936b8a8ee58 | 2 | 47 | Y | B | 11 | SIM93 |
| B08-6_FC1_1 | 3fceed88b93c00a2 | 2 | 44 | Y | B | 16 | SIM93 |
| B09-1_FC2_1 | 8766029cec6fa09e | 2 | 57 | Y | B | 12 | SIM93 |
| B09-1_FC2_2 | de4bb89d4c2b8c21 | 2 | 60 | Y | B | 10 | SIM93 |
| B09-2_FC2_1 | a9962ccf0f6e131e | 2 | 44 | Y | B | 4 | SIM93 |
| B08-3_FC1_6 | ea673a695b6da988 | 2 | 46 | Y | B | 1 | SIM93 |
| B08-4_FC1_1 | 73c68d8e42c278f2 | 2 | 71 | Y | B | 0 | SIM93 |
| B08-4_FC1_3 | 9bf30797f7885269 | 2 | 45 | Y | B | 12 | SIM93 |
| B08-5_FC1_2 | 6b393eb34f30434f | 2 | 65 | Y | B | 17 | SIM93 |
| B08-5_FC1_1 | ba4a717d95e76cda | 2 | 46 | Y | B | 39 | SIM93 |
| B08-6_FC1_2 | e3e9926b0d2454cc | 2 | 59 | Y | B | 0 | SIM93 |
| B07-1_POOL2_2 | cd6df38b7fa49c61 | 2 | 98 | Y | B | 0 | SIM93 |
| B08-1_FC1_1 | 84404abcbac5f361 | 2 | 59 | Y | B | 10 | SIM93 |
| B08-1_FC1_4 | df6ec523d31f8349 | 2 | 59 | Y | B | 17 | SIM93 |
| B08-2_FC1_1 | 851a195d43631f05 | 2 | 67 | Y | B | 0 | SIM93 |
| B08-2_FC1_3 | 47c923079d08e232 | 2 | 44 | Y | B | 0 | SIM93 |
| B08-3_FC1_1 | e665e20ee3d4c948 | 2 | 63 | Y | B | 0 | SIM93 |
| B06-5_CONV2_2 | 6898620d13baf77a | 2 | 70 | Y | B | 1 | SIM93 |
| B06-6_CONV2_1 | 283525ce4ccfa3fd | 2 | 41 | Y | B | 11 | SIM93 |
| B06-6_CONV2_2 | 293aa7cb310aebb4 | 2 | 57 | Y | B | 0 | SIM93 |
| B06-7_CONV2_1 | 320b9ed3ba4efa02 | 2 | 41 | Y | B | 3 | SIM93 |
| B06-7_CONV2_2 | 9b98ad8bdd72262f | 2 | 57 | Y | B | 0 | SIM93 |
| B07-1_POOL2_1 | 21077610672a8a2b | 2 | 62 | Y | B | 18 | SIM93 |
| B06-2_CONV2_1 | b41d1285aac28ca3 | 2 | 45 | Y | B | 0 | SIM93 |
| B06-2_CONV2_2 | 6850225c424fba5e | 2 | 65 | Y | B | 5 | SIM93 |
| B06-3_CONV2_3 | c77146a292ed0f26 | 2 | 44 | Y | B | 20 | SIM93 |
| B06-4_CONV2_1 | e3b30fc954d849e0 | 2 | 43 | Y | B | 36 | SIM93 |
| B06-5_CONV2_1 | 349ccba9b1ee775f | 2 | 43 | Y | B | 21 | SIM93 |
| B04-3_CONV1_4 | ae3f966976944d33 | 2 | 54 | Y | B | 19 | SIM93 |
| B04-3_CONV1_3 | f07df19a17cf8af3 | 2 | 59 | Y | B | 34 | SIM93 |
| B06-1_CONV2_1 | 0e36430229eaac0e | 2 | 46 | Y | B | 2 | SIM93 |
| B06-1_CONV2_2 | 85aa5b3b1b250010 | 2 | 65 | Y | B | 9 | SIM93 |
| B09-5_FC2_2 | 8570306bb8d92ff2 | 3 | 66 | Y | B | 10 | SIM93 |
| B10-2_ARGMAX_3 | 0ba4926d6ed9353d | 2 | 94 | Y | B | 4 | SIM93 |
| B10-2_ARGMAX_2 | 6a0321dcc822cdd7 | 2 | - | Y | D | - | - |
| B10-2_ARGMAX_1 | f5a20ab54bf9a670 | 2 | 73 | Y | B | 0 | SIM93 |
| B09-6_FC2_2 | dc9379e3349f1ba5 | 2 | 63 | Y | B | 10 | SIM93 |
| B04-4_CONV1 | 5cb12aadc3d4fc1c | 3 | 116 | Y | A | 30 | SIM93 |
| B03-1_MEMORY | 1ffdcee17597128c | 2 | 98 | Y | A | 7 | SIM93 |
| B12-1_HOSTIO | 0b957924be4f49ce | 2 | 125 | Y | A | 7 | SIM93 |
| B09-2_FC2 | 398b368e266b406b | 2 | 109 | Y | A | 2 | SIM47 |
| B12-3_HOSTIO | 7cbf4869d23fe36a | 2 | 103 | Y | A | 0 | SIM93 |
| B10-1_ARGMAX | bb113d9ac4a76f71 | 2 | 171 | Y | A | 28 | SIM47 |
| B03-2_MEMORY | 7a52a4bc6da3733b | 2 | 92 | Y | A | 0 | SIM93 |
| B03-4_MEMORY | fc05361b75503421 | 2 | 91 | Y | A | 3 | SIM93 |
| B03-3_MEMORY | a036b041c79a3cb9 | 2 | 92 | Y | A | 1 | SIM93 |
| B03-6_MEMORY | 2ac4e4cc5dadee03 | 2 | 90 | Y | A | 0 | SIM93 |
| B03-5_MEMORY | b9dd55923ec375df | 2 | 91 | Y | A | 6 | SIM93 |
| B03-8_MEMORY | d0b628537730b786 | 2 | 87 | Y | A | 0 | SIM93 |
| B03-7_MEMORY | 463bf5581e22277a | 2 | 89 | Y | A | 0 | SIM93 |
| B04-1_CONV1 | 34a7576ef14de139 | 2 | 116 | Y | A | 6 | SIM93 |
| B04-6_CONV1 | 5ff8afda004ff829 | 2 | 104 | Y | A | 12 | SIM93 |
| B04-3_CONV1 | 1bd5fba3065c5530 | 2 | 111 | Y | A | 0 | SIM47 |
| B08-2_FC1 | 29e5fc4b4ffc20cd | 2 | 109 | Y | A | 0 | SIM47 |
| B08-1_FC1 | b95ea78474c95e41 | 2 | 116 | Y | A | 2 | SIM47 |
| B08-3_FC1 | d457104076c2a327 | 2 | 107 | Y | A | 0 | SIM47 |
| B08-4_FC1 | 9d3bf49d94b7d6fa | 2 | 114 | Y | A | 12 | SIM47 |
| B09-1_FC2 | b1a59b1673ce5830 | 2 | 115 | Y | A | 3 | SIM47 |
| B08-6_FC1 | b5d766d09910b8e4 | 2 | 101 | Y | A | 16 | SIM47 |
| B09-4_FC2 | 2a0dc23e092d7e2a | 2 | 112 | Y | A | 41 | SIM47 |
| B09-5_FC2 | a13bf6485036732e | 2 | 111 | Y | A | 11 | SIM47 |
| B09-3_FC2 | ce3007988f28aa0c | 2 | 107 | Y | A | 0 | SIM47 |
| B09-6_FC2 | 73f071dc3925fddc | 2 | 104 | Y | A | 12 | SIM47 |
| B12-2_HOSTIO | c9477c1a85314293 | 2 | 93 | Y | A | 0 | SIM93 |
| B11-2_BUSFAB | 6b3cb64d8249c903 | 2 | 91 | Y | A | 5 | SIM93 |
| B10-2_ARGMAX | f89f59bd6f4b560d | 2 | 165 | Y | A | 4 | SIM47 |
| B11-1_BUSFAB | 8bf6516dc52a7c38 | 2 | 94 | Y | A | 23 | SIM93 |
| B06-6_CONV2 | 2f5526334ff03863 | 2 | 96 | Y | A | 11 | SIM47 |
| B06-5_CONV2 | 06586183ff86c3d1 | 2 | 111 | Y | A | 21 | SIM47 |
| B06-7_CONV2 | a02684ae47edd27c | 2 | 96 | Y | A | 3 | SIM47 |
| B06-3_CONV2 | 4ea885c626a9506f | 2 | 114 | Y | A | 3 | SIM47 |
| B06-2_CONV2 | ec068c9b7309feb8 | 2 | 108 | Y | A | 0 | SIM47 |
| B06-1_CONV2 | ddc651cb794c1eb9 | 2 | 109 | Y | A | 5 | SIM47 |
| B08-5_FC1 | a4445f52eabb2be0 | 2 | 109 | Y | A | 40 | SIM47 |
| B07-1_POOL2 | a3de4e73ece6baa7 | 2 | 158 | Y | A | 18 | SIM47 |
| B06-4_CONV2 | 1e08d0da4efc5115 | 2 | 108 | Y | A | 35 | SIM47 |
| B05-2_POOL1 | cb73c2e43b1a4d8c | 2 | 142 | Y | A | 12 | SIM93 |
| B07-2_POOL2 | dcc7c5c958883de9 | 2 | 142 | Y | A | 12 | SIM93 |
| B05-1_POOL1 | bb9e08e47bc73984 | 2 | 158 | Y | A | 18 | SIM93 |
| B04-5_CONV1 | e9cce79ec96f7a63 | 2 | 106 | Y | A | 43 | SIM93 |

## 3. 重复/废弃板清单

功能基名相同的板组（基名 = 去掉末尾 _数字）：

- B04-3_CONV1: B04-3_CONV1, B04-3_CONV1_3, B04-3_CONV1_4
- B06-1_CONV2: B06-1_CONV2, B06-1_CONV2_1, B06-1_CONV2_2
- B06-2_CONV2: B06-2_CONV2, B06-2_CONV2_1, B06-2_CONV2_2
- B06-3_CONV2: B06-3_CONV2, B06-3_CONV2_2, B06-3_CONV2_3
- B06-4_CONV2: B06-4_CONV2, B06-4_CONV2_1
- B06-5_CONV2: B06-5_CONV2, B06-5_CONV2_1, B06-5_CONV2_2
- B06-6_CONV2: B06-6_CONV2, B06-6_CONV2_1, B06-6_CONV2_2
- B06-7_CONV2: B06-7_CONV2, B06-7_CONV2_1, B06-7_CONV2_2
- B07-1_POOL2: B07-1_POOL2, B07-1_POOL2_1, B07-1_POOL2_2
- B08-1_FC1: B08-1_FC1, B08-1_FC1_1, B08-1_FC1_4
- B08-2_FC1: B08-2_FC1, B08-2_FC1_1, B08-2_FC1_3
- B08-3_FC1: B08-3_FC1, B08-3_FC1_1, B08-3_FC1_6
- B08-4_FC1: B08-4_FC1, B08-4_FC1_1, B08-4_FC1_3
- B08-5_FC1: B08-5_FC1, B08-5_FC1_1, B08-5_FC1_2
- B08-6_FC1: B08-6_FC1, B08-6_FC1_1, B08-6_FC1_2
- B09-1_FC2: B09-1_FC2, B09-1_FC2_1, B09-1_FC2_2
- B09-2_FC2: B09-2_FC2, B09-2_FC2_1
- B09-3_FC2: B09-3_FC2, B09-3_FC2_1, B09-3_FC2_2
- B09-4_FC2: B09-4_FC2, B09-4_FC2_1, B09-4_FC2_2
- B09-5_FC2: B09-5_FC2, B09-5_FC2_1, B09-5_FC2_2
- B09-6_FC2: B09-6_FC2, B09-6_FC2_1, B09-6_FC2_2
- B10-1_ARGMAX: B10-1_ARGMAX, B10-1_ARGMAX_1
- B10-2_ARGMAX: B10-2_ARGMAX, B10-2_ARGMAX_1, B10-2_ARGMAX_2, B10-2_ARGMAX_3

明确异常：

- B06-4A_CONV2 与 B06-4B_CONV2 共用 schematicUuid e3b30fc954d849e0 与同一对页面（fd70848dab0495b1、13513337438e8d77）。两份不同内容（A: 67 器件含 J_B064A；B: 43 器件含 J20504/J_B064B，来自 STATUS_20261128.md）只保留了一份文档，不能直接删除任一块。
- B09-2A_FC2 与 B09-2B_FC2 共用 schematicUuid a9962ccf0f6e131e 与同一对页面（bb98cf33a8b114fa、e98a70edc720328a）。两份不同内容（A: 67 器件含 J_B092A；B: 44 器件含 J20802/J_B092B）只保留了一份文档。
- 原始 B04-2_CONV1 已不在工程内，被 C 类 B04-2A_CONV1/B04-2B_CONV1 取代。
- B10-1_ARGMAX_1 无 PCB 文档；B10-2_ARGMAX_2 没有任何离线快照，本次 EDA 连接器不可用，无法读取。

## 4. 残留线段（悬空桩线）问题清单

判据：网表快照中的具名单引脚网（ename 中仅连 1 个 pin 的具名网）与 UNCONNECTED-* 网。具名单引脚网并不 100% 是残留线段——部分属于设计上悬空的芯片输出（例如 UNCONNECTED-(Uxxxx-S4-PAD10)）——但数量异常高时应优先排查。当天 .enet 快照比 sim 网表更接近页面现状。

### 4.1 当前 .enet 快照（具名单引脚网，按数量排序）

| 板(plan) | 总网数 | 全部单引脚网 | 具名单引脚网 | 样例 |
|---|---:|---:|---:|---|
| B06-3B_CONV2 | 134 | 74 | 66 | /B06_S15_REQUANT_C2/C2_RQ_QVAL0; /B06_S15_REQUANT_C2/C2_RQ_QVAL1; /B06_S15_REQUANT_C2/C2_RQ_QVAL2 |
| B08-5A_FC1 | 225 | 66 | 65 | UNCONNECTED-(U9005-ZB-PAD7); UNCONNECTED-(U9005-ZC-PAD9); UNCONNECTED-(U9005-ZD-PAD12) |
| B08-1B_FC1 | 173 | 68 | 62 | /B08_S17_FC1/FC_RQ_HIGH_L0_2; /B08_S17_FC1/FC_RQ_HIGH_L0_3; /B08_S17_FC1/FC_RQ_HIGH_L0_4 |
| B04-2D | 167 | 60 | 60 | /B04_S07_CONV1/C1_P4_1; /B04_S07_CONV1/C1_P3_1; /B04_S07_CONV1/C1_P3_0 |
| B04-2A | 100 | 87 | 57 | /B04_S07_CONV1/C1_B_LAT_D3; DATA0; DATA1 |
| B08-2A_FC1 | 112 | 55 | 55 | /B08_S09_FC1/FC_PSUM10; /B08_S09_FC1/FC_PSUM11; /B08_S09_FC1/FC_PSUM4 |
| B08-5B_FC1 | 138 | 81 | 51 | /B08_S09_FC1/FC_IMAGE_HOLD; /B08_S09_FC1/FC_NOT_FC_SEL; FC1_FC2_DONE_NC |
| B09-4B_FC2 | 122 | 51 | 50 | UNCONNECTED-(U9335-Y7-PAD11); UNCONNECTED-(U9335-Y6-PAD12); /B09_S09_FC2/FC_INDEX399 |
| B06-1B_CONV2 | 119 | 48 | 48 | /B06_S08_CONV2/C2_S34_13; /B06_S08_CONV2/C2_S34_12; /B06_S08_CONV2/C2_S34_15 |
| B09-4A_FC2 | 168 | 58 | 48 | UNCONNECTED-(U9212-Q3-PAD11); UNCONNECTED-(U9212-Q2-PAD12); UNCONNECTED-(U9212-TC-PAD15) |
| B09-1A_FC2 | 186 | 63 | 47 | UNCONNECTED-(U9288-ZC-PAD9); UNCONNECTED-(U9288-ZD-PAD12); /B09_S09_FC2/FC_OUT_DATA0 |
| B06-7B_CONV2 | 124 | 72 | 44 | UNCONNECTED-(U8035-C4-PAD9); UNCONNECTED-(U8035-S4-PAD10); /B06_S08_CONV2/C2_KYK1 |
| B08-3A_FC1 | 104 | 43 | 43 | /B08_S09_FC1/FC_A_LAT0; /B08_S09_FC1/FC_A_LAT1; /B08_S09_FC1/FC_A_LAT2 |
| B04-2B | 119 | 41 | 41 | /B04_S07_CONV1/C1_S12_9; /B04_S07_CONV1/C1_S12_8; /B04_S07_CONV1/C1_S12_C1 |
| B06-2B_CONV2 | 114 | 41 | 41 | /B06_S08_CONV2/C2_S12_1; /B06_S08_CONV2/C2_S12_0; /B06_S08_CONV2/C2_S12_3 |
| B09-5A_FC2 | 145 | 51 | 41 | UNCONNECTED-(U9202-Q3-PAD11); UNCONNECTED-(U9202-Q2-PAD12); UNCONNECTED-(U9202-Q1-PAD13) |
| B06-6B_CONV2 | 99 | 68 | 40 | /B06_S08_CONV2/C2_ADD_SEL0; /B06_S08_CONV2/C2_ADD_SEL1; /B06_S08_CONV2/C2_IC0 |
| B10-1A_ARGMAX | 256 | 84 | 40 | UNCONNECTED-(U6001-TC-PAD15); SCORE_DATA9; UNCONNECTED-(U6012-Q7-PAD12) |
| B06-4B_CONV2 | 163 | 47 | 39 | UNCONNECTED-(U8007-Q3-PAD11); UNCONNECTED-(U8007-TC-PAD15); UNCONNECTED-(U8009-Q3-PAD11) |
| B08-4A_FC1 | 109 | 41 | 39 | /B08_S09_FC1/FC_ACC_LD; /B08_S09_FC1/FC_ADD_SEL0; /B08_S09_FC1/FC_ADD_SEL1 |
| B09-3A_FC2 | 102 | 39 | 39 | /B09_S09_FC2/FC_A_LAT0; /B09_S09_FC2/FC_A1_0; /B09_S09_FC2/FC_A1_1 |
| B06-4A_CONV2 | 163 | 47 | 39 | UNCONNECTED-(U8007-Q3-PAD11); UNCONNECTED-(U8007-TC-PAD15); UNCONNECTED-(U8009-Q3-PAD11) |

### 4.2 原始/仿真网表快照（含匿名网，按数量排序）

| 板 | 总网数 | 单引脚网 | 样例 |
|---|---:|---:|---|
| B09-4A_FC2 | 152 | 44 | UNCONNECTED-(U9212-TC-PAD15); UNCONNECTED-(U9212-Q2-PAD12); UNCONNECTED-(U9212-Q3-PAD11) |
| B04-5_CONV1 | 194 | 43 | UNCONNECTED-(U7001-TC-PAD15); UNCONNECTED-(U7001-Q3-PAD11); UNCONNECTED-(U7017-TC-PAD15) |
| B09-4_FC2 | 203 | 41 | UNCONNECTED-(U9212-TC-PAD15); UNCONNECTED-(U9212-Q2-PAD12); UNCONNECTED-(U9212-Q3-PAD11) |
| B08-5_FC1 | 213 | 40 | UNCONNECTED-(U9005-ZB-PAD7); UNCONNECTED-(U9005-ZC-PAD9); UNCONNECTED-(U9005-ZD-PAD12) |
| B08-5A_FC1 | 157 | 39 | UNCONNECTED-(U9005-ZB-PAD7); UNCONNECTED-(U9005-ZC-PAD9); UNCONNECTED-(U9005-ZD-PAD12) |
| B06-4B_CONV2 | 158 | 36 | UNCONNECTED-(U8007-TC-PAD15); UNCONNECTED-(U8007-Q3-PAD11); UNCONNECTED-(U8009-TC-PAD15) |
| B06-4_CONV2 | 194 | 35 | UNCONNECTED-(U8007-TC-PAD15); UNCONNECTED-(U8007-Q3-PAD11); UNCONNECTED-(U8009-TC-PAD15) |
| B04-2D | 164 | 34 | /B04_S07_CONV1/C1_P4_1; /B04_S07_CONV1/C1_P4_0; /B04_S07_CONV1/C1_P4_3 |
| B04-4_CONV1 | 206 | 30 | UNCONNECTED-(U7004-TC-PAD15); UNCONNECTED-(U7004-Q1-PAD13); UNCONNECTED-(U7004-Q2-PAD12) |
| B10-1A_ARGMAX | 161 | 28 | UNCONNECTED-(U6001-TC-PAD15); UNCONNECTED-(U6012-Q7-PAD12); UNCONNECTED-(U6012-Q6-PAD13) |
| B10-1_ARGMAX | 197 | 28 | UNCONNECTED-(U6001-TC-PAD15); UNCONNECTED-(U6012-Q7-PAD12); UNCONNECTED-(U6012-Q6-PAD13) |
| B13_LUT_REF | 95 | 26 | A6; A7; B0 |
| B01_SUPERVISOR | 174 | 25 | UNCONNECTED-(U1003-Q5-PAD15); UNCONNECTED-(U1003-Q6-PAD16); UNCONNECTED-(U1003-Q7-PAD19) |
| B11-1_BUSFAB | 119 | 23 | UNCONNECTED-(U12001-IO-PAD10); UNCONNECTED-(U12001-GS-PAD14); UNCONNECTED-(U12001-EO-PAD15) |
| B06-5A_CONV2 | 148 | 21 | UNCONNECTED-(U8001-TC-PAD15); UNCONNECTED-(U8014-TC-PAD15); UNCONNECTED-(U8014-Q3-PAD11) |
| B06-5_CONV2 | 197 | 21 | UNCONNECTED-(U8001-TC-PAD15); UNCONNECTED-(U8014-TC-PAD15); UNCONNECTED-(U8014-Q3-PAD11) |

### 4.3 已知修复过的板（对照）

B04-2C/B04-2D/B06-1A/B06-1B 在 sim 网表中单引脚网分别为 19/34/2/9；.enet 具名单引脚网分别为 36/60/8/48。B06-1A 最干净；B04-2D 与 B06-1B 仍有较多具名单引脚网，建议优先检查。

### 4.4 被动器件独占具名网（更强的残留候选）

具名网仅连 1 个 R/Q/LED 引脚时更像芯片被删后留下的桩线：B09-4B_FC2=11、B04-2B=10、B08-2A_FC1=10、B08-5B_FC1=6、B06-5B_CONV2=5、B06-7B_CONV2=4。来源：.work_20261128/enets/*.enet 的 pinInfoMap。

## 5. 建议

1. 保留 A 类 46 块与 C 类 3 块；C 类虽命名特殊，但属于拆分实现，不能按命名异常删除。
2. B 类拆分板原则上保留；B06-4_CONV2_1 与 B09-2_FC2_1 分别承载两份不同内容，需先补齐缺失文档（B06-4B、B09-2B）再决定旧拷贝的取舍，不应直接删除。
3. D 类需人工确认：B10-1_ARGMAX_1（无 PCB）、B10-2_ARGMAX_2（无快照、EDA 不可读）。
4. 残留线段清理优先级（按具名单引脚网数量）：B06-3B_CONV2(66)、B08-5A_FC1(65)、B08-1B_FC1(62)、B04-2D(60)、B04-2A(57)；其次 B08-2A_FC1(55)、B08-5B_FC1(51)、B09-4B_FC2(50)、B06-1B_CONV2(48)、B09-4A_FC2(48)、B09-1A_FC2(47)。
5. 用户描述的残留线段是“芯片删除后原扇出桩线+网络标签”。删除前必须用 easyeda sch list --include-pins 或 .enet 逐脚确认该网没有真实器件引脚需要它；单引脚网本身不足以证明是残留，本盘点只给出待排查清单，未作任何删除。

## 6. 数据来源文件

- D:/Document/tempPrj/74Series-CNN/.work_inventory_20261128/pages.json：本次 easyeda sch pages 实测。
- D:/Document/tempPrj/74Series-CNN/.work_20261128/boards.json：93 块板名称、schematicUuid、PCB 映射。
- D:/Document/tempPrj/74Series-CNN/.work_20261128/board_pages.json：拆分计划名到 EDA 板名/页面映射。
- D:/Document/tempPrj/74Series-CNN/.work_20261128/sim_boards_93/、D:/Document/tempPrj/74Series-CNN/Simulation/eda_export/boards/：原设计与拆分网表快照。
- D:/Document/tempPrj/74Series-CNN/.work_20261128/enets/、enets2/、D:/Document/tempPrj/74Series-CNN/.easyeda/artifacts/：当天网表导出快照。
- 机器可读数据：D:/Document/tempPrj/74Series-CNN/tools/split_rebuild_20261126/reports/BOARD_INVENTORY_20261128.json
